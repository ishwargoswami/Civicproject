"""TF-IDF word + character n-gram ensemble duplicate detection within 500m with similarity reasons."""
from __future__ import annotations

import math
import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Sequence, Tuple

from django.db.models import Count

from issues.constants import OPEN_STATUSES
from issues.models import Issue
from issues.services import haversine_meters

TOKEN_RE = re.compile(r'[^\s,.!?;:"\'()\[\]/]+', re.UNICODE)

STOPWORDS = {
    'the', 'and', 'for', 'near', 'par', 'mein', 'hai', 'hain', 'chhe',
    'aur', 'ke', 'ki', 'ka', 'se', 'ko', 'with', 'from', 'that', 'this',
    'are', 'was', 'has', 'have', 'been', 'outside', 'inside', 'very',
}


def _issue_text(issue: Issue) -> str:
    return f'{issue.title} {issue.description} {issue.area} {issue.address}'.strip()


def _candidate_text(cand: Dict[str, object]) -> str:
    return ' '.join(
        str(cand.get(field) or '')
        for field in ('title', 'description', 'area', 'address')
    ).strip()


def _extract_tokens(text: str) -> List[str]:
    return [
        tok.lower()
        for tok in TOKEN_RE.findall(text or '')
        if len(tok) >= 3 and tok.lower() not in STOPWORDS
    ]


def _jaccard_similarity(text_a: str, text_b: str) -> float:
    toks_a = set(TOKEN_RE.findall((text_a or '').lower()))
    toks_b = set(TOKEN_RE.findall((text_b or '').lower()))
    if not toks_a or not toks_b:
        return 0.0
    return len(toks_a & toks_b) / len(toks_a | toks_b)


def _find_variant_pairs(query_tokens: Sequence[str], doc_tokens: Sequence[str]) -> List[Tuple[str, str]]:
    """Find non-identical token pairs with high character-level similarity (e.g. gaddha ~ gadda)."""
    doc_set = set(doc_tokens)
    pairs: List[Tuple[str, str]] = []
    seen_pairs = set()
    for qt in query_tokens:
        if qt in doc_set or len(qt) < 4:
            continue
        best_dt = None
        best_ratio = 0.0
        for dt in doc_set:
            if len(dt) < 4 or abs(len(qt) - len(dt)) > 3:
                continue
            ratio = SequenceMatcher(None, qt, dt).ratio()
            if ratio >= 0.75 and ratio > best_ratio:
                best_ratio = ratio
                best_dt = dt
        if best_dt and (qt, best_dt) not in seen_pairs:
            seen_pairs.add((qt, best_dt))
            pairs.append((qt, best_dt))
    return pairs[:2]


def _build_similarity_reasons(
    *,
    query_text: str,
    doc_text: str,
    word_score: float,
    char_score: float,
    same_category: bool,
    category_label: str,
    distance_m: Optional[float],
    match_type: str,
) -> List[str]:
    reasons: List[str] = []
    q_tokens = _extract_tokens(query_text)
    d_tokens = _extract_tokens(doc_text)

    shared = []
    seen = set()
    d_set = set(d_tokens)
    for tok in q_tokens:
        if tok in d_set and tok not in seen:
            seen.add(tok)
            shared.append(tok)
    if shared:
        reasons.append(f'Shared keywords: {", ".join(shared[:4])}')

    variants = _find_variant_pairs(q_tokens, d_tokens)
    if variants:
        pair_str = ', '.join(f'{q} ~ {d}' for q, d in variants)
        reasons.append(f'Spelling variant match (char n-gram): {pair_str}')
    elif char_score >= 0.15:
        reasons.append(f'Character n-gram overlap ({round(char_score * 100)}%)')

    if same_category:
        reasons.append(f'Same category ({category_label})')

    if distance_m is not None:
        reasons.append(f'{round(distance_m)}m away')
    elif match_type == 'nearby_category' and not reasons:
        reasons.append('Nearby open issue in same category')

    return reasons[:4]


def score_duplicate_candidates(
    *,
    query_text: str,
    candidates: List[Dict[str, object]],
    predicted_category: Optional[str] = None,
    top_k: int = 3,
    min_score: float = 0.08,
) -> List[Dict[str, object]]:
    """Score candidate open issues using word + char_wb TF-IDF ensemble and attach similarity reasons."""
    cleaned_query = (query_text or '').strip()
    if not cleaned_query or not candidates:
        return []

    corpus = [_candidate_text(cand) for cand in candidates]
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        word_vec = TfidfVectorizer(
            ngram_range=(1, 2),
            token_pattern=r'[^\s,.!?;:"\'()\[\]/]+',
            sublinear_tf=True,
        )
        word_matrix = word_vec.fit_transform([cleaned_query] + corpus)
        word_scores = [float(s) for s in cosine_similarity(word_matrix[0:1], word_matrix[1:])[0]]

        char_vec = TfidfVectorizer(
            analyzer='char_wb',
            ngram_range=(3, 5),
            sublinear_tf=True,
        )
        char_matrix = char_vec.fit_transform([cleaned_query] + corpus)
        char_scores = [float(s) for s in cosine_similarity(char_matrix[0:1], char_matrix[1:])[0]]

        # Slightly higher weight on character n-grams catches Hinglish spelling variants
        # (gaddha/gadda, paani/pani, kachro/kachra) while preserving word TF-IDF precision.
        ensemble_scores = [
            0.45 * word_scores[idx] + 0.55 * char_scores[idx]
            for idx in range(len(corpus))
        ]
    except Exception:
        word_scores = [_jaccard_similarity(cleaned_query, doc) for doc in corpus]
        char_scores = list(word_scores)
        ensemble_scores = list(word_scores)

    results: List[Dict[str, object]] = []
    for idx, cand in enumerate(candidates):
        text_score = float(ensemble_scores[idx])
        word_sim = round(float(word_scores[idx]), 3)
        char_sim = round(float(char_scores[idx]), 3)
        dist_raw = cand.get('distance_m')
        dist_m = float(dist_raw) if dist_raw is not None else None

        cat_slug = str(cand.get('category') or 'road_pothole')
        cat_label = str(cand.get('category_label') or cat_slug)
        same_category = bool(predicted_category and cat_slug == predicted_category)

        if same_category and dist_m is not None and dist_m <= 250.0 and text_score < min_score:
            proximity_score = 0.45 * (1.0 - min(dist_m, 250.0) / 300.0)
            combined_score = proximity_score
            match_type = 'nearby_category'
        else:
            combined_score = text_score
            match_type = 'text'

        score = round(combined_score, 3)
        if score >= min_score:
            reasons = _build_similarity_reasons(
                query_text=cleaned_query,
                doc_text=corpus[idx],
                word_score=word_sim,
                char_score=char_sim,
                same_category=same_category,
                category_label=cat_label,
                distance_m=dist_m,
                match_type=match_type,
            )
            results.append(
                {
                    'id': str(cand['id']),
                    'short_ref': str(cand.get('short_ref') or f"Issue #{str(cand['id'])[:8]}"),
                    'title': str(cand.get('title') or ''),
                    'category': cat_slug,
                    'category_label': cat_label,
                    'status': str(cand.get('status') or 'reported'),
                    'area': str(cand.get('area') or ''),
                    'similarity_score': score,
                    'word_similarity': word_sim,
                    'char_similarity': char_sim,
                    'match_type': match_type,
                    'similarity_reasons': reasons,
                    'distance_m': dist_m,
                    'supporter_count': int(cand.get('supporter_count') or 0),
                }
            )

    results.sort(
        key=lambda item: (
            -float(item['similarity_score']),
            float(item['distance_m']) if item['distance_m'] is not None else 0.0,
        )
    )
    return results[:top_k]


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
    """Return top_k open issues within radius_m ranked by word + char TF-IDF ensemble similarity."""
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

    candidates_qs = (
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

    within_radius: List[Dict[str, object]] = []
    for issue in candidates_qs:
        dist = haversine_meters(lat, lng, float(issue.latitude), float(issue.longitude))
        if dist <= radius_m:
            within_radius.append(
                {
                    'id': str(issue.id),
                    'short_ref': f'Issue #{str(issue.id)[:8]}',
                    'title': issue.title,
                    'description': issue.description,
                    'area': issue.area,
                    'address': issue.address,
                    'category': issue.category.slug if issue.category else 'road_pothole',
                    'category_label': issue.category.name if issue.category else 'Issue',
                    'status': issue.status,
                    'distance_m': round(dist, 1),
                    'supporter_count': int(getattr(issue, 'supporter_count', 0) or 0),
                }
            )

    return score_duplicate_candidates(
        query_text=cleaned_query,
        candidates=within_radius,
        predicted_category=predicted_category,
        top_k=top_k,
        min_score=min_score,
    )
