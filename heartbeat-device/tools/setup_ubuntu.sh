#!/usr/bin/env bash
# Ubuntu 24.04 で、このプロジェクトの道具を全部そろえる。ほかの OS は docs/setup.md を読む。
#   bash tools/setup_ubuntu.sh
# 入るもの: KiCad 7（pcbnew の Python も）、Java 21（Freerouting 用）、poppler-utils、
#           .venv（CadQuery 2.8 / schemdraw / openpyxl。pcbnew も見えるように --system-site-packages）、
#           tools/freerouting-2.1.0.jar（自動配線をやり直すときだけ使う）
set -eu
cd "$(dirname "$0")/.."

sudo apt-get update
sudo apt-get install -y kicad openjdk-21-jre-headless poppler-utils python3-venv python3-pip git curl

python3 -m venv --system-site-packages .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install "cadquery==2.8.0" "schemdraw==0.23" openpyxl

[ -f tools/freerouting-2.1.0.jar ] || curl -L -o tools/freerouting-2.1.0.jar \
  https://github.com/freerouting/freerouting/releases/download/v2.1.0/freerouting-2.1.0.jar

.venv/bin/python -c "import cadquery, pcbnew; print('cadquery', cadquery.__version__, '/ KiCad', pcbnew.Version())"
kicad-cli --version
echo "準備できた。確かめるには: PY=.venv/bin/python bash tools/check_all.sh"
