"""Evaluation suite for AI category classification and duplicate retrieval."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from django.conf import settings

from .classifier import get_classifier, load_labelled_csv, resolve_seed_csv_path

CATEGORIES = ('road_pothole', 'garbage', 'water_drainage', 'streetlight')
LANGUAGES = ('en', 'hi', 'gu', 'hinglish')

# Held-out synthetic duplicate benchmark (pairs of candidate open issues + query text)
SYNTHETIC_DUPLICATE_BENCHMARK = [
    {
        'query': 'Deep pothole near Indiranagar metro gate causing skids',
        'relevant_id': 'dup_1',
        'candidates': [
            ('dup_1', 'Waterlogged pothole outside Indiranagar metro station gate'),
            ('dup_2', 'Overflowing dustbin beside vegetable market entrance'),
            ('dup_3', 'Streetlight pole dead along hospital approach road'),
            ('dup_4', 'Burst water pipeline flooding lane behind fire station'),
        ],
    },
    {
        'query': 'गाँधीनगर सेक्टर 21 में कचरा कई दिनों से नहीं उठाया गया',
        'relevant_id': 'dup_5',
        'candidates': [
            ('dup_5', 'सेक्टर 21 बाजार के बाहर कचरा गाड़ी न आने से कूड़ा जमा है'),
            ('dup_6', 'सेक्टर 21 मुख्य मार्ग पर रात से स्ट्रीटलाइट बंद है'),
            ('dup_7', 'सड़क के किनारे गहरा गड्ढा है'),
        ],
    },
    {
        'query': 'Navrangpura sewer manhole overflowing black water in lane',
        'relevant_id': 'dup_8',
        'candidates': [
            ('dup_9', 'Broken streetlight pole near CG Road crossing'),
            ('dup_8', 'Choked sewer chamber leaking foul wastewater near Navrangpura lane'),
            ('dup_10', 'Uncollected plastic waste sacks near park wall'),
        ],
    },
    {
        'query': 'Bopal bridge five LED streetlights dark at night',
        'relevant_id': 'dup_11',
        'candidates': [
            ('dup_12', 'Pothole and loose gravel on Bopal approach road'),
            ('dup_11', 'Five dead LED street lamps along Bopal bridge stretch'),
            ('dup_13', 'Garbage compactor overflowing behind shopping complex'),
        ],
    },
]


def resolve_golden_eval_csv_path() -> Optional[Path]:
    base_dir = Path(getattr(settings, 'BASE_DIR', Path(__file__).resolve().parent.parent))
    candidates = [
        base_dir.parent / 'data' / 'ai_golden_eval.csv',
        base_dir / 'data' / 'ai_golden_eval.csv',
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def _compute_classification_metrics(rows: List[Dict[str, str]]) -> Dict[str, object]:
    classifier = get_classifier()
    total = len(rows)
    correct = 0

    confusion: Dict[str, Dict[str, int]] = {
        true_c: {pred_c: 0 for pred_c in CATEGORIES}
        for true_c in CATEGORIES
    }
    lang_stats: Dict[str, Dict[str, int]] = {
        lang: {'total': 0, 'correct': 0} for lang in LANGUAGES
    }

    for row in rows:
        truth = row['category'].strip()
        lang = row['language'].strip()
        pred = classifier.predict(row['text'])['category']
        if truth in confusion and pred in confusion[truth]:
            confusion[truth][pred] += 1
        if pred == truth:
            correct += 1
        if lang in lang_stats:
            lang_stats[lang]['total'] += 1
            if pred == truth:
                lang_stats[lang]['correct'] += 1

    per_category = {}
    for cat in CATEGORIES:
        tp = confusion[cat][cat]
        fp = sum(confusion[other][cat] for other in CATEGORIES if other != cat)
        fn = sum(confusion[cat][other] for other in CATEGORIES if other != cat)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        per_category[cat] = {
            'support': tp + fn,
            'precision': round(precision, 4),
            'recall': round(recall, 4),
            'f1': round(f1, 4),
        }

    per_language = {
        lang: {
            'total': stat['total'],
            'correct': stat['correct'],
            'accuracy': round(stat['correct'] / stat['total'], 4) if stat['total'] else 0.0,
        }
        for lang, stat in lang_stats.items()
    }

    return {
        'model_version': classifier.model_version,
        'total_eval': total,
        'correct': correct,
        'accuracy': round(correct / total, 4) if total else 0.0,
        'per_category': per_category,
        'per_language': per_language,
        'confusion_matrix': confusion,
    }


def _compute_duplicate_precision_at_3() -> Dict[str, object]:
    hits = 0
    total = len(SYNTHETIC_DUPLICATE_BENCHMARK)
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        for case in SYNTHETIC_DUPLICATE_BENCHMARK:
            docs = [text for _, text in case['candidates']]
            ids = [cid for cid, _ in case['candidates']]
            vec = TfidfVectorizer(ngram_range=(1, 2), token_pattern=r'[^\s,.!?;:"\'()\[\]/]+', sublinear_tf=True)
            mat = vec.fit_transform([case['query']] + docs)
            sims = cosine_similarity(mat[0:1], mat[1:])[0]
            ranked = sorted(zip(ids, sims), key=lambda item: item[1], reverse=True)
            top1_id = ranked[0][0] if ranked else None
            top3_ids = [cid for cid, _ in ranked[:3]]
            if case['relevant_id'] in top3_ids and top1_id == case['relevant_id']:
                hits += 1
    except Exception:
        hits = 0

    return {
        'cases': total,
        'top1_hits': hits,
        'precision_at_3': round(hits / total, 4) if total else 0.0,
    }


def run_full_evaluation() -> Dict[str, object]:
    seed_path = resolve_seed_csv_path()
    eval_path = resolve_golden_eval_csv_path()
    if not seed_path or not eval_path:
        raise FileNotFoundError('Missing data/ai_seed_examples.csv or data/ai_golden_eval.csv')

    seed_rows = load_labelled_csv(seed_path)
    eval_rows = load_labelled_csv(eval_path)
    cls_metrics = _compute_classification_metrics(eval_rows)
    dup_metrics = _compute_duplicate_precision_at_3()

    return {
        'generated_at_utc': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
        'seed_count': len(seed_rows),
        'eval_count': len(eval_rows),
        'classification': cls_metrics,
        'duplicates': dup_metrics,
    }


def render_evaluation_markdown(results: Dict[str, object]) -> str:
    cls = results['classification']
    dup = results['duplicates']
    per_cat = cls['per_category']
    per_lang = cls['per_language']
    cm = cls['confusion_matrix']

    lines = [
        '# AI Evaluation Report',
        '',
        'All numbers below are generated directly from the local deterministic benchmark (`python manage.py evaluate_ai`) using synthetic datasets (`is_synthetic=true`, zero overlap between seed training examples and held-out golden evaluation rows).',
        '',
        f"- **Model version:** `{cls['model_version']}`",
        f"- **Seed training examples (`backend/ai/data/ai_seed_examples.csv`):** {results['seed_count']}",
        f"- **Held-out golden eval examples (`data/ai_golden_eval.csv`):** {results['eval_count']}",
        f"- **Overall held-out accuracy:** {cls['correct']}/{cls['total_eval']} ({cls['accuracy'] * 100:.1f}%)",
        f"- **Duplicate top-1 within top-3 benchmark (`precision@3`):** {dup['top1_hits']}/{dup['cases']} ({dup['precision_at_3'] * 100:.1f}%)",
        '',
        '## Per-Category Metrics',
        '',
        '| Category | Support | Precision | Recall | F1 |',
        '|---|---:|---:|---:|---:|',
    ]
    for cat in CATEGORIES:
        m = per_cat[cat]
        lines.append(
            f"| `{cat}` | {m['support']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} |"
        )

    lines.extend([
        '',
        '## Language Breakdown',
        '',
        '| Language | Correct | Total | Accuracy |',
        '|---|---:|---:|---:|',
    ])
    for lang in LANGUAGES:
        m = per_lang[lang]
        lines.append(
            f"| `{lang}` | {m['correct']} | {m['total']} | {m['accuracy'] * 100:.1f}% |"
        )

    lines.extend([
        '',
        '## Confusion Matrix (Rows = Actual, Columns = Predicted)',
        '',
        '| Actual \\ Predicted | `road_pothole` | `garbage` | `water_drainage` | `streetlight` |',
        '|---|---:|---:|---:|---:|',
    ])
    for actual in CATEGORIES:
        row_cells = ' | '.join(str(cm[actual][pred]) for pred in CATEGORIES)
        lines.append(f'| `{actual}` | {row_cells} |')

    lines.extend([
        '',
        '## Reproducing This Report',
        '',
        '```bash',
        'cd backend',
        'python manage.py evaluate_ai',
        '```',
        '',
        '## Known Limitations',
        '',
        '- Evaluated on synthetic civic examples crafted across English, Hindi, Gujarati, and Hinglish — real field slang and code-mixed spellings may lower held-out accuracy until labelled field data is reviewed.',
        '- Model does not train automatically on citizen submissions (`no training on user data` guardrail).',
        '',
    ])
    return '\n'.join(lines)


def write_evaluation_report(output_path: Optional[Path] = None) -> Path:
    results = run_full_evaluation()
    md = render_evaluation_markdown(results)
    base_dir = Path(getattr(settings, 'BASE_DIR', Path(__file__).resolve().parent.parent))
    target = output_path or (base_dir.parent / 'docs' / 'ai-evaluation.md')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(md, encoding='utf-8')
    return target
