#!/usr/bin/env bash
# Instala todo lo necesario para correr el DAG con Airflow dentro de WSL (Ubuntu) o Linux.
# Se ejecuta UNA vez, desde la raíz del repositorio clonado en Linux:
#     bash orchestration/airflow_wsl/instalar.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
PROYECTO="$PWD"

echo "== 1/3 Paquetes del sistema (pide tu contraseña de Ubuntu)"
sudo apt-get update -y
sudo apt-get install -y python3-venv python3-dev build-essential git

echo "== 2/3 Entorno del proyecto (.venv): dbt, DuckDB, pandas..."
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

echo "== 3/3 Entorno de Airflow (~/airflow-venv), separado para no mezclar dependencias"
AIRFLOW_VENV="${AIRFLOW_VENV:-$HOME/airflow-venv}"
python3 -m venv "$AIRFLOW_VENV"
"$AIRFLOW_VENV/bin/pip" install --upgrade pip
"$AIRFLOW_VENV/bin/pip" install -r orchestration/requirements-airflow.txt

mkdir -p data/raw data/warehouse
echo
echo "Listo. Proyecto en: $PROYECTO"
echo "Si tienes los datos crudos en Windows, cópialos (opcional, evita 17 min de descarga):"
echo "  cp -r /mnt/c/Users/<TU_USUARIO>/Documents/umbral-precipitacion-ideam/data/raw/* data/raw/"
echo "Luego inicia Airflow con:  bash orchestration/airflow_wsl/iniciar.sh"
