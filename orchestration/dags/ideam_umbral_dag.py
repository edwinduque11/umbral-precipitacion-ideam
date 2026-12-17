"""
DAG de Airflow: extracción (API Socrata IDEAM) -> transformación (dbt build) -> validación (calidad)
-> consultas analíticas y reporte.

Adaptado del patrón de DAG del curso (BashOperator por etapa). La ruta del proyecto se toma de la
variable de entorno PROYECTO_UMBRAL_HOME (por defecto, la carpeta raíz del repositorio).
El token de Socrata, si se usa, va en la variable de entorno SOCRATA_APP_TOKEN (nunca en el código).
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG

try:  # Airflow 3
    from airflow.providers.standard.operators.bash import BashOperator
except ImportError:  # Airflow 2
    from airflow.operators.bash import BashOperator

HOME = os.getenv("PROYECTO_UMBRAL_HOME", str(Path(__file__).resolve().parents[2]))
PY = os.getenv("PROYECTO_UMBRAL_PYTHON", f"{HOME}/.venv/bin/python")
DBT = os.getenv("PROYECTO_UMBRAL_DBT", f"{HOME}/.venv/bin/dbt")

default_args = {
    "owner": "equipo-umbral",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="ideam_umbral_precipitacion",
    description="Evalúa el umbral SIATA de 6 mm/min con datos IDEAM (Socrata)",
    start_date=datetime(2026, 12, 1),
    # Manual para la demo (se dispara con el botón "Trigger"). En operación sería "@monthly".
    schedule=None,
    catchup=False,
    max_active_runs=1,  # DuckDB admite un solo escritor: nunca dos ejecuciones a la vez
    default_args=default_args,
    tags=["ideam", "socrata", "dbt", "calidad"],
) as dag:
    extraer = BashOperator(
        task_id="extraer_socrata",
        bash_command=f"cd {HOME} && {PY} ingestion/extract_ideam.py "
                     "--start {{ params.start }} --end {{ params.end }} --departamento Antioquia",
        params={"start": "2024-01", "end": "2026-11"},
    )
    transformar = BashOperator(
        task_id="dbt_build",
        bash_command=f"cd {HOME}/dbt_project && {DBT} build --profiles-dir .",
    )
    validar = BashOperator(
        task_id="validar_calidad",
        bash_command=f"cd {HOME} && {PY} quality/run_quality_checks.py",
    )
    consultar = BashOperator(
        task_id="consultas_y_reporte",
        bash_command=f"cd {HOME} && {PY} sql/run_queries.py && {PY} reports/build_report.py",
    )

    extraer >> transformar >> validar >> consultar
