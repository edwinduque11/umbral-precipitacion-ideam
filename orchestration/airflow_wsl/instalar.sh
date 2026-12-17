#!/usr/bin/env bash
# Instala todo lo necesario para correr el DAG con Airflow dentro de WSL (Ubuntu) o Linux.
# Se ejecuta UNA vez, desde la raíz del repositorio clonado en Linux:
#     bash orchestration/airflow_wsl/instalar.sh
#
# Usa "uv" para crear los entornos con Python 3.12, sin importar qué Python traiga Ubuntu
# (Airflow 3.1 exige Python < 3.14, y las versiones recientes de Ubuntu ya traen 3.14).
set -euo pipefail
cd "$(dirname "$0")/../.."
PROYECTO="$PWD"
PY_VERSION="${PY_VERSION:-3.12}"
AIRFLOW_VENV="${AIRFLOW_VENV:-$HOME/airflow-venv}"

echo "== 1/4 Paquetes del sistema (pide tu contraseña de Ubuntu)"
sudo apt-get update -y
sudo apt-get install -y curl git build-essential

echo "== 2/4 uv (gestor de entornos y versiones de Python)"
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
uv --version

echo "== 3/4 Entorno del proyecto (.venv, Python $PY_VERSION): dbt, DuckDB, pandas..."
uv venv --clear --python "$PY_VERSION" .venv     # uv descarga Python $PY_VERSION si no está instalado
uv pip install --python .venv/bin/python -r requirements.txt

echo "== 4/4 Entorno de Airflow ($AIRFLOW_VENV, Python $PY_VERSION), separado para no mezclar dependencias"
uv venv --clear --python "$PY_VERSION" "$AIRFLOW_VENV"
uv pip install --python "$AIRFLOW_VENV/bin/python" -r orchestration/requirements-airflow.txt

mkdir -p data/raw data/warehouse
echo
.venv/bin/python --version
"$AIRFLOW_VENV/bin/airflow" version
echo
echo "Listo. Proyecto en: $PROYECTO"
echo "Si tienes los datos crudos en Windows, cópialos (opcional, evita 17 min de descarga):"
echo "  cp -r /mnt/c/Users/<TU_USUARIO>/Documents/umbral-precipitacion-ideam/data/raw/* data/raw/"
echo "Luego inicia Airflow con:  bash orchestration/airflow_wsl/iniciar.sh"
