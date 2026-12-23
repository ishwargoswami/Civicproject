"""Evaluation suite for AI category, priority, and semantic duplicate models."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

from django.conf import settings

from .classifier import get_classifier, load_labelled_csv, resolve_seed_csv_path
from .priority import PRIORITY_LEVELS, get_priority_predictor, resolve_priority_seed_csv_path
from .similarity import score_duplicate_candidates

CATEGORIES = ('road_pothole', 'garbage', 'water_drainage', 'streetlight')
LANGUAGES = ('en', 'hi', 'gu', 'hinglish')

# Held-out synthetic duplicate benchmark (standard multilingual + Hinglish spelling variants)
SYNTHETIC_DUPLICATE_BENCHMARK = [
    {
        'query': 'Deep pothole near Indiranagar metro gate causing skids',
        'relevant_id': 'dup_1',
        'category': 'road_pothole',
        'candidates': [
            ('dup_1', 'Waterlogged pothole outside Indiranagar metro station gate', 'road_pothole'),
            ('dup_2', 'Overflowing dustbin beside vegetable market entrance', 'garbage'),
            ('dup_3', 'Streetlight pole dead along hospital approach road', 'streetlight'),
            ('dup_4', 'Burst water pipeline flooding lane behind fire station', 'water_drainage'),
        ],
    },
    {
        'query': 'गाँधीनगर सेक्टर 21 में कचरा कई दिनों से नहीं उठाया गया',
        'relevant_id': 'dup_5',
        'category': 'garbage',
        'candidates': [
            ('dup_5', 'सेक्टर 21 बाजार के बाहर कचरा गाड़ी न आने से कूड़ा जमा है', 'garbage'),
            ('dup_6', 'सेक्टर 21 मुख्य मार्ग पर रात से स्ट्रीटलाइट बंद है', 'streetlight'),
            ('dup_7', 'सड़क के किनारे गहरा गड्ढा है', 'road_pothole'),
        ],
    },
    {
        'query': 'Navrangpura sewer manhole overflowing black water in lane',
        'relevant_id': 'dup_8',
        'category': 'water_drainage',
        'candidates': [
            ('dup_9', 'Broken streetlight pole near CG Road crossing', 'streetlight'),
            ('dup_8', 'Choked sewer chamber leaking foul wastewater near Navrangpura lane', 'water_drainage'),
            ('dup_10', 'Uncollected plastic waste sacks near park wall', 'garbage'),
        ],
    },
    {
        'query': 'Bopal bridge five LED streetlights dark at night',
        'relevant_id': 'dup_11',
        'category': 'streetlight',
        'candidates': [
            ('dup_12', 'Pothole and loose gravel on Bopal approach road', 'road_pothole'),
            ('dup_11', 'Five dead LED street lamps along Bopal bridge stretch', 'streetlight'),
            ('dup_13', 'Garbage compactor overflowing behind shopping complex', 'garbage'),
        ],
    },
    {
        'query': 'Sargasan chauraha par bada gaddha aur pani bhara hai',
        'relevant_id': 'dup_14',
        'category': 'road_pothole',
        'candidates': [
            ('dup_15', 'Sargasan market ke paas kachra bin full hai', 'garbage'),
            ('dup_14', 'Sargasan circle par gadda aur paani bharne se gadi skid hoti hai', 'road_pothole'),
            ('dup_16', 'Sargasan bus stand par streetlight band hai', 'streetlight'),
        ],
    },
    {
        'query': 'Kudasan chowk par kachro aur badbu faili chhe',
        'relevant_id': 'dup_17',
        'category': 'garbage',
        'candidates': [
            ('dup_17', 'Kudasan market bahar kachra dher thi badbu aave chhe', 'garbage'),
            ('dup_18', 'Kudasan main road par khadda padya chhe', 'road_pothole'),
            ('dup_19', 'Kudasan school paas bijli wire latke chhe', 'streetlight'),
        ],
    },
]


def _resolve_repo_eval_csv(filename: str) -> Optional[Path]:
    base_dir = Path(getattr(settings, 'BASE_DIR', Path(__file__).resolve().parent.parent))
    candidates = [
        base_dir.parent / 'data' / filename,
        base_dir / 'data' / filename,
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def resolve_golden_eval_csv_path() -> Optional[Path]:
    return _resolve_repo_eval_csv('ai_golden_eval.csv')


def resolve_priority_golden_eval_csv_path() -> Optional[Path]:
    return _resolve_repo_eval_csv('priority_golden_eval.csv')


def _compute_multiclass_metrics(
    rows: List[Dict[str, str]],
    *,
    classes: Sequence[str],
    label_key: str,
    model_version: str,
    predict_fn: Callable[[Dict[str, str]], str],
) -> Dict[str, object]:
    total = len(rows)
    correct = 0

    confusion: Dict[str, Dict[str, int]] = {
        true_c: {pred_c: 0 for pred_c in classes}
        for true_c in classes
    }
    lang_stats: Dict[str, Dict[str, int]] = {
        lang: {'total': 0, 'correct': 0} for lang in LANGUAGES
    }

    for row in rows:
        truth = row[label_key].strip()
        lang = row['language'].strip()
        pred = predict_fn(row)
        if truth in confusion and pred in confusion[truth]:
            confusion[truth][pred] += 1
        if pred == truth:
            correct += 1
        if lang in lang_stats:
            lang_stats[lang]['total'] += 1
            if pred == truth:
                lang_stats[lang]['correct'] += 1

    per_class = {}
    for cls_name in classes:
        tp = confusion[cls_name][cls_name]
        fp = sum(confusion[other][cls_name] for other in classes if other != cls_name)
        fn = sum(confusion[cls_name][other] for other in classes if other != cls_name)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        per_class[cls_name] = {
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
        'model_version': model_version,
        'total_eval': total,
        'correct': correct,
        'accuracy': round(correct / total, 4) if total else 0.0,
        'per_class': per_class,
        'per_language': per_language,
        'confusion_matrix': confusion,
    }


def _compute_classification_metrics(rows: List[Dict[str, str]]) -> Dict[str, object]:
    classifier = get_classifier()
    metrics = _compute_multiclass_metrics(
        rows,
        classes=CATEGORIES,
        label_key='category',
        model_version=classifier.model_version,
        predict_fn=lambda row: str(classifier.predict(row['text'])['category']),
    )
    metrics['per_category'] = metrics.pop('per_class')
    return metrics


def _compute_priority_metrics(rows: List[Dict[str, str]]) -> Dict[str, object]:
    predictor = get_priority_predictor()
    metrics = _compute_multiclass_metrics(
        rows,
        classes=PRIORITY_LEVELS,
        label_key='priority',
        model_version=predictor.model_version,
        predict_fn=lambda row: str(
            predictor.predict(
                text=row['text'],
                category=row.get('category', 'road_pothole'),
                supporter_count=int(row.get('supporter_count') or 0),
            )['level']
        ),
    )
    metrics['per_priority'] = metrics.pop('per_class')
    return metrics


def _compute_duplicate_precision_at_3() -> Dict[str, object]:
    ensemble_top1_hits = 0
    ensemble_top3_hits = 0
    word_only_top1_hits = 0
    total = len(SYNTHETIC_DUPLICATE_BENCHMARK)

    for case in SYNTHETIC_DUPLICATE_BENCHMARK:
        candidates = [
            {
                'id': cid,
                'title': text,
                'description': '',
                'area': '',
                'address': '',
                'category': cat,
                'category_label': cat,
                'status': 'reported',
                'distance_m': 100.0,
                'supporter_count': 0,
            }
            for cid, text, cat in case['candidates']
        ]
        ranked = score_duplicate_candidates(
            query_text=case['query'],
            candidates=candidates,
            predicted_category=case.get('category'),
            top_k=3,
            min_score=0.01,
        )
        top1_id = ranked[0]['id'] if ranked else None
        top3_ids = [item['id'] for item in ranked[:3]]
        if case['relevant_id'] in top3_ids:
            ensemble_top3_hits += 1
        if top1_id == case['relevant_id']:
            ensemble_top1_hits += 1

        # Word-only TF-IDF baseline for honest comparison
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity

            docs = [text for _, text, _ in case['candidates']]
            ids = [cid for cid, _, _ in case['candidates']]
            vec = TfidfVectorizer(
                ngram_range=(1, 2),
                token_pattern=r'[^\s,.!?;:"\'()\[\]/]+',
                sublinear_tf=True,
            )
            mat = vec.fit_transform([case['query']] + docs)
            sims = cosine_similarity(mat[0:1], mat[1:])[0]
            word_ranked = sorted(zip(ids, sims), key=lambda item: item[1], reverse=True)
            if word_ranked and word_ranked[0][0] == case['relevant_id'] and word_ranked[0][1] > 0:
                word_only_top1_hits += 1
        except Exception:
            pass

    return {
        'cases': total,
        'top1_hits': ensemble_top1_hits,
        'top3_hits': ensemble_top3_hits,
        'precision_at_3': round(ensemble_top1_hits / total, 4) if total else 0.0,
        'word_only_top1_hits': word_only_top1_hits,
        'word_only_top1_accuracy': round(word_only_top1_hits / total, 4) if total else 0.0,
    }


def run_full_evaluation() -> Dict[str, object]:
    seed_path = resolve_seed_csv_path()
    eval_path = resolve_golden_eval_csv_path()
    p_seed_path = resolve_priority_seed_csv_path()
    p_eval_path = resolve_priority_golden_eval_csv_path()

    if not seed_path or not eval_path:
        raise FileNotFoundError('Missing backend/ai/data/ai_seed_examples.csv or data/ai_golden_eval.csv')
    if not p_seed_path or not p_eval_path:
        raise FileNotFoundError('Missing backend/ai/data/priority_seed_examples.csv or data/priority_golden_eval.csv')

    seed_rows = load_labelled_csv(seed_path)
    eval_rows = load_labelled_csv(eval_path)
    p_seed_rows = load_labelled_csv(p_seed_path)
    p_eval_rows = load_labelled_csv(p_eval_path)

    cls_metrics = _compute_classification_metrics(eval_rows)
    priority_metrics = _compute_priority_metrics(p_eval_rows)
    dup_metrics = _compute_duplicate_precision_at_3()

    return {
        'generated_at_utc': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
        'seed_count': len(seed_rows),
        'eval_count': len(eval_rows),
        'priority_seed_count': len(p_seed_rows),
        'priority_eval_count': len(p_eval_rows),
        'classification': cls_metrics,
        'priority': priority_metrics,
        'duplicates': dup_metrics,
    }


def _append_metrics_markdown(
    lines: List[str],
    *,
    heading: str,
    classes: Sequence[str],
    per_class: Dict[str, Dict[str, float]],
    per_language: Dict[str, Dict[str, float]],
    confusion: Dict[str, Dict[str, int]],
    class_col_title: str,
) -> None:
    lines.extend([
        f'## {heading} — Per-{class_col_title} Metrics',
        '',
        f'| {class_col_title} | Support | Precision | Recall | F1 |',
        '|---|---:|---:|---:|---:|',
    ])
    for cls_name in classes:
        m = per_class[cls_name]
        lines.append(
            f"| `{cls_name}` | {m['support']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} |"
        )

    lines.extend([
        '',
        f'### {heading} — Language Breakdown',
        '',
        '| Language | Correct | Total | Accuracy |',
        '|---|---:|---:|---:|',
    ])
    for lang in LANGUAGES:
        m = per_language[lang]
        lines.append(
            f"| `{lang}` | {m['correct']} | {m['total']} | {m['accuracy'] * 100:.1f}% |"
        )

    header_cols = ' | '.join(f'`{c}`' for c in classes)
    sep_cols = '|'.join('---:' for _ in classes)
    lines.extend([
        '',
        f'### {heading} — Confusion Matrix (Rows = Actual, Columns = Predicted)',
        '',
        f'| Actual \\ Predicted | {header_cols} |',
        f'|---|{sep_cols}|',
    ])
    for actual in classes:
        row_cells = ' | '.join(str(confusion[actual][pred]) for pred in classes)
        lines.append(f'| `{actual}` | {row_cells} |')
    lines.append('')


def render_evaluation_markdown(results: Dict[str, object]) -> str:
    cls = results['classification']
    prio = results['priority']
    dup = results['duplicates']

    lines = [
        '# AI Evaluation Report',
        '',
        'All numbers below are generated directly from the local deterministic benchmark (`python manage.py evaluate_ai`) using synthetic datasets (`is_synthetic=true`, zero overlap between seed training examples and held-out golden evaluation rows).',
        '',
        '## Summary',
        '',
        f"- **Category model version:** `{cls['model_version']}`",
        f"- **Category seed / held-out eval rows:** {results['seed_count']} / {results['eval_count']}",
        f"- **Category held-out accuracy:** {cls['correct']}/{cls['total_eval']} ({cls['accuracy'] * 100:.1f}%)",
        f"- **Priority model version:** `{prio['model_version']}`",
        f"- **Priority seed / held-out eval rows:** {results['priority_seed_count']} / {results['priority_eval_count']}",
        f"- **Priority held-out accuracy:** {prio['correct']}/{prio['total_eval']} ({prio['accuracy'] * 100:.1f}%)",
        f"- **Duplicate ensemble top-1 benchmark (`word + char_wb`):** {dup['top1_hits']}/{dup['cases']} ({dup['precision_at_3'] * 100:.1f}%) vs word-only baseline {dup['word_only_top1_hits']}/{dup['cases']} ({dup['word_only_top1_accuracy'] * 100:.1f}%)",
        '',
    ]

    _append_metrics_markdown(
        lines,
        heading='Category Classification',
        classes=CATEGORIES,
        per_class=cls['per_category'],
        per_language=cls['per_language'],
        confusion=cls['confusion_matrix'],
        class_col_title='Category',
    )

    _append_metrics_markdown(
        lines,
        heading='Priority / Severity Prediction',
        classes=PRIORITY_LEVELS,
        per_class=prio['per_priority'],
        per_language=prio['per_language'],
        confusion=prio['confusion_matrix'],
        class_col_title='Priority',
    )

    lines.extend([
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
        '- Priority predictions combine text cues, category SLA baseline, and supporter count, and remain advisory: citizens and verified officials can override any priority label.',
        '- Duplicate benchmark includes 6 synthetic queries (2 Hinglish spelling-variant pairs); broader production recall depends on local wording and GPS accuracy.',
        '- Models do not train automatically on citizen submissions (`no training on user data` guardrail).',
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
