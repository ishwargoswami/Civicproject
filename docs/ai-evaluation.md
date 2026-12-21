# AI Evaluation Report

All numbers below are generated directly from the local deterministic benchmark (`python manage.py evaluate_ai`) using synthetic datasets (`is_synthetic=true`, zero overlap between seed training examples and held-out golden evaluation rows).

- **Model version:** `tfidf-logreg-v1.0`
- **Seed training examples (`backend/ai/data/ai_seed_examples.csv`):** 256
- **Held-out golden eval examples (`data/ai_golden_eval.csv`):** 128
- **Overall held-out accuracy:** 121/128 (94.5%)
- **Duplicate top-1 within top-3 benchmark (`precision@3`):** 4/4 (100.0%)

## Per-Category Metrics

| Category | Support | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| `road_pothole` | 32 | 0.912 | 0.969 | 0.939 |
| `garbage` | 32 | 1.000 | 0.969 | 0.984 |
| `water_drainage` | 32 | 0.969 | 0.969 | 0.969 |
| `streetlight` | 32 | 0.903 | 0.875 | 0.889 |

## Language Breakdown

| Language | Correct | Total | Accuracy |
|---|---:|---:|---:|
| `en` | 28 | 32 | 87.5% |
| `hi` | 32 | 32 | 100.0% |
| `gu` | 31 | 32 | 96.9% |
| `hinglish` | 30 | 32 | 93.8% |

## Confusion Matrix (Rows = Actual, Columns = Predicted)

| Actual \ Predicted | `road_pothole` | `garbage` | `water_drainage` | `streetlight` |
|---|---:|---:|---:|---:|
| `road_pothole` | 31 | 0 | 0 | 1 |
| `garbage` | 0 | 31 | 0 | 1 |
| `water_drainage` | 0 | 0 | 31 | 1 |
| `streetlight` | 3 | 0 | 1 | 28 |

## Reproducing This Report

```bash
cd backend
python manage.py evaluate_ai
```

## Known Limitations

- Evaluated on synthetic civic examples crafted across English, Hindi, Gujarati, and Hinglish — real field slang and code-mixed spellings may lower held-out accuracy until labelled field data is reviewed.
- Model does not train automatically on citizen submissions (`no training on user data` guardrail).
