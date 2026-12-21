"""TF-IDF cosine duplicate detection across nearby open issues within 500 meters."""
from __future__ import annotations

import math
import re
from typing import Dict, List, Optional

from django.db.models import Count

from issues.constants import OPEN_STATUSES
from issues.models import Issue
from issues.services import haversine_meters

TOKEN_RE = re.compile(r'[^\s,.!?;:"\'()\[\]/]+', re.UNICODE)


def _issue_text(issue: Issue) -> str:
    return f'{issue.title} {issue.description} {issue.area} {issue.address}'.strip()


def _jaccard_similarity(text_a: str, text_b: str) -> float:
    toks_a = set(TOKEN_RE.findall((text_a or '').lower()))
    toks_b = set(TOKEN_RE.findall((text_b or '').lower()))
    if not toks_a or not toks_b:
        return 0.0
    return len(toks_a & toks_b) / len(toks_a | toks_b)


def find_similar_open_issues(
    *,
    query_text: str,
    latitude: Optional[float],
    longitude: Optional[float],
    predicted_category: Optional[str] = None,
    radius_m: float = 500.0,
    top_k: int = 3,
    min_score: float = 0.08,
) -> List[Dict[str, object]]:
    """Return top_k open issues within radius_m ranked by TF-IDF cosine similarity."""
    cleaned_query = (query_text or '').strip()
    if (
        not cleaned_query
        or latitude is None
        or longitude is None
        or (float(latitude) == 0.0 and float(longitude) == 0.0)
    ):
        return []

    lat = float(latitude)
    lng = float(longitude)
    lat_delta = radius_m / 111_000.0
    cos_lat = max(abs(math.cos(math.radians(lat))), 0.01)
    lng_delta = radius_m / (111_000.0 * cos_lat)

    candidates = (
        Issue.objects.select_related('category')
        .annotate(supporter_count=Count('supports', distinct=True))
        .filter(
            status__in=OPEN_STATUSES,
            latitude__isnull=False,
            longitude__isnull=False,
            latitude__range=(lat - lat_delta, lat + lat_delta),
            longitude__range=(lng - lng_delta, lng + lng_delta),
        )
        .exclude(latitude=0, longitude=0)
    )

    within_radius = []
    for issue in candidates:
        dist = haversine_meters(lat, lng, float(issue.latitude), float(issue.longitude))
        if dist <= radius_m:
            within_radius.append((issue, round(dist, 1)))

    if not within_radius:
        return []

    corpus = [_issue_text(issue) for issue, _ in within_radius]
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            token_pattern=r'[^\s,.!?;:"\'()\[\]/]+',
            sublinear_tf=True,
        )
        matrix = vectorizer.fit_transform([cleaned_query] + corpus)
        word_scores = cosine_similarity(matrix[0:1], matrix[1:])[0]

        char_vec = TfidfVectorizer(analyzer='char_wb', ngram_range=(3, 5), sublinear_tf=True)
        char_matrix = char_vec.fit_transform([cleaned_query] + corpus)
        char_scores = cosine_similarity(char_matrix[0:1], char_matrix[1:])[0]

        scores = [
            float(0.65 * word_scores[idx] + 0.35 * char_scores[idx])
            for idx in range(len(corpus))
        ]
    except Exception:
        scores = [_jaccard_similarity(cleaned_query, doc) for doc in corpus]

    results = []
    for idx, (issue, dist_m) in enumerate(within_radius):
        text_score = float(scores[idx])
        same_category = bool(
            predicted_category
            and issue.category
            and issue.category.slug == predicted_category
        )
        # Cross-lingual safety net: same predicted category within 250m still
        # surfaces as a possible duplicate even across Devanagari/Gujarati/English.
        if same_category and dist_m <= 250.0 and text_score < min_score:
            proximity_score = 0.45 * (1.0 - min(dist_m, 250.0) / 300.0)
            combined_score = proximity_score
            match_type = 'nearby_category'
        else:
            combined_score = text_score
            match_type = 'text'

        score = round(combined_score, 3)
        if score >= min_score:
            results.append(
                {
                    'id': str(issue.id),
                    'short_ref': f'Issue #{str(issue.id)[:8]}',
                    'title': issue.title,
                    'category': issue.category.slug if issue.category else 'road_pothole',
                    'category_label': issue.category.name if issue.category else 'Issue',
                    'status': issue.status,
                    'area': issue.area,
                    'similarity_score': score,
                    'match_type': match_type,
                    'distance_m': dist_m,
                    'supporter_count': int(getattr(issue, 'supporter_count', 0) or 0),
                }
            )

    results.sort(key=lambda item: (-item['similarity_score'], item['distance_m']))
    return results[:top_k]
