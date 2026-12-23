"""API endpoints for AI report suggestions, priority hints, escalation drafts, insights, and decision logs."""
from __future__ import annotations

from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import (
    api_view,
    parser_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from issues.models import Issue

from .classifier import get_classifier
from .decision_log import (
    hash_input_payload,
    record_ai_decision,
    update_decision_acceptance,
)
from .escalation import generate_escalation_draft
from .insights import compute_ai_insights
from .language import suggest_clean_text
from .photo_quality import analyze_photo_quality
from .priority import get_priority_predictor
from .routing import suggest_routing
from .serializers import (
    DecisionFeedbackSerializer,
    EscalationDraftRequestSerializer,
    ReportSuggestionRequestSerializer,
)
from .similarity import find_similar_open_issues


class AISuggestThrottle(ScopedRateThrottle):
    scope = 'ai_suggest'


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([AISuggestThrottle])
@parser_classes([JSONParser, MultiPartParser, FormParser])
def suggest_report(request):
    """Analyze draft report text, location, and optional photo to return editable suggestions."""
    serializer = ReportSuggestionRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {
                'error': 'Invalid suggestion request',
                'details': serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    title = (data.get('title') or '').strip()
    description = (data.get('description') or '').strip()
    explicit_category = (data.get('category') or '').strip()
    supporter_count = int(data.get('supporter_count') or 0)
    area = (data.get('area') or '').strip()
    address = (data.get('address') or '').strip()
    latitude = data.get('latitude')
    longitude = data.get('longitude')
    photo = data.get('photo')

    photo_quality = analyze_photo_quality(photo)
    if photo is not None and not photo_quality.get('valid_file', True):
        first_warn = (photo_quality.get('warnings') or [{}])[0]
        return Response(
            {
                'error': first_warn.get('message', 'Invalid photo file.'),
                'details': {'photo': [first_warn.get('message', 'Invalid photo file.')]},
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    combined_text = f'{title} {description}'.strip()
    text_cleanup = suggest_clean_text(title=title, description=description)

    if combined_text:
        classification = get_classifier().predict(combined_text)
    else:
        classification = {
            'category': 'road_pothole',
            'category_label': 'Road & Pothole',
            'confidence': 0.25,
            'low_confidence': True,
            'reasons': [],
            'model_version': get_classifier().model_version,
            'probabilities': {},
        }

    effective_category = explicit_category or str(classification['category'])
    priority_pred = get_priority_predictor().predict(
        text=combined_text,
        category=effective_category,
        supporter_count=supporter_count,
    )

    duplicates = find_similar_open_issues(
        query_text=combined_text,
        latitude=latitude,
        longitude=longitude,
        predicted_category=str(classification['category']),
        radius_m=500.0,
        top_k=3,
    )

    routing = suggest_routing(
        category=effective_category,
        area=area,
        address=address,
    )

    input_hash = hash_input_payload(
        title,
        description,
        area,
        address,
        latitude,
        longitude,
        getattr(photo, 'size', None),
    )
    decision = record_ai_decision(
        user=request.user,
        endpoint='/api/ai/suggest-report/',
        model_version=str(classification['model_version']),
        input_hash=input_hash,
        output_summary={
            'category': classification['category'],
            'confidence': classification['confidence'],
            'priority': priority_pred['level'],
            'priority_confidence': priority_pred['confidence'],
            'language': text_cleanup['language'],
            'duplicate_count': len(duplicates),
            'photo_warning_codes': [w['code'] for w in photo_quality.get('warnings', [])],
            'routing_matched': bool(routing.get('matched')),
        },
        accepted=None,
    )

    return Response(
        {
            'decision_log_id': str(decision.id),
            'model_version': classification['model_version'],
            'human_confirmation_required': True,
            'category': {
                'slug': classification['category'],
                'label': classification['category_label'],
                'confidence': classification['confidence'],
                'low_confidence': classification['low_confidence'],
                'reasons': classification['reasons'],
                'probabilities': classification.get('probabilities', {}),
            },
            'priority': priority_pred,
            'language': {
                'code': text_cleanup['language'],
                'label': text_cleanup['language_label'],
            },
            'text_suggestion': {
                'title': text_cleanup['suggested_title'],
                'description': text_cleanup['suggested_description'],
            },
            'duplicates': duplicates,
            'photo_quality': photo_quality,
            'routing': routing,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def decision_feedback(request, decision_id):
    """Record whether the citizen accepted or dismissed an AI suggestion."""
    serializer = DecisionFeedbackSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {'error': 'accepted boolean is required', 'details': serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    updated = update_decision_acceptance(
        decision_id=decision_id,
        user=request.user,
        accepted=serializer.validated_data['accepted'],
    )
    if not updated:
        return Response(
            {'error': 'AI decision log not found'},
            status=status.HTTP_404_NOT_FOUND,
        )

    return Response(
        {'decision_log_id': str(updated.id), 'accepted': updated.accepted},
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def issue_priority_hint(request, issue_id):
    """Compute explainable priority prediction for an existing issue (advisory only)."""
    issue = get_object_or_404(
        Issue.objects.select_related('category').annotate(
            supporter_count=Count('supports', distinct=True)
        ),
        id=issue_id,
    )
    cat_slug = issue.category.slug if issue.category else 'road_pothole'
    supporter_count = int(getattr(issue, 'supporter_count', 0) or 0)
    prediction = get_priority_predictor().predict(
        text=f'{issue.title} {issue.description}'.strip(),
        category=cat_slug,
        supporter_count=supporter_count,
    )
    return Response(
        {
            'issue_id': str(issue.id),
            'current_priority': issue.priority,
            'overridden_from_ai': issue.priority != prediction['level'],
            'supporter_count': supporter_count,
            'human_override_allowed': True,
            'prediction': prediction,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([AISuggestThrottle])
def issue_escalation_draft(request, issue_id):
    """Generate a strictly grounded multilingual escalation draft for manual submission."""
    serializer = EscalationDraftRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {'error': 'Invalid escalation draft request', 'details': serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    issue = get_object_or_404(
        Issue.objects.select_related('category', 'assigned_to'),
        id=issue_id,
    )
    language = serializer.validated_data['language']
    draft = generate_escalation_draft(issue=issue, language=language)

    record_ai_decision(
        user=request.user,
        endpoint='/api/ai/issues/escalation-draft/',
        model_version=str(draft['model_version']),
        input_hash=hash_input_payload(str(issue.id), language),
        output_summary={
            'language': language,
            'category': draft['facts_used']['category'],
            'sla_status': draft['facts_used']['sla_status'],
            'routing_matched': bool(draft['facts_used']['authority']),
        },
        accepted=None,
    )
    return Response(draft, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ai_insights(request):
    """Return live database category trends, locality hotspots, and SLA breach risk."""
    raw_days = request.query_params.get('days', '30')
    try:
        days = int(raw_days)
    except (TypeError, ValueError):
        days = 30
    return Response(compute_ai_insights(window_days=days), status=status.HTTP_200_OK)
