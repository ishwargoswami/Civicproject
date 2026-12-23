# AI Evaluation Report

All numbers below are generated directly from the local deterministic benchmark (`python manage.py evaluate_ai`) using synthetic datasets (`is_synthetic=true`, zero overlap between seed training examples and held-out golden evaluation rows).

## Summary

- **Category model version:** `tfidf-logreg-v1.0`
- **Category seed / held-out eval rows:** 256 / 128
- **Category held-out accuracy:** 122/128 (95.3%)
- **Priority model version:** `priority-hybrid-v1.0`
- **Priority seed / held-out eval rows:** 160 / 96
- **Priority held-out accuracy:** 93/96 (96.9%)
- **Duplicate ensemble top-1 benchmark (`word + char_wb`):** 6/6 (100.0%) vs word-only baseline 5/6 (83.3%)

## Category Classification — Per-Category Metrics

| Category | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| `road_pothole` | 32 | 0.912 | 0.969 | 0.939 |
| `garbage` | 32 | 1.000 | 1.000 | 1.000 |
| `water_drainage` | 32 | 0.969 | 0.969 | 0.969 |
| `streetlight` | 32 | 0.933 | 0.875 | 0.903 |

### Category Classification — Language Breakdown

| Language | Correct | Total | Accuracy |
|---|---:|---:|---:|
| `en` | 29 | 32 | 90.6% |
| `hi` | 32 | 32 | 100.0% |
| `gu` | 31 | 32 | 96.9% |
| `hinglish` | 30 | 32 | 93.8% |

### Category Classification — Confusion Matrix (Rows = Actual, Columns = Predicted)

| Actual \ Predicted | `road_pothole` | `garbage` | `water_drainage` | `streetlight` |
|---|---:|---:|---:|---:|
| `road_pothole` | 31 | 0 | 0 | 1 |
| `garbage` | 0 | 32 | 0 | 0 |
| `water_drainage` | 0 | 0 | 31 | 1 |
| `streetlight` | 3 | 0 | 1 | 28 |

## Priority / Severity Prediction — Per-Priority Metrics

| Priority | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| `low` | 25 | 1.000 | 0.960 | 0.980 |
| `medium` | 23 | 0.920 | 1.000 | 0.958 |
| `high` | 25 | 0.960 | 0.960 | 0.960 |
| `critical` | 23 | 1.000 | 0.957 | 0.978 |

### Priority / Severity Prediction — Language Breakdown

| Language | Correct | Total | Accuracy |
|---|---:|---:|---:|
| `en` | 23 | 24 | 95.8% |
| `hi` | 24 | 24 | 100.0% |
| `gu` | 24 | 24 | 100.0% |
| `hinglish` | 22 | 24 | 91.7% |

### Priority / Severity Prediction — Confusion Matrix (Rows = Actual, Columns = Predicted)

| Actual \ Predicted | `low` | `medium` | `high` | `critical` |
|---|---:|---:|---:|---:|
| `low` | 24 | 1 | 0 | 0 |
| `medium` | 0 | 23 | 0 | 0 |
| `high` | 0 | 1 | 24 | 0 |
| `critical` | 0 | 0 | 1 | 22 |

## Reproducing This Report

```bash
cd backend
python manage.py evaluate_ai
```

## Known Limitations

- Evaluated on synthetic civic examples crafted across English, Hindi, Gujarati, and Hinglish — real field slang and code-mixed spellings may lower held-out accuracy until labelled field data is reviewed.
- Priority predictions combine text cues, category SLA baseline, and supporter count, and remain advisory: citizens and verified officials can override any priority label.
- Duplicate benchmark includes 6 synthetic queries (2 Hinglish spelling-variant pairs); broader production recall depends on local wording and GPS accuracy.
- Models do not train automatically on citizen submissions (`no training on user data` guardrail).
