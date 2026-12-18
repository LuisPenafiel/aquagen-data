#!/usr/bin/env bash
# Installs the R packages used by the report, as ready-made system packages (fast, no compiling).
#   bash r/install_packages.sh

# Some base images ship a Yarn apt source with an expired key; it breaks "apt-get update".
sudo sh -c 'grep -rl "yarnpkg.com" /etc/apt/sources.list.d/ 2>/dev/null | xargs -r rm -f'

sudo apt-get update || echo "apt-get update reported warnings, continuing"
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    r-cran-ggplot2 r-cran-dplyr r-cran-knitr r-cran-rmarkdown pandoc || {
  echo "Package installation failed. Send the error above to get help."
  exit 1
}

echo "==> Installed R packages:"
Rscript -e 'for (p in c("ggplot2", "dplyr", "knitr", "rmarkdown")) cat(" ", p, as.character(packageVersion(p)), "\n")'
