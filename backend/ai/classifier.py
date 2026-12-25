"""Deterministic TF-IDF + LogisticRegression classifier for civic categories with rules fallback."""
from __future__ import annotations

import csv
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from django.conf import settings
from issues.constants import CANONICAL_CATEGORY_SPECS

logger = logging.getLogger(__name__)

MODEL_VERSION = 'tfidf-logreg-v1.0'
FALLBACK_MODEL_VERSION = 'rules-fallback-v1.0'

TOKEN_RE = re.compile(r'[^\s,.!?;:"\'()\[\]/]+', re.UNICODE)

RULE_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    'road_pothole': (
        'pothole', 'potholes', 'road', 'asphalt', 'tarmac', 'footpath',
        'pavement', 'speed breaker', 'breaker', 'manhole', 'divider', 'bridge',
        'crater', 'tar', 'bitumen', 'paver', 'saddle', 'gadda', 'gaddhe',
        'gaddha', 'sadak', 'khadda', 'khaada', 'rasto', 'rasta', 'sariya',
        'गड्ढा', 'गड्ढे', 'खड्डा', 'सड़क', 'फुटपाथ', 'डामर', 'रोड', 'ખાડો', 'ખાડા', 'રસ્તો', 'રોડ', 'ડામર', 'ફૂટપાથ',
    ),
    'garbage': (
        'garbage', 'trash', 'waste', 'rubbish', 'dustbin', 'bin', 'litter',
        'dump', 'dumping', 'compactor', 'sweeping', 'wrappers', 'rotten',
        'plastic', 'kachra', 'kachro', 'kooda', 'badbu', 'gandagi', 'safai',
        'कचरा', 'कूड़ा', 'कूड़ादान', 'बदबू', 'डस्टबिन', 'मलबा', 'कूड़े', 'गंदगी', 'કચરો', 'કચરા', 'કચરાપેટી', 'ગંદકી', 'દુર્ગંધ', 'kude', 'kuda',
    ),
    'water_drainage': (
        'water', 'drain', 'drainage', 'sewer', 'sewage', 'gutter', 'pipe',
        'pipeline', 'leak', 'leakage', 'waterlogging', 'flood', 'flooding',
        'culvert', 'standpost', 'tap', 'paani', 'pani', 'nala', 'nali', 'naala',
        'gatar', 'jalbharao', 'पानी', 'नाला', 'नाली', 'सीवर', 'पाइपलाइन', 'जलभराव', 'नाले', 'नल', 'पाइप', 'પાણી', 'ગટર', 'પાઈપલાઈન', 'પાઈપ', 'પાઇપ', 'નળ',
    ),
    'streetlight': (
        'streetlight', 'streetlights', 'lamp', 'light', 'lights', 'luminaire',
        'bulb', 'pole', 'dark', 'darkness', 'flickering', 'flicker', 'floodlight',
        'photocell', 'timer', 'sparking', 'wire', 'wires', 'batti', 'bijli',
        'andhera', 'khamba', 'स्ट्रीटलाइट', 'अंधेरा', 'खंभा', 'बत्ती', 'बिजली', 'लाइट', 'खंभे', 'બલ્બ', 'સ્ટ્રીટલાઈટ', 'લાઈટ', 'લાઇટ', 'બત્તી', 'અંધારું', 'થાંભલો', 'થાંભલા',
    ),
}


def resolve_seed_csv_path() -> Optional[Path]:
    package_dir = Path(__file__).resolve().parent
    base_dir = Path(getattr(settings, 'BASE_DIR', package_dir.parent))
    candidates = [
        package_dir / 'data' / 'ai_seed_examples.csv',
        base_dir / 'ai' / 'data' / 'ai_seed_examples.csv',
        base_dir / 'data' / 'ai_seed_examples.csv',
        base_dir.parent / 'data' / 'ai_seed_examples.csv',
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def load_labelled_csv(csv_path: Path) -> List[Dict[str, str]]:
    with csv_path.open('r', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def build_tfidf_logreg_pipeline(texts: List[str], labels: List[str], *, c_value: float = 3.0):
    """Fit shared word + char_wb TF-IDF + LogisticRegression pipeline if sklearn is installed."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import FeatureUnion, Pipeline

    union = FeatureUnion(
        [
            (
                'word',
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    token_pattern=r'[^\s,.!?;:"\'()\[\]/]+',
                    min_df=1,
                ),
            ),
            (
                'char',
                TfidfVectorizer(
                    analyzer='char_wb',
                    ngram_range=(3, 5),
                    min_df=2,
                    sublinear_tf=True,
                ),
            ),
        ]
    )
    clf = LogisticRegression(
        C=c_value,
        solver='lbfgs',
        max_iter=1000,
        random_state=42,
    )
    pipe = Pipeline([('features', union), ('clf', clf)])
    pipe.fit(texts, labels)
    word_vec = union.transformer_list[0][1]
    return pipe, list(word_vec.get_feature_names_out())


def extract_positive_word_reasons(
    pipeline,
    feature_names: List[str],
    text: str,
    predicted_label: str,
    max_reasons: int = 4,
) -> List[str]:
    """Return highest-weight positive word n-gram features present in text."""
    if pipeline is None or not feature_names:
        return []
    clf = pipeline.named_steps['clf']
    union = pipeline.named_steps['features']
    word_vec = union.transformer_list[0][1]

    classes = list(clf.classes_)
    if predicted_label not in classes:
        return []
    class_idx = classes.index(predicted_label)
    word_coefs = clf.coef_[class_idx][: len(feature_names)]
    word_weights = {
        feature_names[idx]: float(word_coefs[idx])
        for idx in range(len(feature_names))
    }

    analyzer = word_vec.build_analyzer()
    seen = set()
    scored_terms = []
    for token in analyzer(text):
        if token in seen:
            continue
        seen.add(token)
        weight = word_weights.get(token, 0.0)
        if weight > 0.05:
            scored_terms.append((weight, token))

    scored_terms.sort(key=lambda item: item[0], reverse=True)
    return [term for _, term in scored_terms[:max_reasons]]


class CivicCategoryClassifier:
    """Calibrated local classifier using seed examples with safe rules fallback."""

    def __init__(self) -> None:
        self.model_version = FALLBACK_MODEL_VERSION
        self.pipeline = None
        self.feature_names: List[str] = []
        self._fit_from_seed()

    def _fit_from_seed(self) -> None:
        seed_path = resolve_seed_csv_path()
        if not seed_path:
            logger.warning('AI seed dataset not found; using rules fallback.')
            return

        rows = load_labelled_csv(seed_path)
        texts = [row['text'].strip() for row in rows if row.get('text') and row.get('category')]
        labels = [row['category'].strip() for row in rows if row.get('text') and row.get('category')]
        if len(texts) < 20 or len(set(labels)) < 2:
            logger.warning('Insufficient seed rows; using rules fallback.')
            return

        try:
            pipe, feature_names = build_tfidf_logreg_pipeline(texts, labels, c_value=3.0)
        except ImportError:
            logger.warning('scikit-learn not installed; using rules fallback.')
            return

        self.pipeline = pipe
        self.model_version = MODEL_VERSION
        self.feature_names = feature_names

    def _extract_ml_reasons(self, text: str, predicted_category: str, max_reasons: int = 4) -> List[str]:
        return extract_positive_word_reasons(
            self.pipeline,
            self.feature_names,
            text,
            predicted_category,
            max_reasons=max_reasons,
        )

    def _rule_based_classify(self, text: str) -> Dict[str, object]:
        lowered = (text or '').lower()
        tokens = set(TOKEN_RE.findall(lowered))
        scores: Dict[str, float] = {slug: 0.0 for slug in RULE_KEYWORDS}
        matched_terms: Dict[str, List[str]] = {slug: [] for slug in RULE_KEYWORDS}

        for slug, keywords in RULE_KEYWORDS.items():
            for kw in keywords:
                if ' ' in kw:
                    hit = kw in lowered
                else:
                    hit = kw in tokens or kw in lowered
                if hit:
                    scores[slug] += 1.0
                    matched_terms[slug].append(kw)

        total = sum(scores.values())
        if total <= 0:
            probs = {slug: 0.25 for slug in CANONICAL_CATEGORY_SPECS}
            return {
                'category': 'road_pothole',
                'category_label': CANONICAL_CATEGORY_SPECS['road_pothole']['name'],
                'confidence': 0.25,
                'low_confidence': True,
                'reasons': [],
                'model_version': FALLBACK_MODEL_VERSION,
                'probabilities': probs,
            }

        best_slug = max(scores, key=lambda s: scores[s])
        # Keep fallback probability honest and strictly capped below ML certainty
        raw_conf = scores[best_slug] / total
        calibrated_conf = round(min(0.82, max(0.35, 0.45 + 0.37 * raw_conf)), 3)
        probs = {
            slug: round((scores[slug] + 0.25) / (total + 1.0), 3)
            for slug in CANONICAL_CATEGORY_SPECS
        }
        return {
            'category': best_slug,
            'category_label': CANONICAL_CATEGORY_SPECS[best_slug]['name'],
            'confidence': calibrated_conf,
            'low_confidence': calibrated_conf < 0.45,
            'reasons': matched_terms[best_slug][:4],
            'model_version': FALLBACK_MODEL_VERSION,
            'probabilities': probs,
        }

    def predict(self, text: str) -> Dict[str, object]:
        cleaned = (text or '').strip()
        tokens = TOKEN_RE.findall(cleaned)
        if not cleaned or len(tokens) == 0:
            return {
                'category': 'road_pothole',
                'category_label': CANONICAL_CATEGORY_SPECS['road_pothole']['name'],
                'confidence': 0.25,
                'low_confidence': True,
                'reasons': [],
                'model_version': self.model_version,
                'probabilities': {slug: 0.25 for slug in CANONICAL_CATEGORY_SPECS},
            }

        if self.pipeline is None:
            return self._rule_based_classify(cleaned)

        clf = self.pipeline.named_steps['clf']
        probs_arr = self.pipeline.predict_proba([cleaned])[0]
        classes = list(clf.classes_)
        best_idx = int(max(range(len(probs_arr)), key=lambda i: probs_arr[i]))
        best_category = classes[best_idx]
        raw_confidence = float(probs_arr[best_idx])

        # Guard against uncalibrated confidence on very short or out-of-vocab inputs
        reasons = self._extract_ml_reasons(cleaned, best_category)
        if len(tokens) == 1 and not reasons:
            confidence = round(min(raw_confidence, 0.40), 3)
        elif not reasons and raw_confidence > 0.55:
            confidence = round(0.55 + (raw_confidence - 0.55) * 0.4, 3)
        else:
            confidence = round(raw_confidence, 3)

        probabilities = {
            classes[idx]: round(float(probs_arr[idx]), 3)
            for idx in range(len(classes))
        }
        spec = CANONICAL_CATEGORY_SPECS.get(best_category, {})
        return {
            'category': best_category,
            'category_label': spec.get('name', best_category),
            'confidence': confidence,
            'low_confidence': confidence < 0.45,
            'reasons': reasons,
            'model_version': self.model_version,
            'probabilities': probabilities,
        }


_classifier_singleton: Optional[CivicCategoryClassifier] = None


def get_classifier() -> CivicCategoryClassifier:
    global _classifier_singleton
    if _classifier_singleton is None:
        _classifier_singleton = CivicCategoryClassifier()
    return _classifier_singleton
