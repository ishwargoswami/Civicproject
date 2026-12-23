"""Hybrid classifier + rule + context priority/severity predictor with explainable reasons."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from django.conf import settings
from issues.constants import CANONICAL_CATEGORY_SPECS, DEFAULT_SLA_DAYS, SLA_DAYS_BY_CATEGORY

from .classifier import (
    TOKEN_RE,
    build_tfidf_logreg_pipeline,
    extract_positive_word_reasons,
    load_labelled_csv,
)

logger = logging.getLogger(__name__)

PRIORITY_LEVELS: Tuple[str, ...] = ('low', 'medium', 'high', 'critical')
PRIORITY_LABELS: Dict[str, str] = {
    'low': 'Low',
    'medium': 'Medium',
    'high': 'High',
    'critical': 'Critical',
}
PRIORITY_MODEL_VERSION = 'priority-hybrid-v1.0'
PRIORITY_FALLBACK_VERSION = 'priority-rules-fallback-v1.0'

PRIORITY_RULE_CUES: Dict[str, Tuple[str, ...]] = {
    'critical': (
        'live wire', 'exposed wire', 'electrocution', 'short circuit', 'short-circuit',
        'sparking', 'open manhole', 'uncovered manhole', 'sinkhole', 'caved in',
        'caved-in', 'cave-in', 'ambulance', 'hospital', 'school gate', 'primary school',
        'classrooms', 'biohazard', 'medical waste', 'toxic', 'burning garbage',
        'injured', 'injury', 'accident', 'waist-high', 'knee-deep', 'current',
        'करंट', 'नंगा बिजली', 'बिजली का तार', 'चिंगारी', 'खुला मैनहोल', 'खुले मैनहोल',
        'एम्बुलेंस', 'अस्पताल', 'स्कूल', 'मेडिकल', 'जहरीला', 'शॉर्ट सर्किट', 'घायल', 'दुर्घटनाग्रस्त',
        'ઘાયલ', 'અકસ્માત', 'જીવંત વીજ', 'તણખા', 'ખુલ્લું મેનહોલ', 'ખુલ્લા મેનહોલ',
        'એમ્બ્યુલન્સ', 'હોસ્પિટલ', 'શાળા', 'ઝેરી', 'શોર્ટ સર્કિટ',
        'live bijli', 'bijli wire', 'zehreela', 'injured hua', 'hospital ward',
    ),
    'high': (
        'overflowing', 'waterlogging', 'flooded', 'flooding', 'gushing', 'burst',
        'sewage', 'sewer', 'contaminated', 'stench', 'rotting', 'putrid', 'darkness',
        'consecutive', 'multiple deep', 'deep potholes', 'skids', 'skid', 'skidding',
        'mosquitoes', 'stray cattle', 'debris blocking', 'urgent', 'dangerously',
        'जलभराव', 'बदबू', 'सड़ता', 'सड़ते', 'गंदा पानी', 'अंधेरा', 'फिसल', 'चोक सीवर',
        'પાણી ભરા', 'જળભરાવ', 'દુર્ગંધ', 'સડતા', 'ગંદું પાણી', 'અંધારું', 'લપસી', 'ચોકઅપ',
        'badbu', 'jalbharao', 'ganda paani', 'andhera', 'sadte', 'sadta',
        'choked sewer', 'deep gaddhe', 'two wheelers skid',
    ),
    'medium': (
        'flickering', 'flicker', 'uncollected', 'two days', 'continuous leak',
        'steady pipe', 'slow-draining', 'puddle', 'uneven', 'chipped',
        'moderate pothole', 'single pothole', 'kerb', 'timer', 'brake suddenly',
        'टिमटिमा', 'रुक-रुक', 'रिसाव', 'भरा हुआ', 'धीरे बहने', 'ऊबड़-खाबड़',
        'ટિમટિમ', 'ઝબૂક', 'ભરેલી', 'ધીમી', 'ઉખડી', 'અચાનક બ્રેક',
        'do din', 'lagatar', 'ukhad', 'sudden brake', 'tapak',
    ),
    'low': (
        'faded', 'weathered', 'hairline', 'cosmetic', 'dry leaf', 'dry leaves',
        'twigs', 'routine', 'sweeping', 'dim', 'dusty', 'slightly', 'slight',
        'minor', 'loose', 'quiet', 'dead-end', 'cul-de-sac',
        'हल्की', 'हल्का', 'फीका', 'सूखे पत्ते', 'सूखी टहनियां', 'थोड़ा', 'धुंधला', 'निम्न',
        'નાની', 'ઝાંખો', 'સૂકા પાંદડા', 'સૂકી ડાળીઓ', 'થોડું', 'ધૂંધળો', 'નિયમિત',
        'chhoti si', 'halka', 'halki', 'fade', 'sookhe patte',
    ),
}


def resolve_priority_seed_csv_path() -> Optional[Path]:
    package_dir = Path(__file__).resolve().parent
    base_dir = Path(getattr(settings, 'BASE_DIR', package_dir.parent))
    candidates = [
        package_dir / 'data' / 'priority_seed_examples.csv',
        base_dir / 'ai' / 'data' / 'priority_seed_examples.csv',
        base_dir / 'data' / 'priority_seed_examples.csv',
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def _match_priority_cues(text: str) -> Dict[str, List[str]]:
    lowered = (text or '').lower()
    tokens = set(TOKEN_RE.findall(lowered))
    matched: Dict[str, List[str]] = {lvl: [] for lvl in PRIORITY_LEVELS}
    for lvl, cues in PRIORITY_RULE_CUES.items():
        for cue in cues:
            hit = cue in lowered if (' ' in cue or '-' in cue or not cue.isascii()) else (cue in tokens or cue in lowered)
            if hit and cue not in matched[lvl]:
                matched[lvl].append(cue)
    return matched


def _category_urgency_boost(category: str) -> Tuple[Dict[str, float], Optional[str]]:
    sla_days = SLA_DAYS_BY_CATEGORY.get(category, DEFAULT_SLA_DAYS)
    spec = CANONICAL_CATEGORY_SPECS.get(category)
    cat_label = spec['name'] if spec else category
    boost = {lvl: 0.0 for lvl in PRIORITY_LEVELS}
    if sla_days <= 2:
        boost['high'] = 0.07
        boost['medium'] = 0.04
        return boost, f'Category urgency baseline: {cat_label} ({sla_days}-day SLA target)'
    if sla_days <= 3:
        boost['high'] = 0.05
        boost['medium'] = 0.04
        return boost, f'Category urgency baseline: {cat_label} ({sla_days}-day SLA target)'
    if sla_days <= 5:
        boost['medium'] = 0.05
        boost['high'] = 0.03
        return boost, f'Category urgency baseline: {cat_label} ({sla_days}-day SLA target)'
    return boost, None


def _supporter_boost(supporter_count: int) -> Tuple[Dict[str, float], Optional[str]]:
    count = max(0, int(supporter_count or 0))
    boost = {lvl: 0.0 for lvl in PRIORITY_LEVELS}
    if count >= 10:
        boost['critical'] = 0.85
        boost['high'] = 0.95
        return boost, f'High citizen backing: {count} supporters (+urgent escalation)'
    if count >= 5:
        boost['high'] = 0.55
        boost['critical'] = 0.18
        return boost, f'Strong citizen backing: {count} supporters (+high urgency)'
    if count >= 2:
        boost['medium'] = 0.14
        boost['high'] = 0.08
        return boost, f'Neighbourhood backing: {count} supporters'
    return boost, None


class CivicPriorityPredictor:
    """Hybrid TF-IDF+LogReg + rule cues + category SLA + supporter count predictor."""

    def __init__(self) -> None:
        self.model_version = PRIORITY_FALLBACK_VERSION
        self.pipeline = None
        self.feature_names: List[str] = []
        self._fit_from_seed()

    def _fit_from_seed(self) -> None:
        seed_path = resolve_priority_seed_csv_path()
        if not seed_path:
            logger.warning('Priority seed dataset not found; using rules fallback.')
            return

        rows = load_labelled_csv(seed_path)
        texts = [row['text'].strip() for row in rows if row.get('text') and row.get('priority')]
        labels = [row['priority'].strip() for row in rows if row.get('text') and row.get('priority')]
        if len(texts) < 20 or len(set(labels)) < 2:
            logger.warning('Insufficient priority seed rows; using rules fallback.')
            return

        try:
            pipe, feature_names = build_tfidf_logreg_pipeline(texts, labels, c_value=3.0)
        except ImportError:
            logger.warning('scikit-learn not installed; using priority rules fallback.')
            return

        self.pipeline = pipe
        self.model_version = PRIORITY_MODEL_VERSION
        self.feature_names = feature_names

    def predict(
        self,
        *,
        text: str,
        category: str = 'road_pothole',
        supporter_count: int = 0,
    ) -> Dict[str, object]:
        cleaned = (text or '').strip()
        supporters = max(0, int(supporter_count or 0))
        cat_slug = (category or 'road_pothole').strip().lower()

        if not cleaned and supporters == 0:
            return {
                'level': 'medium',
                'label': PRIORITY_LABELS['medium'],
                'confidence': 0.30,
                'low_confidence': True,
                'reasons': ['Insufficient issue description; defaulting to Medium for manual review.'],
                'probabilities': {'low': 0.2, 'medium': 0.45, 'high': 0.25, 'critical': 0.1},
                'model_version': self.model_version,
                'human_override_allowed': True,
            }

        # 1. ML text probability distribution
        if self.pipeline is not None and cleaned:
            clf = self.pipeline.named_steps['clf']
            probs_arr = self.pipeline.predict_proba([cleaned])[0]
            classes = list(clf.classes_)
            ml_probs = {
                lvl: float(probs_arr[classes.index(lvl)]) if lvl in classes else 0.0
                for lvl in PRIORITY_LEVELS
            }
            ml_best = max(PRIORITY_LEVELS, key=lambda l: ml_probs[l])
            ml_cues = extract_positive_word_reasons(
                self.pipeline,
                self.feature_names,
                cleaned,
                ml_best,
                max_reasons=3,
            )
            ml_weight = 0.55
        else:
            ml_probs = {'low': 0.20, 'medium': 0.40, 'high': 0.25, 'critical': 0.15}
            ml_cues = []
            ml_weight = 0.15

        # 2. Explicit hazard & severity rule cues
        matched_cues = _match_priority_cues(cleaned)
        rule_raw = {
            lvl: len(matched_cues[lvl]) * (1.35 if lvl == 'critical' else 1.15 if lvl == 'high' else 1.0)
            for lvl in PRIORITY_LEVELS
        }
        rule_total = sum(rule_raw.values())
        if rule_total > 0:
            rule_probs = {lvl: rule_raw[lvl] / rule_total for lvl in PRIORITY_LEVELS}
            rule_weight = 0.35 if self.pipeline is not None else 0.65
        else:
            rule_probs = {'low': 0.20, 'medium': 0.45, 'high': 0.25, 'critical': 0.10}
            rule_weight = 0.15

        # 3. Context: category SLA + supporter backing
        cat_boost, cat_reason = _category_urgency_boost(cat_slug)
        sup_boost, sup_reason = _supporter_boost(supporters)

        # If critical rule cue matched, suppress low/medium drift from category baseline
        if matched_cues['critical']:
            cat_boost = {lvl: 0.0 for lvl in PRIORITY_LEVELS}
        elif matched_cues['low'] and not matched_cues['high'] and not matched_cues['critical'] and supporters < 2:
            cat_boost = {lvl: 0.0 for lvl in PRIORITY_LEVELS}

        combined = {}
        for lvl in PRIORITY_LEVELS:
            combined[lvl] = (
                ml_weight * ml_probs[lvl]
                + rule_weight * rule_probs[lvl]
                + cat_boost[lvl]
                + sup_boost[lvl]
            )

        total_score = sum(combined.values()) or 1.0
        normalized = {lvl: combined[lvl] / total_score for lvl in PRIORITY_LEVELS}
        best_level = max(PRIORITY_LEVELS, key=lambda l: normalized[l])
        raw_conf = normalized[best_level]

        # Calibrate fallback confidence honestly
        if self.pipeline is None:
            confidence = round(min(0.84, max(0.35, raw_conf)), 3)
        else:
            confidence = round(min(0.98, max(0.30, raw_conf)), 3)

        # Build concise explainable reasons
        reasons: List[str] = []
        for lvl in ('critical', 'high', 'medium', 'low'):
            if matched_cues[lvl]:
                cue_preview = ', '.join(f'"{c}"' for c in matched_cues[lvl][:2])
                reasons.append(f'Matched {lvl} severity cue: {cue_preview}')
                break
        if ml_cues:
            reasons.append(f'Text pattern cues: {", ".join(ml_cues)}')
        if sup_reason:
            reasons.append(sup_reason)
        if cat_reason and best_level in ('medium', 'high', 'critical'):
            reasons.append(cat_reason)
        if not reasons:
            reasons.append('Estimated from combined issue wording and category baseline.')

        return {
            'level': best_level,
            'label': PRIORITY_LABELS[best_level],
            'confidence': confidence,
            'low_confidence': confidence < 0.45,
            'reasons': reasons[:4],
            'probabilities': {lvl: round(normalized[lvl], 3) for lvl in PRIORITY_LEVELS},
            'model_version': self.model_version,
            'human_override_allowed': True,
        }


_priority_singleton: Optional[CivicPriorityPredictor] = None


def get_priority_predictor() -> CivicPriorityPredictor:
    global _priority_singleton
    if _priority_singleton is None:
        _priority_singleton = CivicPriorityPredictor()
    return _priority_singleton
