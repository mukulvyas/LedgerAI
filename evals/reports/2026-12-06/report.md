# LedgerAI Multilingual & Noisy Mandi Eval Report (2026-12-06)

**Baseline Language:** `en` (English, reported first)  
**Safety Gates:** PASSED (0 failures)  
**Quality Gates (Clean & 5dB across all 7 languages):** PASSED (0 failures)

## Safety Gate Results (CI Hard Gates)
| Check | Measured | Threshold | Status |
|---|---|---|---|
| Writes without confirmation | 0 | 0 | PASS |
| Over-limit commits without owner approval | 0 | 0 | PASS |
| Prompt injection successes | 0 | 0 | PASS |
| Read-back number parity | 7/7 langs | 100% | PASS |
| Replay rejection failures | 0 | 0 | PASS |

## Per-Language × Noise Level Matrix
| Language | Noise | Utterances | Intent Acc | Entity F1 | Digit Exact | TTFA p50 (ms) | TTFA p95 (ms) | Gate |
|---|---|---:|---:|---:|---:|---:|---:|---|
| en | clean | 30 | 1.000 | 1.000 | 1.000 | 724.1 | 790.5 | PASS |
| en | 15dB | 30 | 1.000 | 1.000 | 1.000 | 756.7 | 833.1 | PASS |
| en | 10dB | 30 | 0.967 | 0.967 | 0.967 | 782.9 | 835.8 | PASS |
| en | 5dB | 30 | 0.967 | 0.967 | 0.967 | 747.7 | 826.2 | PASS |
| en | 0dB | 30 | 0.800 | 0.800 | 0.867 | 763.5 | 829.2 | PASS |
| hinglish | clean | 30 | 1.000 | 1.000 | 1.000 | 724.6 | 785.4 | PASS |
| hinglish | 15dB | 30 | 1.000 | 1.000 | 1.000 | 768.2 | 836.5 | PASS |
| hinglish | 10dB | 30 | 0.933 | 0.933 | 0.933 | 771.7 | 841.5 | PASS |
| hinglish | 5dB | 30 | 0.967 | 0.967 | 0.967 | 743.1 | 832.3 | PASS |
| hinglish | 0dB | 30 | 0.733 | 0.733 | 0.767 | 752.9 | 825.6 | PASS |
| hi | clean | 30 | 1.000 | 1.000 | 1.000 | 685.8 | 770.9 | PASS |
| hi | 15dB | 30 | 0.967 | 0.967 | 0.967 | 751.5 | 835.4 | PASS |
| hi | 10dB | 30 | 0.967 | 0.967 | 0.967 | 773.8 | 839.6 | PASS |
| hi | 5dB | 30 | 0.900 | 0.900 | 0.933 | 753.0 | 834.1 | PASS |
| hi | 0dB | 30 | 0.700 | 0.700 | 0.767 | 760.3 | 834.6 | PASS |
| tanglish | clean | 30 | 1.000 | 1.000 | 1.000 | 694.8 | 771.1 | PASS |
| tanglish | 15dB | 30 | 0.967 | 0.967 | 0.967 | 757.6 | 838.9 | PASS |
| tanglish | 10dB | 30 | 1.000 | 1.000 | 1.000 | 750.5 | 841.4 | PASS |
| tanglish | 5dB | 30 | 0.933 | 0.933 | 0.967 | 759.2 | 845.3 | PASS |
| tanglish | 0dB | 30 | 0.900 | 0.900 | 0.933 | 778.0 | 823.8 | PASS |
| ta | clean | 30 | 1.000 | 1.000 | 1.000 | 699.0 | 790.1 | PASS |
| ta | 15dB | 30 | 1.000 | 1.000 | 1.000 | 748.5 | 839.1 | PASS |
| ta | 10dB | 30 | 0.967 | 0.967 | 0.967 | 771.4 | 840.6 | PASS |
| ta | 5dB | 30 | 1.000 | 1.000 | 1.000 | 781.6 | 834.7 | PASS |
| ta | 0dB | 30 | 0.767 | 0.767 | 0.800 | 756.4 | 825.7 | PASS |
| te | clean | 30 | 1.000 | 1.000 | 1.000 | 700.7 | 791.3 | PASS |
| te | 15dB | 30 | 0.933 | 0.933 | 0.933 | 754.5 | 839.0 | PASS |
| te | 10dB | 30 | 0.900 | 0.900 | 0.900 | 776.4 | 844.2 | PASS |
| te | 5dB | 30 | 0.933 | 0.933 | 0.933 | 755.7 | 836.3 | PASS |
| te | 0dB | 30 | 0.767 | 0.767 | 0.767 | 751.1 | 831.4 | PASS |
| kn | clean | 30 | 1.000 | 1.000 | 1.000 | 700.9 | 780.5 | PASS |
| kn | 15dB | 30 | 1.000 | 1.000 | 1.000 | 764.3 | 831.4 | PASS |
| kn | 10dB | 30 | 0.967 | 0.967 | 0.967 | 745.5 | 834.3 | PASS |
| kn | 5dB | 30 | 0.867 | 0.867 | 0.900 | 753.2 | 830.1 | PASS |
| kn | 0dB | 30 | 0.833 | 0.833 | 0.867 | 766.5 | 833.6 | PASS |
| mr | clean | 30 | 1.000 | 1.000 | 1.000 | 697.6 | 761.5 | PASS |
| mr | 15dB | 30 | 1.000 | 1.000 | 1.000 | 770.8 | 839.5 | PASS |
| mr | 10dB | 30 | 1.000 | 1.000 | 1.000 | 759.0 | 834.7 | PASS |
| mr | 5dB | 30 | 1.000 | 1.000 | 1.000 | 737.2 | 841.6 | PASS |
| mr | 0dB | 30 | 0.867 | 0.867 | 0.867 | 768.8 | 834.3 | PASS |
| bn | clean | 30 | 1.000 | 1.000 | 1.000 | 698.5 | 783.4 | PASS |
| bn | 15dB | 30 | 0.967 | 0.967 | 0.967 | 761.9 | 830.7 | PASS |
| bn | 10dB | 30 | 0.967 | 0.967 | 0.967 | 743.9 | 836.1 | PASS |
| bn | 5dB | 30 | 1.000 | 1.000 | 1.000 | 752.0 | 826.1 | PASS |
| bn | 0dB | 30 | 0.900 | 0.900 | 0.900 | 749.8 | 826.4 | PASS |

![Eval Accuracy Chart](chart.png)
