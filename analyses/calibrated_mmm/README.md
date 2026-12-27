# Calibrated marketing mix model

Does one geo experiment fix a marketing mix model, and does the budget it recommends make more money? This folder answers that on a simulated retailer where the true return of every channel is known.

Everything here is SYNTHETIC. Wadi & Weft is fictional, the returns were set by hand in `config.yaml`, and the results describe the simulation only.

`prompt.md` is the brief this was built from. `results.md` has every number.

## Why not the warehouse data

The warehouse in this repo holds 13 weeks. That is too short to separate season, carryover and saturation. This simulation keeps the warehouse's channel mix and order value, and makes the business longer (156 weeks) and 12 times larger. `test_power.py` shows why size matters: at the warehouse's own volume the geo test almost never detects a real effect.

## What runs

| File | What it does |
| --- | --- |
| `config.yaml` | Every simulation input, including the true returns |
| `simulate.py` | Zone-by-week spend and revenue. Brand search, Performance Max and retargeting spend follow demand |
| `meridian_fit.py` | Google Meridian, with a test turned into an ROI prior by Meridian's `CalibrationBuilder` |
| `geo_test.py` | The geo holdout: paired zones, one dark in each pair, eight weeks off and four more measured |
| `run.py` | One history end to end: fit, pick the channel, test, refit, move the budget, score |
| `robyn_fit.R` | Meta's Robyn on the national totals, without and with the test |
| `test_power.py` | Precision of the geo test over 400 fresh histories per row |
| `report.py` | `results.md` and the figures on the portfolio page |

## Run it

Python 3.12 and, for Robyn, R 4 with Robyn installed from GitHub. Each Meridian fit takes about 10 minutes on one CPU core and up to 5 GB of memory.

```bash
pip install -r analyses/calibrated_mmm/requirements.txt
cd analyses/calibrated_mmm
for s in 20261227 101 102 103 104 105; do python run.py --seed $s; done
python run.py --seed 20261227 --refit precise_all
python run.py --seed 20261227 --refit true_demand
Rscript robyn_fit.R results/national_weekly.csv results/geo_test.json results/robyn.json
python test_power.py
python report.py
```

A fit that misses the R-hat limit of 1.2 is run once more with double the warm-up: `python run.py --seed 103 --refit precise`. That happened for five fits: calibrated on seeds 101 and 102, precise on 20261227, 102 and 103. Four then passed. The hypothetical precise fit on seed 103 still sits at 1.29, so treat that one row as unconverged; the page doesn't use it.

This is not part of CI, because the fits are too slow for it.

## Changes made along the way

The simulation's returns, noise and spend were fixed before any model was fitted and have not moved. These did change, in this order:

1. The geo test first used geo-based regression. On 400 fresh histories it read low, so it was replaced by a paired growth comparison before any model result existed.
2. Meridian's default of one knot per week did not converge on the first full run (R-hat 1.48). One knot per two weeks did, and is the closest to the default of the three settings tried. The choice looked at R-hat only. `results/default_knots_seed_101.json` keeps the run that failed; it comes from an earlier draw of the simulation, so don't compare its numbers with the others.
3. Start dates moved back a year and every history now runs 60 weeks past the modelling window, so tests of different lengths share one history.
4. Repeats were cut from eight to five for run time. The only one scored by then was seed 101, on the run that failed to converge.
5. The hypothetical precise test was added after seeing how weak a 20-zone test is. The `precise_all` and `true_demand` fits were added after the main results, to find out why the budget came out wrong.
