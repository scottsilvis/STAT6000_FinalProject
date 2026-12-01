# Reconstruct splits A and B from preprocessing_experiments.R using labeled
# rows in their original MAT-file order. Input and output are temporary CSVs.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 2)
y <- read.csv(args[1])$diagnosis
stopifnot(length(y) == 269L, all(y %in% 0:1))

# The repository's original team split.
source("R/03_validation.R")
team_df <- data.frame(diagnosis = factor(ifelse(y == 1, "asd", "control")))
folds <- make_validation_folds(team_df, seed = 6000, number_of_folds = 5)
split_a <- integer(length(y))
for (i in seq_len(5L)) {
  split_a[rsample::complement(folds$splits[[i]])] <- i
}

# Identical per-class shuffle and RNG call order to strat_ids(y, 5, 2026).
set.seed(2026)
split_b <- integer(length(y))
for (label in unique(y)) {
  rows <- which(y == label)
  split_b[rows] <- sample(rep_len(seq_len(5L), length(rows)))
}
write.csv(data.frame(A = split_a, B = split_b), args[2], row.names = FALSE)
message(R.version.string, ", rsample ", packageVersion("rsample"))
