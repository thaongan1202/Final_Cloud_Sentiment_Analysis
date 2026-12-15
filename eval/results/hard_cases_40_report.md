# Ket qua danh gia: hard_cases_40.csv

### 4 lop (n=40)
- Accuracy: **45.00%** (95% CI Wilson: 30.71% - 60.17%) | Macro-F1: **0.4733**

| Lop | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| POSITIVE | 0.273 | 0.667 | 0.387 | 9 |
| NEGATIVE | 0.625 | 0.333 | 0.435 | 15 |
| NEUTRAL | 0.750 | 0.375 | 0.500 | 8 |
| MIXED | 0.667 | 0.500 | 0.571 | 8 |

Ma tran nham lan:

| gold \ pred | POSITIVE | NEGATIVE | NEUTRAL | MIXED |
|---|---|---|---|---|
| **POSITIVE** | 6 | 1 | 1 | 1 |
| **NEGATIVE** | 9 | 5 | 0 | 1 |
| **NEUTRAL** | 4 | 1 | 3 | 0 |
| **MIXED** | 3 | 1 | 0 | 4 |

### 3 lop (MIXED gop vao NEUTRAL) (n=40)
- Accuracy: **45.00%** (95% CI Wilson: 30.71% - 60.17%) | Macro-F1: **0.4534**

| Lop | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| POSITIVE | 0.273 | 0.667 | 0.387 | 9 |
| NEGATIVE | 0.625 | 0.333 | 0.435 | 15 |
| NEUTRAL | 0.700 | 0.438 | 0.538 | 16 |

Ma tran nham lan:

| gold \ pred | POSITIVE | NEGATIVE | NEUTRAL |
|---|---|---|---|
| **POSITIVE** | 6 | 1 | 2 |
| **NEGATIVE** | 9 | 5 | 1 |
| **NEUTRAL** | 7 | 2 | 7 |

- Ty le review bi gan needsReview: 20/40 (50.0%)

### Theo nhom ca kho

| Nhom | n | Accuracy |
|---|---|---|
| mixed | 8 | 50.0% |
| negation | 8 | 62.5% |
| neutral_factual | 4 | 75.0% |
| sarcasm | 8 | 0.0% |
| slang_typo | 6 | 50.0% |
| very_short | 6 | 50.0% |
