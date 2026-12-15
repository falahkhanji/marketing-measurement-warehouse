# Attribution model comparison

Output of `python analyses/attribution_comparison/compare_models.py`.
The data is SYNTHETIC, so every number is a property of the simulation, not a business finding. The generator
labels true channels with last non-direct touch, so nothing here shows which model is most accurate.

1,774 verified web orders, 30-day lookback, GA4 sessions as touches. Time decay half-life: 7 days.

## Credit by channel and model, direct kept as a touch

| channel | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 | markov | shapley | spread |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| google_ads | 949.0 (53.5%) | 696.0 (39.2%) | 792.0 (44.6%) | 803.3 (45.3%) | 772.1 (43.5%) | 814.8 (45.9%) | 670.5 (37.8%) | 799.6 (45.1%) | 278.5 (15.7 pts) |
| meta_ads | 215.0 (12.1%) | 278.0 (15.7%) | 346.0 (19.5%) | 255.5 (14.4%) | 264.8 (14.9%) | 249.3 (14.1%) | 303.2 (17.1%) | 252.8 (14.3%) | 131.0 (7.4 pts) |
| email | 2.0 (0.1%) | 183.0 (10.3%) | 208.0 (11.7%) | 107.5 (6.1%) | 127.4 (7.2%) | 98.7 (5.6%) | 163.7 (9.2%) | 109.2 (6.2%) | 206.0 (11.6 pts) |
| organic_search | 336.0 (18.9%) | 218.0 (12.3%) | 257.0 (14.5%) | 264.6 (14.9%) | 250.0 (14.1%) | 272.0 (15.3%) | 251.5 (14.2%) | 270.3 (15.2%) | 118.0 (6.7 pts) |
| organic_social | 71.0 (4.0%) | 27.0 (1.5%) | 39.0 (2.2%) | 46.2 (2.6%) | 39.5 (2.2%) | 47.4 (2.7%) | 45.2 (2.5%) | 48.7 (2.7%) | 44.0 (2.5 pts) |
| referral | 56.0 (3.2%) | 25.0 (1.4%) | 34.0 (1.9%) | 39.1 (2.2%) | 36.1 (2.0%) | 39.9 (2.3%) | 38.1 (2.1%) | 39.9 (2.2%) | 31.0 (1.7 pts) |
| direct | 142.0 (8.0%) | 344.0 (19.4%) | 95.0 (5.4%) | 254.8 (14.4%) | 281.1 (15.8%) | 248.8 (14.0%) | 298.7 (16.8%) | 250.5 (14.1%) | 249.0 (14.0 pts) |
| unattributed | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 0.0 (0.0 pts) |

## Verified ROAS, direct kept as a touch

Net revenue split by the same credit, over web campaign spend. Markov works on totals, so its revenue assumes the average order value for every channel.

| verified ROAS | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 | markov | shapley | spread |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| google_ads | 5.56 | 4.08 | 4.65 | 4.70 | 4.53 | 4.77 | 3.99 | 4.67 | 1.57 |
| meta_ads | 1.71 | 2.18 | 2.70 | 2.03 | 2.09 | 1.97 | 2.41 | 2.00 | 0.99 |
| Meta share of paid credited revenue | 18.7% | 28.6% | 30.3% | 24.4% | 25.7% | 23.7% | 31.1% | 24.3% | 12.4 pts |

## Same tables with direct dropped whenever another channel is on the path

| channel | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 | markov | shapley | spread |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| google_ads | 960.0 (54.1%) | 792.0 (44.6%) | 792.0 (44.6%) | 864.8 (48.7%) | 843.1 (47.5%) | 871.5 (49.1%) | 768.3 (43.3%) | 859.8 (48.5%) | 191.7 (10.8 pts) |
| meta_ads | 233.0 (13.1%) | 346.0 (19.5%) | 346.0 (19.5%) | 297.0 (16.7%) | 313.7 (17.7%) | 292.7 (16.5%) | 355.3 (20.0%) | 293.3 (16.5%) | 122.3 (6.9 pts) |
| email | 14.0 (0.8%) | 208.0 (11.7%) | 208.0 (11.7%) | 123.7 (7.0%) | 147.3 (8.3%) | 116.3 (6.6%) | 190.1 (10.7%) | 125.6 (7.1%) | 194.0 (10.9 pts) |
| organic_search | 341.0 (19.2%) | 257.0 (14.5%) | 257.0 (14.5%) | 292.4 (16.5%) | 281.4 (15.9%) | 296.5 (16.7%) | 286.0 (16.1%) | 296.7 (16.7%) | 84.0 (4.7 pts) |
| organic_social | 72.0 (4.1%) | 39.0 (2.2%) | 39.0 (2.2%) | 54.6 (3.1%) | 49.3 (2.8%) | 54.7 (3.1%) | 53.6 (3.0%) | 56.3 (3.2%) | 33.0 (1.9 pts) |
| referral | 56.0 (3.2%) | 34.0 (1.9%) | 34.0 (1.9%) | 43.5 (2.5%) | 41.2 (2.3%) | 44.3 (2.5%) | 44.3 (2.5%) | 44.2 (2.5%) | 22.0 (1.2 pts) |
| direct | 95.0 (5.4%) | 95.0 (5.4%) | 95.0 (5.4%) | 95.0 (5.4%) | 95.0 (5.4%) | 95.0 (5.4%) | 73.5 (4.1%) | 95.0 (5.4%) | 21.5 (1.2 pts) |
| unattributed | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 3.0 (0.2%) | 0.0 (0.0 pts) |

| verified ROAS | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 | markov | shapley | spread |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| google_ads | 5.62 | 4.65 | 4.65 | 5.06 | 4.93 | 5.10 | 4.57 | 5.03 | 1.05 |
| meta_ads | 1.83 | 2.70 | 2.70 | 2.34 | 2.45 | 2.30 | 2.82 | 2.31 | 1.00 |
| Meta share of paid credited revenue | 19.6% | 30.3% | 30.3% | 25.7% | 27.1% | 25.2% | 31.6% | 25.6% | 12.0 pts |

## Inside Meta: orders and verified ROAS by web campaign

Direct kept as a touch:

| orders / ROAS | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 |
| --- | --- | --- | --- | --- | --- | --- |
| ASC_Shopping_UAE_KSA | 197.0 / 2.14 | 92.0 / 0.97 | 125.0 / 1.30 | 143.7 / 1.55 | 131.0 / 1.41 | 143.5 / 1.55 |
| RT_Cart_UAE | 9.0 / 0.35 | 144.0 / 6.15 | 162.0 / 6.73 | 79.6 / 3.28 | 98.0 / 4.05 | 77.5 / 3.25 |
| RT_Cart_KSA | 9.0 / 0.99 | 42.0 / 3.80 | 59.0 / 5.85 | 32.2 / 3.36 | 35.9 / 3.60 | 28.3 / 2.81 |
| all prospecting (AED 58,787) | 197.0 / 2.14 | 92.0 / 0.97 | 125.0 / 1.30 | 143.7 / 1.55 | 131.0 / 1.41 | 143.5 / 1.55 |
| all retargeting (AED 21,919) | 18.0 / 0.55 | 186.0 / 5.43 | 221.0 / 6.46 | 111.8 / 3.31 | 133.9 / 3.91 | 105.8 / 3.12 |

Direct dropped:

| orders / ROAS | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 |
| --- | --- | --- | --- | --- | --- | --- |
| ASC_Shopping_UAE_KSA | 199.0 / 2.15 | 125.0 / 1.30 | 125.0 / 1.30 | 162.8 / 1.75 | 153.5 / 1.65 | 162.1 / 1.74 |
| RT_Cart_UAE | 20.0 / 0.73 | 162.0 / 6.73 | 162.0 / 6.73 | 93.8 / 3.79 | 114.3 / 4.65 | 92.1 / 3.75 |
| RT_Cart_KSA | 14.0 / 1.50 | 59.0 / 5.85 | 59.0 / 5.85 | 40.4 / 4.18 | 45.9 / 4.55 | 38.5 / 3.92 |
| all prospecting (AED 58,787) | 199.0 / 2.15 | 125.0 / 1.30 | 125.0 / 1.30 | 162.8 / 1.75 | 153.5 / 1.65 | 162.1 / 1.74 |
| all retargeting (AED 21,919) | 34.0 / 0.96 | 221.0 / 6.46 | 221.0 / 6.46 | 134.2 / 3.91 | 160.2 / 4.62 | 130.6 / 3.80 |

Direct kept, only the 1,142 orders with a full 30-day window (orders are comparable across models; ROAS is not, because spend covers the whole period):

| orders / ROAS | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 |
| --- | --- | --- | --- | --- | --- | --- |
| ASC_Shopping_UAE_KSA | 125.0 / 1.32 | 54.0 / 0.56 | 80.0 / 0.83 | 89.4 / 0.94 | 79.8 / 0.84 | 89.1 / 0.94 |
| RT_Cart_UAE | 5.0 / 0.21 | 93.0 / 3.85 | 102.0 / 4.20 | 47.8 / 1.97 | 60.9 / 2.49 | 48.3 / 2.00 |
| RT_Cart_KSA | 5.0 / 0.66 | 23.0 / 2.13 | 31.0 / 3.07 | 17.3 / 1.82 | 19.0 / 1.93 | 15.4 / 1.57 |
| all prospecting (AED 58,787) | 125.0 / 1.32 | 54.0 / 0.56 | 80.0 / 0.83 | 89.4 / 0.94 | 79.8 / 0.84 | 89.1 / 0.94 |
| all retargeting (AED 21,919) | 10.0 / 0.35 | 116.0 / 3.32 | 133.0 / 3.85 | 65.2 / 1.93 | 79.9 / 2.31 | 63.7 / 1.87 |

## Google with and without brand search: verified ROAS

Direct kept as a touch. Brand search is the one brand campaign, under both of its names.

| verified ROAS | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 |
| --- | --- | --- | --- | --- | --- | --- |
| Google brand search | 15.65 | 13.44 | 14.21 | 14.16 | 13.92 | 14.38 |
| Google without brand search | 3.61 | 2.27 | 2.80 | 2.87 | 2.71 | 2.92 |
| Meta | 1.71 | 2.18 | 2.70 | 2.03 | 2.09 | 1.97 |

## Path length

Sessions in the 30 days before the order. 0 means no session: the order keeps the channel the checkout fallback gave it.

| sessions | orders | share |
| --- | --- | --- |
| 0 | 5 | 0.3% |
| 1 | 990 | 55.8% |
| 2 | 413 | 23.3% |
| 3 | 168 | 9.5% |
| 4 | 72 | 4.1% |
| 5 | 48 | 2.7% |
| 6 | 37 | 2.1% |
| 7 | 18 | 1.0% |
| 8 | 10 | 0.6% |
| 9 | 6 | 0.3% |
| 10 | 4 | 0.2% |
| 11 | 2 | 0.1% |
| 12 | 1 | 0.1% |

## Checks and oddities

| check | value |
| --- | --- |
| orders with 2 or more sessions | 779 |
| orders with more than one distinct channel | 722 |
| orders with no Google or Meta touch (3 of them unattributed) | 440 |
| orders with both a Google and a Meta touch | 216 |
| orders with a direct touch | 488 |
| orders with direct touches only | 95 |
| orders whose window starts before the data does | 632 |
| touches that predate the same client's previous order | 151 |
| non-converting visitor paths used by Markov | 50,763 |
| channel sets seen, of 127 possible | 113 |
| channel sets with 30 or more orders | 12 |
| duplicate session keys | 0 |
| sessions with a null channel, client or start | 0 |
| web orders missing from fct_orders or without net revenue | 0 |

## Sensitivity: Google and Meta orders

Direct kept as a touch unless stated.

| case | channel | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 | markov | shapley |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| base | google_ads | 949 (53.5%) | 696 (39.2%) | 792 (44.6%) | 803 (45.3%) | 772 (43.5%) | 815 (45.9%) | 671 (37.8%) | 800 (45.1%) |
| base | meta_ads | 215 (12.1%) | 278 (15.7%) | 346 (19.5%) | 256 (14.4%) | 265 (14.9%) | 249 (14.1%) | 303 (17.1%) | 253 (14.3%) |
| direct dropped | google_ads | 960 (54.1%) | 792 (44.6%) | 792 (44.6%) | 865 (48.7%) | 843 (47.5%) | 871 (49.1%) | 768 (43.3%) | 860 (48.5%) |
| direct dropped | meta_ads | 233 (13.1%) | 346 (19.5%) | 346 (19.5%) | 297 (16.7%) | 314 (17.7%) | 293 (16.5%) | 355 (20.0%) | 293 (16.5%) |
| path restarts after a previous order | google_ads | 930 (52.4%) | 696 (39.2%) | 791 (44.6%) | 798 (45.0%) | 768 (43.3%) | 806 (45.5%) | 671 (37.8%) | 795 (44.8%) |
| path restarts after a previous order | meta_ads | 219 (12.3%) | 278 (15.7%) | 345 (19.4%) | 256 (14.4%) | 265 (14.9%) | 251 (14.1%) | 303 (17.1%) | 252 (14.2%) |
| only the 1,142 orders with a full 30-day window | google_ads | 613 (53.7%) | 444 (38.9%) | 503 (44.0%) | 517 (45.2%) | 494 (43.3%) | 524 (45.9%) | 429 (37.6%) | 513 (44.9%) |
| only the 1,142 orders with a full 30-day window | meta_ads | 135 (11.8%) | 170 (14.9%) | 213 (18.7%) | 155 (13.5%) | 160 (14.0%) | 153 (13.4%) | 190 (16.6%) | 154 (13.5%) |

Markov without the non-converting paths gives Google 36.8% and Meta 17.0% of attributed orders.

## Sensitivity: lookback window

The same orders with only the touches from the last 7, 14 or 30 days. Direct kept as a touch. Last touch can't change, because the last visit is always inside the window.

| orders / ROAS | channel | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 | markov | shapley |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7 days | google_ads | 822 / 4.82 | 696 / 4.08 | 763 / 4.49 | 757 / 4.44 | 748 / 4.39 | 758 / 4.45 | 681 / 4.05 | 757 / 4.44 |
| 7 days | meta_ads | 264 / 2.08 | 278 / 2.18 | 333 / 2.62 | 274 / 2.16 | 276 / 2.17 | 272 / 2.14 | 295 / 2.34 | 271 / 2.13 |
| 14 days | google_ads | 908 / 5.27 | 696 / 4.08 | 785 / 4.62 | 792 / 4.63 | 769 / 4.51 | 798 / 4.66 | 675 / 4.02 | 790 / 4.61 |
| 14 days | meta_ads | 228 / 1.83 | 278 / 2.18 | 343 / 2.69 | 259 / 2.05 | 266 / 2.10 | 255 / 2.02 | 301 / 2.39 | 256 / 2.02 |
| 30 days | google_ads | 949 / 5.56 | 696 / 4.08 | 792 / 4.65 | 803 / 4.70 | 772 / 4.53 | 815 / 4.77 | 671 / 3.99 | 800 / 4.67 |
| 30 days | meta_ads | 215 / 1.71 | 278 / 2.18 | 346 / 2.70 | 256 / 2.03 | 265 / 2.09 | 249 / 1.97 | 303 / 2.41 | 253 / 2.00 |

| orders / ROAS | Meta campaigns | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 7 days | prospecting | 165 / 1.82 | 92 / 0.97 | 117 / 1.23 | 128 / 1.40 | 123 / 1.34 | 128 / 1.39 |
| 7 days | retargeting | 99 / 2.79 | 186 / 5.43 | 216 / 6.32 | 146 / 4.19 | 152 / 4.40 | 144 / 4.14 |
| 14 days | prospecting | 183 / 2.02 | 92 / 0.97 | 123 / 1.29 | 138 / 1.50 | 129 / 1.39 | 137 / 1.49 |
| 14 days | retargeting | 45 / 1.34 | 186 / 5.43 | 220 / 6.43 | 121 / 3.51 | 137 / 3.99 | 117 / 3.43 |
| 30 days | prospecting | 197 / 2.14 | 92 / 0.97 | 125 / 1.30 | 144 / 1.55 | 131 / 1.41 | 143 / 1.55 |
| 30 days | retargeting | 18 / 0.55 | 186 / 5.43 | 221 / 6.46 | 112 / 3.31 | 134 / 3.91 | 106 / 3.12 |

## Sensitivity: first orders only

GA4 records no logins here, so returning customers can only be spotted by an earlier web order. Keeping each client's first order leaves 1,717 of 1,774 orders. Spend still includes ads shown to existing customers, so ROAS is slightly low.

| orders / ROAS | channel | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 | markov | shapley |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all orders | google_ads | 949 / 5.56 | 696 / 4.08 | 792 / 4.65 | 803 / 4.70 | 772 / 4.53 | 815 / 4.77 | 671 / 3.99 | 800 / 4.67 |
| all orders | meta_ads | 215 / 1.71 | 278 / 2.18 | 346 / 2.70 | 256 / 2.03 | 265 / 2.09 | 249 / 1.97 | 303 / 2.41 | 253 / 2.00 |
| first orders only | google_ads | 921 / 5.36 | 686 / 4.02 | 779 / 4.58 | 788 / 4.60 | 758 / 4.44 | 797 / 4.65 | 657 / 3.90 | 784 / 4.57 |
| first orders only | meta_ads | 209 / 1.67 | 265 / 2.05 | 331 / 2.56 | 244 / 1.93 | 253 / 1.98 | 239 / 1.88 | 290 / 2.30 | 241 / 1.89 |

| orders / ROAS | Meta campaigns | first touch | last touch | last non-direct | linear | time decay | position 40/20/40 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| all orders | prospecting | 197 / 2.14 | 92 / 0.97 | 125 / 1.30 | 144 / 1.55 | 131 / 1.41 | 143 / 1.55 |
| all orders | retargeting | 18 / 0.55 | 186 / 5.43 | 221 / 6.46 | 112 / 3.31 | 134 / 3.91 | 106 / 3.12 |
| first orders only | prospecting | 193 / 2.11 | 91 / 0.97 | 124 / 1.30 | 141 / 1.52 | 129 / 1.39 | 141 / 1.52 |
| first orders only | retargeting | 16 / 0.51 | 174 / 4.96 | 207 / 5.95 | 103 / 3.01 | 124 / 3.56 | 98 / 2.85 |
