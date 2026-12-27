# Fit Robyn on the national weekly totals, without and with the geo test.
#
#   Rscript robyn_fit.R results/national_weekly.csv results/geo_test.json results/robyn.json
#
# Model choice, fixed before running: of the Pareto-optimal candidates, take the one closest to the
# origin on Robyn's own error scores (each scaled 0-1). The spread of ROI over all the candidates is
# reported beside it, because Robyn gives point estimates and no posterior.
suppressPackageStartupMessages({library(Robyn); library(dplyr); library(jsonlite)})
Sys.setenv(R_FUTURE_FORK_ENABLE = "true"); options(future.fork.enable = TRUE)

args <- commandArgs(trailingOnly = TRUE)
iterations <- if (length(args) > 3) as.integer(args[4]) else 2000
trials <- if (length(args) > 4) as.integer(args[5]) else 5
dt <- read.csv(args[1]); dt$time <- as.Date(dt$time)
run <- fromJSON(args[2]); channels <- run$channels; test <- run$geo_test

ranges <- unlist(lapply(c(channels), function(c) setNames(
  list(c(0.5, 3), c(0.3, 1), c(0, 0.8)), paste0(c, c("_alphas", "_gammas", "_thetas")))), recursive = FALSE)
ranges$train_size <- c(0.5, 0.8)

inputs <- function(calibration = NULL) {
  i <- robyn_inputs(
    dt_input = dt, dt_holidays = dt_prophet_holidays, date_var = "time", dep_var = "revenue", dep_var_type = "revenue",
    prophet_vars = c("trend", "season"), prophet_country = "AE", context_vars = "demand_index",
    paid_media_spends = channels, paid_media_vars = channels,
    window_start = min(dt$time), window_end = max(dt$time), adstock = "geometric")
  robyn_inputs(InputCollect = i, hyperparameters = ranges, calibration_input = calibration)
}

fit <- function(i, seed = 20261227) {
  o <- robyn_run(InputCollect = i, iterations = iterations, trials = trials, ts_validation = TRUE,
                 add_penalty_factor = FALSE, cores = as.integer(Sys.getenv("ROBYN_CORES", "3")), seed = seed, quiet = FALSE)
  c <- robyn_outputs(i, o, pareto_fronts = "auto", csv_out = NULL, clusters = FALSE, export = FALSE,
                     plot_pareto = FALSE, quiet = TRUE)
  h <- c$resultHypParam
  errors <- c("nrmse", "decomp.rssd", if (any(h$mape > 0)) "mape")
  z <- sapply(errors, function(e) (h[[e]] - min(h[[e]])) / max(1e-12, diff(range(h[[e]]))))
  best <- h$solID[which.min(sqrt(rowSums(as.matrix(z)^2)))]
  x <- c$xDecompAgg %>% filter(rn %in% channels, solID %in% h$solID) %>% select(solID, rn, roi_total)
  picked <- x %>% filter(solID == best); picked <- picked[match(channels, picked$rn), ]
  b <- h[h$solID == best, ]
  spread <- function(p) sapply(channels, function(ch) unname(quantile(x$roi_total[x$rn == ch], p)))
  list(solution = best, candidates = nrow(h), roi = picked$roi_total,
       candidates_p05 = unname(spread(.05)), candidates_p95 = unname(spread(.95)),
       nrmse_train = b$nrmse_train, nrmse_val = b$nrmse_val, nrmse_test = b$nrmse_test, rsq_train = b$rsq_train,
       rsq_val = b$rsq_val, rsq_test = b$rsq_test, decomp_rssd = b$decomp.rssd, mape_lift = b$mape)
}

# Robyn only accepts a test inside the modelling window. The test ran straight after it, so the
# measured ROI, carryover included, is applied to the last eight weeks of spend in the window.
last <- tail(dt, 8)
calibration <- data.frame(
  channel = test$channel, liftStartDate = min(last$time), liftEndDate = max(last$time),
  liftAbs = test$roi * sum(last[[test$channel]]), spend = sum(last[[test$channel]]),
  confidence = 0.9, metric = "revenue", calibration_scope = "total")

out <- list(robyn_version = as.character(packageVersion("Robyn")), iterations = iterations, trials = trials,
            channels = channels, calibration = calibration, uncalibrated = fit(inputs()), calibrated = fit(inputs(calibration)))
write_json(out, args[3], auto_unbox = TRUE, pretty = TRUE, digits = 6)
