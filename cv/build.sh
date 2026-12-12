#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "$0")"
if ! command -v latexmk >/dev/null || ! command -v lualatex >/dev/null; then
    echo "Install TeX Live with LuaLaTeX, Japanese support and latexmk (see README.md)." >&2
    exit 1
fi

python3 ../scripts/render_records.py
mkdir -p build ../assets/pdfs
latexmk -norc -lualatex -interaction=nonstopmode -halt-on-error -file-line-error -outdir=build cv.tex
test -s build/cv.pdf
cp build/cv.pdf ../assets/pdfs/Shun_Sakurai_CV.pdf
printf 'Built assets/pdfs/Shun_Sakurai_CV.pdf\n'
