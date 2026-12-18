#!/usr/bin/env bash
# Installs the project dependencies (Python packages and R).
# Runs automatically when the dev container is created, and can also be run by hand:
#   bash .devcontainer/post-create.sh

cd "$(dirname "$0")/.." || exit 1

echo "==> [1/3] Installing Python packages"
python -m pip install --upgrade pip || exit 1
python -m pip install -r requirements.txt || exit 1

echo "==> [2/3] Installing R"
# Some base images ship a Yarn apt source whose signing key has expired.
# It breaks "apt-get update" and we do not need Yarn, so remove it.
sudo sh -c 'grep -rl "yarnpkg.com" /etc/apt/sources.list.d/ 2>/dev/null | xargs -r rm -f'

sudo apt-get update || echo "apt-get update reported warnings, continuing"
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends r-base || {
  echo "R installation failed. Python is ready; send the error above to get help."
  exit 1
}

echo "==> [3/3] Installing R packages for the report"
bash r/install_packages.sh || exit 1

echo "==> Done. Check the environment with:"
echo "    python python/check_env.py"
echo "    Rscript r/check_env.R"
