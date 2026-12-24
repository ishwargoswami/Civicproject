"""
Views for AI Chatbot API
"""
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.utils import timezone
from django.db import models
from django.db.models import Count, Avg
import logging
import math
import uuid

from core.throttles import AIChatThrottle, ChatStartThrottle
from ai.assistant import get_grounded_assistant
from ai.decision_log import hash_input_payload, record_ai_decision
from .models import ChatSession, ChatMessage, ChatFeedback, CommonQuestion


logger = logging.getLogger(__name__)


def _authorize_chat_session(request, session):
    """Ensure private user sessions cannot be read or used via leaked session_id."""
    if session.user_id is not None:
        user = getattr(request, 'user', None)
        if not getattr(user, 'is_authenticated', False) or user.id != session.user_id:
            return Response(
                {'error': 'You do not have permission to access this chat session.'},
                status=status.HTTP_403_FORBIDDEN,
            )
    return None

LEGACY_KILLED_PHRASES = (
    'points',
    '48 hours',
    '48h',
    'civic levels',
    'community credits',
    'leaderboard',
    '/dashboard/events',
    '/dashboard/forum',
    '/dashboard/transparency',
)


def contains_legacy_claim(text):
    """Return True if a stored bot message contains removed Phase 0 claims."""
    lowered = (text or '').lower()
    return any(phrase in lowered for phrase in LEGACY_KILLED_PHRASES)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ChatStartThrottle])
def start_chat_session(request):
    """
    Start a new chat session
    Works for both authenticated and anonymous users
    """
    try:
        user = request.user if request.user.is_authenticated else None
        session_id = str(uuid.uuid4())
        
        # Get user metadata for context (no points/level gamification fields)
        user_metadata = {}
        if user:
            user_metadata = {
                'name': user.get_full_name(),
                'role': user.role,
            }
        
        # Create session
        session = ChatSession.objects.create(
            user=user,
            session_id=session_id,
            user_metadata=user_metadata
        )
        
        # Send welcome message
        assistant = get_grounded_assistant()
        welcome_message = f"""Hi{' ' + user.get_full_name() if user else ''}! I'm your Civic Assistant.

I use live platform data and municipal lookup tables to help you with:
- Checking your reported issues and statuses
- Finding open issues nearby or checking category target SLAs
- Looking up Gandhinagar / Ahmedabad department routing
- Reporting, supporting, and verifying fixes with before/after photos

What can I help you with today?"""

        welcome_msg = ChatMessage.objects.create(
            session=session,
            sender='bot',
            message=welcome_message,
            quick_replies=assistant.get_quick_replies('general')
        )
        
        return Response({
            'session_id': session_id,
            'message': 'Chat session started',
            'welcome_message': {
                'id': welcome_msg.id,
                'message': welcome_msg.message,
                'sender': welcome_msg.sender,
                'quick_replies': welcome_msg.quick_replies,
                'created_at': welcome_msg.created_at.isoformat()
            }
        })
    except Exception:
        logger.exception('Could not start chat session')
        
        return Response({
            'error': 'Failed to start chat session',
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([AIChatThrottle])
def send_message(request):
    """
    Send a message and get a grounded civic assistant response.
    """
    session_id = request.data.get('session_id')
    user_message = str(request.data.get('message') or '').strip()

    if not session_id:
        return Response(
            {'error': 'session_id is required'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not user_message:
        return Response(
            {'error': 'message cannot be empty'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if len(user_message) > 2000:
        return Response(
            {'error': 'Message must be 2000 characters or fewer.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Get session and enforce ownership
    try:
        session = ChatSession.objects.get(session_id=session_id, is_active=True)
    except ChatSession.DoesNotExist:
        return Response(
            {'error': 'Invalid or expired session'},
            status=status.HTTP_404_NOT_FOUND
        )

    auth_error = _authorize_chat_session(request, session)
    if auth_error is not None:
        return auth_error

    raw_lat = request.data.get('latitude')
    raw_lng = request.data.get('longitude')
    lat = None
    lng = None
    if (raw_lat is None) != (raw_lng is None):
        return Response(
            {'error': 'Provide both latitude and longitude together.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if raw_lat is not None and raw_lng is not None:
        try:
            lat = float(raw_lat)
            lng = float(raw_lng)
        except (TypeError, ValueError):
            return Response(
                {'error': 'Latitude and longitude must be valid numbers.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not math.isfinite(lat) or not math.isfinite(lng) or not (-90.0 <= lat <= 90.0) or not (-180.0 <= lng <= 180.0):
            return Response(
                {'error': 'Latitude must be between -90 and 90, and longitude between -180 and 180.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

    # Update last message time
    session.last_message_at = timezone.now()
    session.save()

    # Save user message
    user_msg = ChatMessage.objects.create(
        session=session,
        sender='user',
        message=user_message
    )

    area_hint = str(request.data.get('area') or '')[:300]

    # Never infer identity from session.user when caller is anonymous
    active_user = (
        request.user if getattr(request.user, 'is_authenticated', False) else None
    )
    assistant = get_grounded_assistant()
    result = assistant.generate_reply(
        user_message=user_message,
        user=active_user,
        latitude=lat,
        longitude=lng,
        area=area_hint,
    )

    bot_msg = ChatMessage.objects.create(
        session=session,
        sender='bot',
        message=result['reply'],
        intent=result['intent'],
        confidence=None,
        response_time_ms=result['response_time_ms'],
        quick_replies=result['quick_replies'],
        metadata={
            'model_version': result['model_version'],
            'language': result['language'],
            'facts': result['facts'],
        },
    )

    record_ai_decision(
        user=active_user,
        endpoint='/api/chatbot/message/send/',
        model_version=str(result['model_version']),
        input_hash=hash_input_payload(user_message, area_hint, lat, lng),
        output_summary={
            'intent': result['intent'],
            'language': result['language'],
            'facts': result['facts'],
        },
        accepted=None,
    )

    return Response({
        'user_message': {
            'id': user_msg.id,
            'message': user_msg.message,
            'sender': 'user',
            'created_at': user_msg.created_at.isoformat()
        },
        'bot_response': {
            'id': bot_msg.id,
            'message': bot_msg.message,
            'sender': 'bot',
            'intent': bot_msg.intent,
            'confidence': bot_msg.confidence,
            'language': result['language'],
            'model_version': result['model_version'],
            'facts': result['facts'],
            'response_time_ms': bot_msg.response_time_ms,
            'quick_replies': bot_msg.quick_replies,
            'created_at': bot_msg.created_at.isoformat()
        }
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def get_chat_history(request, session_id):
    """
    Get chat history for a session
    """
    try:
        session = ChatSession.objects.get(session_id=session_id)
    except ChatSession.DoesNotExist:
        return Response(
            {'error': 'Session not found'},
            status=status.HTTP_404_NOT_FOUND
        )

    auth_error = _authorize_chat_session(request, session)
    if auth_error is not None:
        return auth_error
    
    # Get messages, filtering out any legacy Phase 0 bot messages that contain
    # removed gamification/SLA/feature claims.
    raw_messages = session.messages.all().values(
        'id', 'sender', 'message', 'intent', 'confidence',
        'quick_replies', 'created_at'
    )
    filtered_messages = [
        msg for msg in raw_messages
        if not (msg['sender'] == 'bot' and contains_legacy_claim(msg['message']))
    ]

    return Response({
        'session_id': session_id,
        'started_at': session.started_at.isoformat(),
        'messages': filtered_messages
    })


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([AIChatThrottle])
def rate_message(request):
    """
    Rate a chatbot response
    """
    message_id = request.data.get('message_id')
    rating = request.data.get('rating')  # 1-5
    helpful = request.data.get('helpful', True)
    comment = request.data.get('comment', '')
    
    if rating not in dict(ChatFeedback.RATING_CHOICES):
        return Response(
            {'error': 'message_id and a rating from 1 to 5 are required'},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        message = ChatMessage.objects.select_related('session').get(
            id=message_id, sender='bot'
        )
    except (ChatMessage.DoesNotExist, TypeError, ValueError):
        return Response(
            {'error': 'Message not found'},
            status=status.HTTP_404_NOT_FOUND
        )
    
    auth_error = _authorize_chat_session(request, message.session)
    if auth_error is not None:
        return auth_error

    feedback = ChatFeedback.objects.create(
        message=message,
        user=request.user if request.user.is_authenticated else None,
        rating=rating,
        helpful=bool(helpful),
        comment=str(comment or '')[:1000]
    )
    
    return Response({
        'message': 'Feedback recorded. Thank you!',
        'feedback_id': feedback.id
    })


@api_view(['POST'])
@permission_classes([AllowAny])
def end_chat_session(request):
    """
    End a chat session
    """
    session_id = request.data.get('session_id')
    
    if not session_id:
        return Response(
            {'error': 'session_id is required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        session = ChatSession.objects.get(session_id=session_id, is_active=True)
        auth_error = _authorize_chat_session(request, session)
        if auth_error is not None:
            return auth_error
        session.end_session()
        
        return Response({'message': 'Chat session ended'})
    except ChatSession.DoesNotExist:
        return Response(
            {'error': 'Session not found'},
            status=status.HTTP_404_NOT_FOUND
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def get_common_questions(request):
    """
    Get frequently asked questions
    """
    category = request.query_params.get('category', 'all')
    
    questions = CommonQuestion.objects.filter(is_active=True)
    
    if category != 'all':
        questions = questions.filter(category=category)
    
    questions = questions.values(
        'id', 'category', 'question', 'answer', 
        'times_asked', 'helpful_count'
    )[:20]
    
    # Group by category
    grouped = {}
    for q in questions:
        cat = q['category']
        if cat not in grouped:
            grouped[cat] = []
        grouped[cat].append(q)
    
    return Response({
        'categories': CommonQuestion.CATEGORY_CHOICES,
        'questions': grouped
    })


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([AIChatThrottle])
def ask_common_question(request):
    """
    Get answer to a common question by ID
    """
    question_id = request.data.get('question_id')
    
    if not question_id:
        return Response(
            {'error': 'question_id is required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        question = CommonQuestion.objects.get(id=question_id, is_active=True)
        question.record_asked()
        
        return Response({
            'question': question.question,
            'answer': question.answer,
            'category': question.get_category_display()
        })
    except CommonQuestion.DoesNotExist:
        return Response(
            {'error': 'Question not found'},
            status=status.HTTP_404_NOT_FOUND
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_my_chat_sessions(request):
    """
    Get user's chat sessions
    """
    sessions = ChatSession.objects.filter(user=request.user).annotate(
        message_count=Count('messages')
    ).values(
        'session_id', 'started_at', 'last_message_at',
        'is_active', 'message_count'
    ).order_by('-started_at')[:10]
    
    return Response({
        'sessions': list(sessions)
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_chat_analytics(request):
    """
    Get chatbot analytics (admin only)
    """
    if not request.user.role == 'admin':
        return Response(
            {'error': 'Admin access required'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    # Overall stats
    total_sessions = ChatSession.objects.count()
    active_sessions = ChatSession.objects.filter(is_active=True).count()
    total_messages = ChatMessage.objects.count()
    
    # Average metrics
    avg_response_time = ChatMessage.objects.filter(
        sender='bot',
        response_time_ms__isnull=False
    ).aggregate(avg=Avg('response_time_ms'))['avg'] or 0
    
    # Feedback stats
    feedback_stats = ChatFeedback.objects.aggregate(
        total=Count('id'),
        avg_rating=Avg('rating'),
        helpful=Count('id', filter=models.Q(helpful=True))
    )
    
    # Top intents
    top_intents = ChatMessage.objects.filter(
        sender='bot',
        intent__isnull=False
    ).values('intent').annotate(
        count=Count('id')
    ).order_by('-count')[:10]
    
    return Response({
        'total_sessions': total_sessions,
        'active_sessions': active_sessions,
        'total_messages': total_messages,
        'avg_response_time_ms': round(avg_response_time, 2),
        'feedback': feedback_stats,
        'top_intents': list(top_intents)
    })

