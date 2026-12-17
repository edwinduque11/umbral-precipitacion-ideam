#!/usr/bin/env bash
# Inicia Airflow en modo "standalone" (base de datos, scheduler, API y la interfaz web en un solo proceso)
# y le indica dónde están el DAG y el proyecto. Deja esta terminal abierta; Ctrl+C para detenerlo.
#     bash orchestration/airflow_wsl/iniciar.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
export PROYECTO_UMBRAL_HOME="$PWD"
export AIRFLOW_HOME="${AIRFLOW_HOME:-$HOME/airflow}"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/orchestration/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
# Demo local: sin pantalla de login (todos entran como admin). No usar así en un servidor compartido.
export AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS=True
export AIRFLOW__API__PORT="${AIRFLOW_PORT:-8080}"
mkdir -p "$AIRFLOW_HOME" data/warehouse

AIRFLOW_VENV="${AIRFLOW_VENV:-$HOME/airflow-venv}"
AF="$AIRFLOW_VENV/bin/airflow"
export PATH="$AIRFLOW_VENV/bin:$PATH"   # standalone lanza subprocesos "airflow"
[ -x "$AF" ] || { echo "No encuentro Airflow. Corre primero: bash orchestration/airflow_wsl/instalar.sh"; exit 1; }
[ -x .venv/bin/python ] || { echo "No encuentro .venv del proyecto. Corre primero instalar.sh"; exit 1; }

echo "Proyecto:      $PROYECTO_UMBRAL_HOME"
echo "AIRFLOW_HOME:  $AIRFLOW_HOME"
echo "Carpeta DAGs:  $AIRFLOW__CORE__DAGS_FOLDER"
echo
echo ">> Abre en el navegador de Windows:  http://localhost:${AIRFLOW__API__PORT}"
echo ">> No pide usuario ni contraseña (modo demo local)."
echo ">> Espera ~1 minuto hasta que aparezca 'Airflow is ready' antes de abrir la página."
echo
exec "$AF" standalone
