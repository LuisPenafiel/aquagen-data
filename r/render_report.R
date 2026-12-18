# Day 5 (part 2): render the R Markdown report to reports/genetic_report.md
#
# Usage (from the project folder):
#   Rscript r/render_report.R
#
# It reads the CSV files in data/export/ (create them with python/export_for_r.py).

needed <- c("rmarkdown", "knitr", "dplyr", "ggplot2")
missing <- needed[!vapply(needed, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing) > 0) {
  stop("Missing R packages: ", paste(missing, collapse = ", "),
       ". Install them with: bash r/install_packages.sh")
}
if (!file.exists("data/export/animals_analysis.csv")) {
  stop("No data to report. Run first: python python/export_for_r.py")
}

rmarkdown::render("reports/genetic_report.Rmd", quiet = TRUE)
cat("Report written to reports/genetic_report.md\n")
