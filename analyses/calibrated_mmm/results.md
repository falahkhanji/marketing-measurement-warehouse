# Calibrated MMM: results

Output of `run.py`, `robyn_fit.R`, `test_power.py` and `report.py`. The data is SYNTHETIC: every number is a
property of the simulation, not a business finding. ROI is revenue per AED of spend.

## Geo test

Channel picked by the fixed rule: **Google brand search**. Selection score (90% ROI interval x spend, AED million): Google brand search 23.3, Google generic search 15.1, Performance Max 13.4, Meta prospecting 15.8, Meta retargeting 14.7.

Measured ROI 5.45, standard error 2.71, 10 zones dark, 10 live, off 2025-09-01 to 2025-10-26, measured to 2025-11-23. Revenue in dark zones moved -8.4%. Spend withheld AED 102,229. True ROI 0.80.

Prior that Meridian's CalibrationBuilder made from it: 4.94 (1.34 to 12.74).

## ROI, median and 90% interval

| Channel | Spend, AED | Meridian, no test | Meridian, calibrated | Meridian, hypothetical precise test | Robyn, no test | Robyn, calibrated | Truth |
|---|---|---|---|---|---|---|---|
| Google brand search | 2,358,720 | 9.55 (4.80 to 14.66) | 10.66 (6.65 to 14.74) | 2.98 (0.75 to 6.27) | 0.56 [0.46 to 0.70] | 5.92 [4.76 to 6.63] | 0.80 |
| Google generic search | 5,503,680 | 1.37 (0.36 to 3.11) | 1.39 (0.38 to 3.00) | 1.41 (0.43 to 3.17) | 0.58 [0.56 to 0.70] | 1.62 [0.49 to 2.29] | 2.20 |
| Performance Max | 6,814,080 | 1.07 (0.36 to 2.33) | 1.08 (0.33 to 2.31) | 1.30 (0.45 to 2.68) | 0.59 [0.46 to 0.69] | 1.50 [0.62 to 2.10] | 1.60 |
| Meta prospecting | 8,180,640 | 0.97 (0.31 to 2.24) | 1.01 (0.34 to 2.32) | 1.05 (0.33 to 2.41) | 0.55 [0.47 to 0.66] | 1.38 [0.39 to 1.66] | 2.60 |
| Meta retargeting | 3,609,216 | 1.37 (0.30 to 4.36) | 1.33 (0.33 to 4.61) | 2.76 (0.51 to 7.24) | 0.56 [0.39 to 0.70] | 1.85 [0.75 to 3.03] | 0.90 |

Robyn: the chosen model, then in square brackets the 5th to 95th percentile over its Pareto candidates. That range is not a credible interval.

| Robyn | Model | Candidates | R² train | R² validation | R² test | Lift MAPE |
|---|---|---|---|---|---|---|
| uncalibrated | 5_1913_1 | 113 | 0.94 | 0.90 | 0.70 | 0.00 |
| calibrated | 4_1428_1 | 112 | 0.89 | 0.76 | 0.54 | 0.00 |

Two more fits, added after the main results to find out what went wrong. Both use the answer key, so neither is available in practice.

| Channel | hypothetical precise test on every channel | no test, true demand instead of the noisy index | Truth |
|---|---|---|---|
| Google brand search | 3.42 (1.12 to 6.42) | 1.39 (0.31 to 4.33) | 0.80 |
| Google generic search | 2.56 (2.02 to 3.25) | 1.02 (0.30 to 2.62) | 2.20 |
| Performance Max | 2.05 (1.62 to 2.56) | 0.75 (0.23 to 1.92) | 1.60 |
| Meta prospecting | 2.57 (1.89 to 3.36) | 1.02 (0.33 to 2.41) | 2.60 |
| Meta retargeting | 0.74 (0.14 to 2.04) | 0.77 (0.22 to 2.22) | 0.90 |

## Diagnostics

| Meridian | Worst R-hat | Worst R-hat, ROI | R² national | wMAPE national |
|---|---|---|---|---|
| uncalibrated | 1.026 | 1.003 | 0.972 | 0.017 |
| calibrated | 1.161 | 1.010 | 0.972 | 0.017 |
| precise | 1.080 | 1.015 | 0.972 | 0.017 |
| precise_all | 1.068 | 1.008 | 0.973 | 0.017 |
| true_demand | 1.090 | 1.030 | 0.975 | 0.016 |

## Budget for a 13-week quarter, total fixed, each channel within ±30%

### Meridian, no test

| Channel | Current, AED | Recommended, AED | Change | Expected revenue change, AED |
|---|---|---|---|---|
| Google brand search | 218,222 | 284,289 | +30% | +307,377 (+147,003 to +473,953) |
| Google generic search | 552,211 | 524,201 | -5% | -17,125 (-39,802 to -3,479) |
| Performance Max | 523,714 | 490,732 | -6% | -20,240 (-45,130 to -5,551) |
| Meta prospecting | 607,215 | 525,186 | -14% | -47,823 (-115,124 to -12,401) |
| Meta retargeting | 255,097 | 332,126 | +30% | +53,508 (+9,535 to +193,543) |

Total expected change AED +284,930 (+110,885 to +464,725); probability it is positive 100%. What the simulation would really have paid: AED -186,579 on AED 4,138,002 of true paid-media revenue.

### Meridian, calibrated

| Channel | Current, AED | Recommended, AED | Change | Expected revenue change, AED |
|---|---|---|---|---|
| Google brand search | 218,222 | 284,289 | +30% | +342,752 (+205,381 to +480,669) |
| Google generic search | 552,211 | 514,197 | -7% | -23,379 (-54,446 to -4,787) |
| Performance Max | 523,714 | 481,737 | -8% | -26,432 (-58,667 to -6,283) |
| Meta prospecting | 607,215 | 544,193 | -10% | -37,893 (-89,786 to -10,977) |
| Meta retargeting | 255,097 | 332,126 | +30% | +51,405 (+10,181 to +198,068) |

Total expected change AED +313,195 (+150,621 to +486,128); probability it is positive 100%. What the simulation would really have paid: AED -168,602 on AED 4,138,002 of true paid-media revenue.

### Meridian, hypothetical precise test on one channel

| Channel | Current, AED | Recommended, AED | Change | Expected revenue change, AED |
|---|---|---|---|---|
| Google brand search | 218,222 | 284,289 | +30% | +93,107 (+18,947 to +218,502) |
| Google generic search | 552,211 | 490,188 | -11% | -40,306 (-95,440 to -9,648) |
| Performance Max | 523,714 | 539,705 | +3% | +11,690 (+3,736 to +24,458) |
| Meta prospecting | 607,215 | 510,181 | -16% | -61,578 (-146,161 to -16,876) |
| Meta retargeting | 255,097 | 332,126 | +30% | +116,489 (+16,877 to +333,089) |

Total expected change AED +129,386 (-49,523 to +354,032); probability it is positive 88%. What the simulation would really have paid: AED -211,246 on AED 4,138,002 of true paid-media revenue.

### Meridian, hypothetical precise test on every channel

| Channel | Current, AED | Recommended, AED | Change | Expected revenue change, AED |
|---|---|---|---|---|
| Google brand search | 218,222 | 284,289 | +30% | +107,739 (+27,733 to +222,453) |
| Google generic search | 552,211 | 510,195 | -8% | -49,923 (-73,323 to -26,436) |
| Performance Max | 523,714 | 491,731 | -6% | -38,969 (-53,874 to -20,725) |
| Meta prospecting | 607,215 | 691,245 | +14% | +110,093 (+48,745 to +167,574) |
| Meta retargeting | 255,097 | 179,068 | -30% | -37,492 (-109,616 to -6,246) |

Total expected change AED +90,361 (-36,943 to +230,260); probability it is positive 87%. What the simulation would really have paid: AED +52,402 on AED 4,138,002 of true paid-media revenue.

### Meridian, no test, true demand instead of the noisy index

| Channel | Current, AED | Recommended, AED | Change | Expected revenue change, AED |
|---|---|---|---|---|
| Google brand search | 218,222 | 284,289 | +30% | +32,868 (+5,351 to +112,941) |
| Google generic search | 552,211 | 498,191 | -10% | -23,023 (-63,931 to -4,660) |
| Performance Max | 523,714 | 421,769 | -19% | -41,641 (-110,847 to -10,669) |
| Meta prospecting | 607,215 | 723,257 | +19% | +59,198 (+14,337 to +142,768) |
| Meta retargeting | 255,097 | 229,087 | -10% | -10,252 (-32,218 to -2,584) |

Total expected change AED +16,878 (-79,691 to +135,294); probability it is positive 61%. What the simulation would really have paid: AED +42,473 on AED 4,138,002 of true paid-media revenue.

## The same steps on 6 simulated histories

| Seed | Channel tested | True ROI | Test ROI ± SE | Precise test ± SE | No test | Calibrated | Precise | True gain, no test | True gain, calibrated | True gain, precise | Worst R-hat |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261227 | Google brand search | 0.80 | 5.45 ± 2.71 | 0.38 ± 0.68 | 9.55 (4.80 to 14.66) | 10.66 (6.65 to 14.74) | 2.98 (0.75 to 6.27) | -186,579 | -168,602 | -211,246 | 1.16 |
| 101 | Google brand search | 0.80 | -2.90 ± 2.89 | 0.11 ± 0.72 | 11.95 (7.79 to 16.76) | 9.23 (5.56 to 13.21) | 2.91 (0.51 to 5.82) | -62,671 | -69,561 | -110,620 | 1.06 |
| 102 | Meta retargeting | 0.90 | -1.91 ± 4.59 | 0.35 ± 1.15 | 4.01 (1.37 to 7.18) | 4.99 (2.36 to 7.99) | 3.07 (1.02 to 5.57) | -120,435 | -115,536 | -127,410 | 1.17 |
| 103 | Google brand search | 0.80 | -5.47 ± 5.11 | 1.99 ± 1.28 | 4.70 (0.82 to 10.11) | 6.17 (1.91 to 11.03) | 3.96 (1.21 to 7.40) | -262,050 | -262,050 | -262,050 | 1.29 |
| 104 | Performance Max | 1.60 | 1.12 ± 1.17 | 1.62 ± 0.29 | 3.02 (1.29 to 4.90) | 2.83 (1.50 to 4.36) | 1.82 (1.31 to 2.41) | -158,514 | -160,088 | -167,031 | 1.13 |
| 105 | Performance Max | 1.60 | 1.37 ± 1.07 | 1.37 ± 0.27 | 1.81 (0.68 to 3.51) | 1.84 (0.78 to 3.39) | 1.44 (1.01 to 1.98) | -249,764 | -253,877 | -233,702 | 1.15 |

The tested channel's median moved closer to the truth in 2 of 6 histories with the real test and 6 with the precise one. Gains are what each recommended budget would really have earned over the quarter, in AED.

## Would the test have worked? 400 fresh histories per row

| Volume | Weeks off | Channel | True ROI | Mean estimate | Spread of estimates (SD) | 95% interval covers truth | Test finds a positive effect |
|---|---|---|---|---|---|---|---|
| 1x | 8 | Google brand search | 0.8 | 1.03 | 10.07 | 96% | 2% |
| 1x | 8 | Google generic search | 2.2 | 2.24 | 4.34 | 96% | 4% |
| 1x | 8 | Performance Max | 1.6 | 1.71 | 3.41 | 96% | 5% |
| 1x | 8 | Meta prospecting | 2.6 | 2.60 | 2.84 | 96% | 7% |
| 1x | 8 | Meta retargeting | 0.9 | 1.30 | 6.02 | 96% | 2% |
| 12x | 8 | Google brand search | 0.8 | 0.54 | 4.70 | 95% | 3% |
| 12x | 8 | Google generic search | 2.2 | 2.13 | 2.06 | 95% | 18% |
| 12x | 8 | Performance Max | 1.6 | 1.51 | 1.58 | 95% | 15% |
| 12x | 8 | Meta prospecting | 2.6 | 2.34 | 1.40 | 94% | 40% |
| 12x | 8 | Meta retargeting | 0.9 | 0.71 | 3.08 | 96% | 4% |
| 12x | 16 | Google brand search | 0.8 | 0.55 | 3.49 | 96% | 3% |
| 12x | 16 | Google generic search | 2.2 | 2.15 | 1.61 | 96% | 22% |
| 12x | 16 | Performance Max | 1.6 | 1.49 | 1.24 | 96% | 20% |
| 12x | 16 | Meta prospecting | 2.6 | 2.46 | 1.11 | 94% | 56% |
| 12x | 16 | Meta retargeting | 0.9 | 0.72 | 2.29 | 95% | 4% |
| 12x | 26 | Google brand search | 0.8 | 0.61 | 3.05 | 96% | 2% |
| 12x | 26 | Google generic search | 2.2 | 2.16 | 1.43 | 95% | 30% |
| 12x | 26 | Performance Max | 1.6 | 1.51 | 1.10 | 96% | 25% |
| 12x | 26 | Meta prospecting | 2.6 | 2.54 | 1.00 | 96% | 68% |
| 12x | 26 | Meta retargeting | 0.9 | 0.75 | 1.99 | 96% | 5% |
| 12x | 52 | Google brand search | 0.8 | 0.62 | 3.01 | 96% | 2% |
| 12x | 52 | Google generic search | 2.2 | 2.15 | 1.21 | 96% | 38% |
| 12x | 52 | Performance Max | 1.6 | 1.57 | 0.96 | 97% | 32% |
| 12x | 52 | Meta prospecting | 2.6 | 2.57 | 0.85 | 95% | 82% |
| 12x | 52 | Meta retargeting | 0.9 | 0.80 | 1.88 | 97% | 6% |
