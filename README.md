# ¿Es adecuado el umbral de 6 mm/min para marcar precipitación "dudosa"?

Proyecto integrador de Business Intelligence · Análisis de Datos, Capa 2 (Estud-IA 2026)
**Equipo:** Ana María Gutiérrez, José Luis Quintero, Edwin Duque.

> **Para revisar la entrega:**
> **[Abrir el tablero / presentación](https://edwinduque11.github.io/umbral-precipitacion-ideam/reports/tablero_umbral.html)** ·
> **[Documentación del modelo dbt](https://edwinduque11.github.io/umbral-precipitacion-ideam/docs/dbt/)** ·
> **[Notebook de análisis](analysis.ipynb)** ·
> **[Datos crudos (Release v1.0-entrega)](https://github.com/edwinduque11/umbral-precipitacion-ideam/releases/tag/v1.0-entrega)**

## Evidencias por criterio de la rúbrica

| Criterio (puntos) | Qué se demuestra | Evidencia |
|---|---|---|
| **Problema y alcance (10)** | Pregunta, decisión (mantener / ajustar / regionalizar), alcance y grano | [Problema y decisión](#problema-y-decisión) · [`ficha_inicio.md`](ficha_inicio.md) |
| **Ingesta y automatización (20)** | API Socrata paginada por estación × mes, reintentos 429/5xx, procedencia y fecha de extracción. 2.345 bloques, **0 con error**. DAG de Airflow de 4 tareas ejecutado con éxito | [`ingestion/extract_ideam.py`](ingestion/extract_ideam.py) · [`ingestion/evidencia_ingesta.log`](ingestion/evidencia_ingesta.log) · [`data/raw/manifiesto_extraccion.json`](data/raw/manifiesto_extraccion.json) · [`orchestration/dags/ideam_umbral_dag.py`](orchestration/dags/ideam_umbral_dag.py) · [logs de cada tarea en Airflow](orchestration/evidencia/airflow_ui/) · [capturas de la interfaz](#airflow) |
| **Transformación y modelo (25)** | dbt + DuckDB: fuente, 3 staging, 2 intermediate, 5 marts. Hecho `fct_precipitacion` (grano estación + sensor + fecha/hora), 3 dimensiones. 46 pruebas (`not_null`, `unique`, `relationships`, `accepted_values`, genéricas propias y singulares). **`dbt build`: PASS=55, WARN=1, ERROR=0** | [`dbt_project/`](dbt_project/) · [`quality/evidencia_dbt_build.log`](quality/evidencia_dbt_build.log) · [documentación dbt con linaje](https://edwinduque11.github.io/umbral-precipitacion-ideam/docs/dbt/) |
| **SQL avanzado (20)** | 2 preguntas analíticas con CTE y funciones ventana (`rank`, `LAG`/`LEAD`, acumulados `RANGE`); granularidad, cardinalidad y **reconciliación antes/después del join** (6.538.573 filas y 274.687,39 mm en ambos lados) | [`sql/`](sql/) · [`reports/resultados/`](reports/resultados/) · [Preguntas SQL](#preguntas-sql) |
| **Calidad y documentación (15)** | Diccionario de datos, reglas de completitud, exactitud, consistencia y oportunidad; **12 comprobaciones automatizadas** con resultado; privacidad y acceso; sin credenciales en el repo (token solo por variable de entorno) | [`quality/diccionario_datos.md`](quality/diccionario_datos.md) · [`quality/resultados_calidad.md`](quality/resultados_calidad.md) · [`quality/run_quality_checks.py`](quality/run_quality_checks.py) · [`docs/GUIA_EJECUCION_LOCAL.md`](docs/GUIA_EJECUCION_LOCAL.md) · [`.env.example`](.env.example) |
| **Comunicación y sustentación (10)** | Tablero que es también la presentación (13 diapositivas): indicadores, 4 gráficos, mapa de estaciones, recomendación y límites | [tablero en línea](https://edwinduque11.github.io/umbral-precipitacion-ideam/reports/tablero_umbral.html) · [`reports/tablero_umbral.html`](reports/tablero_umbral.html) · [`analysis.ipynb`](analysis.ipynb) · [Contribuciones](#contribuciones-por-integrante) |

### Vista previa del tablero

| | |
|---|---|
| ![Portada](docs/img/tablero_inicio.jpg) | ![Flujo de datos](docs/img/tablero_flujo.jpg) |
| ![Modelo](docs/img/tablero_modelo.jpg) | ![Calidad](docs/img/tablero_calidad.jpg) |
| ![Hallazgo](docs/img/tablero_hallazgo1.jpg) | ![Mapa de estaciones](docs/img/tablero_mapa-estaciones.jpg) |

![Decisión](docs/img/tablero_decision.jpg)

### Airflow

Ejecución exitosa del DAG `ideam_umbral_precipitacion` disparada desde la interfaz web (Airflow 3.1.8):

| DAG activo | Ejecución | Logs |
|---|---|---|
| ![Lista de DAGs](docs/img/airflow_01_lista.png) | ![Trigger](docs/img/airflow_02_trigger.png) | ![Logs](docs/img/airflow_03_logs.png) |

## Problema y decisión

El SIATA marca como *dudoso* todo registro de precipitación por encima de **6 mm/min**, con la hipótesis de que esa
intensidad es físicamente imposible en Colombia. Evaluamos el umbral con observaciones públicas del IDEAM para decidir
si conviene **mantenerlo, ajustarlo o regionalizarlo**.

**Respuesta corta (datos 2024-01 a 2026-11, 67 estaciones de Antioquia, 6,5 millones de observaciones):**

| Hallazgo | Valor |
|---|---|
| Intensidad máxima en pluviómetros de 10 min (lluvia real) | **3,0 mm/min** (50 % del umbral); p99,9 = 1,94 mm/min |
| Máximo en el Valle de Aburrá (sensor 10 min) | 2,29 mm/min |
| Registros > 6 mm/min | **16**, todos del sensor GPRS 0257 de los aeropuertos Olaya Herrera y José María Córdova, entre las 04:00 y las 04:22 |
| De esos 16, sin lluvia en el otro sensor de la misma estación (±30 min) | **13** (errores) |

**Recomendación:** **mantener** 6 mm/min como umbral de dato dudoso, pero **cambiar el argumento**: no es
"físicamente imposible" (el récord mundial de 1 minuto es 31,2 mm, OMM), sino que está muy por encima de toda la lluvia
observada en la región y lo que lo supera son errores de transmisión. **Añadir** una regla de revisión para picos
aislados > 3 mm/min en sensores de 1-2 minutos. No se justifica regionalizar. Detalle en
[`reports/tablero_umbral.html`](reports/tablero_umbral.html) y [`analysis.ipynb`](analysis.ipynb).

## Flujo

```
API Socrata IDEAM ──► ingestion/extract_ideam.py ──► data/raw/ (CSV por estación y mes + manifiesto)
   (s54a-sgyg)            paginación, reintentos             │
                                                             ▼
                         dbt_project/ (DuckDB): staging ─► intermediate ─► marts (hecho + 3 dimensiones + mart)
                                                             │   56 nodos: 10 modelos, 46 pruebas
                                                             ▼
                         quality/run_quality_checks.py  (12 comprobaciones: completitud, exactitud, consistencia, oportunidad)
                                                             ▼
                         sql/run_queries.py ─► reports/resultados/*.csv ; reports/build_report.py ─► tablero HTML
```

Orquestado por el DAG `orchestration/dags/ideam_umbral_dag.py` (Airflow): `extraer_socrata >> dbt_build >> validar_calidad >> consultas_y_reporte`.

## Cómo reproducir

**Guía detallada paso a paso para Windows (y Linux/macOS): [`docs/GUIA_EJECUCION_LOCAL.md`](docs/GUIA_EJECUCION_LOCAL.md).**

Requisitos: Python 3.12 o 3.13. No usa servicios pagos.

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows (PowerShell)
source .venv/bin/activate           # Linux / macOS
pip install -r requirements.txt
cp .env.example .env                # opcional: SOCRATA_APP_TOKEN (no se versiona)

python run_pipeline.py              # las 4 etapas del DAG, en orden (≈15 min la primera vez, por la API)
python run_pipeline.py --desde dbt  # sin volver a llamar a la API
```

Etapa por etapa:

```bash
python ingestion/extract_ideam.py --start 2024-01 --end 2026-11 --departamento Antioquia
python ingestion/extract_ideam.py --start 2026-11 --end 2026-11 --estaciones 0027010810 --raw-dir data/raw_prueba  # prueba corta
cd dbt_project && dbt build --profiles-dir . && cd ..
python quality/run_quality_checks.py
python sql/run_queries.py && python reports/build_report.py
jupyter notebook analysis.ipynb
```

**Copia local de los datos crudos:** los CSV de la extracción del 16-dic-2026 (315 MB, 21 MB comprimidos) no se
versionan en git; están publicados en el [Release v1.0-entrega](https://github.com/edwinduque11/umbral-precipitacion-ideam/releases/tag/v1.0-entrega) como `datos_crudos_ideam_antioquia.zip`.
Descomprímelo en la raíz del repositorio (queda `data/raw/estacion=*/...`) y ejecuta `python run_pipeline.py`: la ingesta
salta cada bloque estación-mes ya descargado, así la demo no depende de la API. Sin ese archivo, la ingesta los
vuelve a descargar (≈15 min). Para forzar una descarga nueva, borra `data/raw/estacion=*`.

**Con Airflow** (en Windows, mediante WSL; guía completa en [`docs/GUIA_EJECUCION_LOCAL.md`](docs/GUIA_EJECUCION_LOCAL.md#12-ejecutar-el-flujo-con-airflow-wsl)):

```bash
bash orchestration/airflow_wsl/instalar.sh   # una vez: .venv del proyecto + ~/airflow-venv
bash orchestration/airflow_wsl/iniciar.sh    # airflow standalone -> http://localhost:8080
# En la interfaz: Dags -> activar ideam_umbral_precipitacion -> Trigger -> ver grilla y Logs de cada tarea
```

Evidencia de ejecuciones exitosas: [`orchestration/evidencia/airflow_ui/`](orchestration/evidencia/airflow_ui/) (log de cada
tarea, disparada desde la interfaz web) y [`orchestration/evidencia/airflow_dags_test.log`](orchestration/evidencia/airflow_dags_test.log).

## Requisitos de la guía, dónde está cada uno

| Requisito | Evidencia |
|---|---|
| A. Ingesta | `ingestion/extract_ideam.py`: API Socrata, paginación `$limit/$offset` por estación × mes (las consultas grandes hacen timeout), reintentos con espera exponencial para 429/5xx/timeouts, escritura atómica, reanudable, token por variable de entorno. Procedencia y fecha en `data/raw/manifiesto_extraccion.json`; log en `ingestion/evidencia_ingesta.log` (2.345 bloques, 0 con error, varios reintentos 500/503 recuperados). |
| B. Automatización | DAG de Airflow con extracción, transformación y validación; `run_pipeline.py` equivalente (multiplataforma); log de `airflow dags test`. |
| C. Transformación y modelo | `dbt_project/`: fuente, 3 staging, 2 intermediate, 5 marts. Hecho `fct_precipitacion` con grano **estación + sensor + fecha/hora**, dimensiones `dim_estacion`, `dim_sensor`, `dim_tiempo`. Pruebas `not_null`, `unique`, `relationships`, `accepted_values` y 3 singulares. `dbt build`: 55 PASS, 1 WARN (completitud). |
| D. Consultas | `sql/03` (pregunta 1, CTE + `rank()`), `sql/04` (pregunta 2, `LAG`/`LEAD` + acumulados móviles `RANGE`), `sql/01` granularidad y cardinalidad, `sql/02` reconciliación antes/después del join, `sql/05` sensibilidad, `sql/07` validación cruzada. |
| E. Calidad y gobernanza | `quality/diccionario_datos.md` (columnas, fuente, reglas, privacidad); `quality/run_quality_checks.py` -> `quality/resultados_calidad.md`; `quality/evidencia_dbt_build.log`. |
| F. Comunicación | `reports/tablero_umbral.html`: tablero que también es la presentación (13 diapositivas navegables con el teclado: problema, datos, flujo, modelo, calidad, hallazgos, decisión, límites, equipo), con indicadores, 4 gráficos y tablas; y `analysis.ipynb`. |

## Preguntas SQL

1. **¿Qué intensidades (mm/min) se observan por estación y cuántos registros superan 6 mm/min?** (`sql/03_p1_distribucion_intensidad.sql`)
2. **¿Los registros más intensos son picos aislados (probable error) o están dentro de tormentas?** (`sql/04_p2_picos_aislados_vs_tormentas.sql`)

Reconciliación (`sql/02`): 6.538.573 filas y 274.687,39 mm antes y después de unir el hecho con las tres dimensiones;
16 registros sobre el umbral en ambos casos. El test dbt `assert_reconciliacion_staging_hecho` además verifica que
staging = hecho + 90 duplicados desplazados descartados.

## Decisiones técnicas que vale la pena explicar

- **Paginación por estación × mes con `$order=:id`**: las agregaciones y los rangos largos hacen timeout en datos.gov.co; ordenar por `fechaobservacion` también es lento. Bloques de un mes responden en ~1,5 s.
- **Duplicados**: 936.931 filas (12,5 %) son duplicados exactos en la API (mismo valor); se eliminan en staging. Además se descubrieron 90 "duplicados desplazados" (mismo acumulado repetido 1 minuto después) que inflaban la intensidad de El Bagre; se descartan en `int_precipitacion_depurada`.
- **Intensidad**: `valor_mm / intervalo_efectivo`, sin dividir nunca por menos que el periodo nominal del sensor (10 o 2 min), para no fabricar intensidades.
- **Validación cruzada**: las dos estaciones con dos sensores permiten comprobar si un pico tiene respaldo físico.

## Limitaciones

- Periodo de ~3 años y solo estaciones IDEAM activas en noviembre de 2026; no incluye la red SIATA, así que la conclusión se extrapola a sus sensores.
- El IDEAM publica datos con un control de calidad básico (corrige o elimina valores). Ningún registro supera ~30 mm, lo que sugiere un tope: con el sensor de 10 min no se puede observar más de ~3 mm/min.
- La intensidad del sensor 0240 es un promedio de 10 minutos y subestima picos de 1 minuto; el sensor de 2 min solo está en 2 estaciones.
- La mitad de las series tiene completitud menor al 80 % (alerta, no bloquea).

## Estructura

```
README.md                 este archivo
ficha_inicio.md           ficha de inicio del proyecto
ingestion/                extracción Socrata + log
orchestration/dags/       DAG de Airflow ; orchestration/evidencia/ log de ejecución
dbt_project/              proyecto dbt (DuckDB): models/, tests/, profiles.yml
sql/                      consultas analíticas + run_queries.py
analysis.ipynb            notebook de análisis (ejecutado)
quality/                  diccionario, comprobaciones automatizadas y resultados
reports/                  tablero HTML, figuras PNG, resultados CSV
data/raw/                 copia local de la API (CSV por estación y mes, catálogo, manifiesto)
run_pipeline.py           ejecución equivalente al DAG (multiplataforma; run_pipeline.sh es un atajo)
docs/                     guía de ejecución local, capturas, documentación dbt (docs/dbt/)
index.html                portada de GitHub Pages (enlaces al tablero y a la documentación)
```

## Contribuciones por integrante

Reparto propuesto en la ficha de inicio (ajústenlo a lo que cada uno haga y defienda en la sustentación):

| Integrante | Responsabilidad | Qué explica en la sustentación |
|---|---|---|
| Edwin Duque | Ingesta Socrata y DAG de Airflow | Por qué se pagina por estación × mes y cómo se manejan errores; contexto SIATA del umbral |
| Ana María Gutiérrez | Modelo dbt (staging, intermediate, marts) y pruebas | Grano del hecho, regla del intervalo efectivo, duplicados desplazados, pruebas y reconciliación |
| José Luis Quintero | Consultas SQL, notebook y tablero | Preguntas 1 y 2, validación cruzada y recomendación |

Los tres comparten calidad, README y sustentación.

## Fuentes

- IDEAM, *Precipitación*, datos.gov.co, dataset `s54a-sgyg`, licencia CC BY-SA 4.0.
- DANE, Marco Geoestadístico Nacional 2018 (límites municipales, versión simplificada de github.com/caticoa3/colombia_mapa), en `data/geo/`.
- Mapa interactivo con Leaflet 1.9.4 (BSD-2, incluido en `reports/vendor/leaflet/`); mapas de fondo © OpenStreetMap/CARTO y Esri (requieren internet).
- OMM, archivo de extremos meteorológicos: mayor precipitación en 1 minuto, 31,2 mm (Unionville, Maryland, EE. UU., 4-jul-1956). https://wmo.int/ar/asu-map?map=Rain_031
