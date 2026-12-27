# Prompt: finish the calibrated MMM page

You are finishing portfolio project 3 for Falah Khanji, an analytics lead in marketing measurement. The page is `src/content/projects/calibrated-mmm.md` in `falahkhanji/falahkhanji.github.io`. Every result on it is still a yellow placeholder. Replace all of them with output from models you actually ran, or say plainly on the page what could not be run.

The reader is a hiring manager or head of growth at a fintech, ecommerce or delivery company. They want to see that Falah knows what to do when an attribution report, a marketing mix model and an experiment give different answers.

## Question the page answers

If next quarter's budget stays the same, how should it be split across channels, and how sure can we be? The page also has to show what one geo experiment changes in that answer.

## Data

1. Check first whether the measurement warehouse can feed the model. It holds 13 weeks. If that is too short, say so on the page and don't stretch it.
2. The draft page names the sample datasets shipped with Robyn and Meridian. Neither comes with a documented answer key, so a calibrated model can't be graded on them. Use a seeded simulation instead: the same fictional retailer as the warehouse (Wadi & Weft), with a longer history and a known true return for every channel.
3. Simulation design. Write it to a config file and commit to it before fitting any model:
   - 156 weeks, 20 delivery zones, five web channels at the warehouse's spend mix: Google brand search, Google generic search, Performance Max, Meta prospecting, Meta retargeting.
   - Geometric carryover and Hill saturation per channel. True returns set by hand.
   - Demand moves with season and a slow random drift. Brand search, Performance Max and retargeting spend follow demand, because that is what they do in real accounts. The analyst sees only a noisy demand index, never the true demand.
   - Order counts carry Poisson noise.
4. The truth goes to a separate file. No model may read it. Only the scoring step does.

## Analysis, in this order

1. Fit Meridian without any experiment, on default priors. Check convergence (R-hat) and fit.
2. Choose the channel to test with a rule fixed now: the widest 90% ROI interval multiplied by its spend. Don't look at the truth to choose.
3. Run a geo holdout on that channel in the simulation, straight after the modelling window: 10 zones off and 10 on, matched pairs, 8 weeks plus 4 weeks to let carryover finish. Estimate ROI and its standard error from the zone data only. Repeat the calculation at the warehouse's real order volume to show whether the test would have worked there.
4. Refit Meridian with that result as the channel's ROI prior, using Meridian's own `CalibrationBuilder`.
5. Fit Robyn on the national totals, without and with the same experiment. Pick its model by a stated rule, not by eye.
6. Move the budget with Meridian's optimiser. Total fixed, each channel limited to 30% either way. Report the expected change with a 90% credible interval.
7. Score everything against the truth, including what the recommended budget would really have earned.
8. One simulated history can be luck. Repeat steps 1 to 4 on several fresh seeds and report how often calibration helped and how often it hurt.

## Rules

- Don't change the simulation after seeing results to get a better story. If a bug forces a change, say so in the repo.
- If calibration doesn't help, or Robyn and Meridian disagree, that is the finding. Publish it.
- Label all data synthetic on the page, in the README and in figure captions. Results are properties of the simulation. No employer data.
- Separate what the simulation shows from judgement.
- Don't claim anything that wasn't done. The draft says results are written back to Snowflake; remove that unless you do it.

## Page

Follow the structure of the two finished project pages: Summary, Problem, Method, Validation, Results, Recommendation, Limitations. Numbered figures, short copy, large simple diagrams that work in light and dark mode and on a phone. Include the current against recommended spend table with intervals, response curves per channel, the chart of ROI before and after calibration against the truth, where Robyn and Meridian disagree and why, and one paragraph for a CMO.

Writing: plain direct English, contractions, at most one em dash on the page, no buzzwords, no "it's not X, it's Y", no bold-label bullet lists.

## Deliver

- Code, config, README and result files in `marketing-measurement-warehouse/analyses/calibrated_mmm/`, on a branch.
- The finished page on a branch of the site repo, built locally and checked on desktop and phone widths, in both themes.
- Every number on the page traced to a result file.
- Stop before publishing and show Falah the page.
