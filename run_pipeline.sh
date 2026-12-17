#!/usr/bin/env bash
# Atajo para Linux/macOS/Git Bash: llama al orquestador multiplataforma con el Python del entorno virtual.
set -euo pipefail
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; else PY=.venv/Scripts/python.exe; fi
"$PY" run_pipeline.py "$@"
