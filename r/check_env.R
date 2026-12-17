# Day 1 smoke test: confirm R is installed and working
cat("R version:", R.version.string, "\n")
x <- c(1.2, 2.3, 3.1, 4.8)
cat("Mean of test vector:", mean(x), "\n")
cat("R is working\n")
