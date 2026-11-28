#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
slides_python="${SLIDES_PYTHON:-python3}"
export PYTHONDONTWRITEBYTECODE=1
"$slides_python" source/build_report_figures.py
"$slides_python" source/build_slides.py
source/soffice-docker.sh --headless --convert-to pdf:impress_pdf_Export --outdir . Agent-Trace-轨迹复用与数据管理-20261128.pptx
"$slides_python" source/render_preview.py
"$slides_python" source/verify_delivery.py --mode content
