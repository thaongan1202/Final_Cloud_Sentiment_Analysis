# Ket qua danh gia: hard_cases_40.csv

### 4 lop (n=40)
- Accuracy: **55.00%** (95% CI Wilson: 39.83% - 69.29%) | Macro-F1: **0.5524**

| Lop | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| POSITIVE | 0.333 | 0.667 | 0.444 | 9 |
| NEGATIVE | 0.800 | 0.533 | 0.640 | 15 |
| NEUTRAL | 0.750 | 0.375 | 0.500 | 8 |
| MIXED | 0.625 | 0.625 | 0.625 | 8 |

Ma tran nham lan:

| gold \ pred | POSITIVE | NEGATIVE | NEUTRAL | MIXED |
|---|---|---|---|---|
| **POSITIVE** | 6 | 1 | 1 | 1 |
| **NEGATIVE** | 6 | 8 | 0 | 1 |
| **NEUTRAL** | 3 | 1 | 3 | 1 |
| **MIXED** | 3 | 0 | 0 | 5 |

### 3 lop (MIXED gop vao NEUTRAL) (n=40)
- Accuracy: **57.50%** (95% CI Wilson: 42.19% - 71.49%) | Macro-F1: **0.5758**

| Lop | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| POSITIVE | 0.333 | 0.667 | 0.444 | 9 |
| NEGATIVE | 0.800 | 0.533 | 0.640 | 15 |
| NEUTRAL | 0.750 | 0.562 | 0.643 | 16 |

Ma tran nham lan:

| gold \ pred | POSITIVE | NEGATIVE | NEUTRAL |
|---|---|---|---|
| **POSITIVE** | 6 | 1 | 2 |
| **NEGATIVE** | 6 | 8 | 1 |
| **NEUTRAL** | 6 | 1 | 9 |

- Ty le review bi gan needsReview: 21/40 (52.5%)

### Theo nhom ca kho

| Nhom | n | Accuracy |
|---|---|---|
| mixed | 8 | 62.5% |
| negation | 8 | 75.0% |
| neutral_factual | 4 | 75.0% |
| sarcasm | 8 | 25.0% |
| slang_typo | 6 | 50.0% |
| very_short | 6 | 50.0% |
