# Guía para ejecutar el proyecto en tu computador (Windows)

La idea es correr cada etapa por separado, entender qué hace y revisar qué deja como resultado. Al final, un solo
comando corre todo. Calcula unos 30 minutos la primera vez.

Todos los comandos son para **PowerShell**, abierto en la carpeta del proyecto. Cuando una línea empieza con `#`,
es un comentario y no se ejecuta.

---

## 0. Requisitos (una sola vez)

1. **Python 3.12 o 3.13**, desde https://www.python.org/downloads/windows/. En el instalador marca
   **"Add python.exe to PATH"**. Evita la 3.14, porque algunas librerías todavía no la soportan. Para verificar:
   ```powershell
   py --version
   ```
2. **Git para Windows**, desde https://git-scm.com/download/win (con las opciones por defecto).
3. Opcional: **VS Code** con las extensiones Python y Jupyter, para abrir el notebook y navegar el código.

## 1. Clonar el repositorio

```powershell
cd $HOME\Documents
git clone https://github.com/edwinduque11/umbral-precipitacion-ideam.git
cd umbral-precipitacion-ideam
```
El repositorio es privado, así que Git abre una ventana para iniciar sesión en GitHub. Hazlo con tu cuenta.

## 2. Entorno virtual y dependencias

El entorno virtual (`.venv`) aísla las librerías del proyecto de las del resto del computador.

```powershell
py -3.12 -m venv .venv            # o py -3.13
.\.venv\Scripts\Activate.ps1      # al inicio de la línea debe aparecer (.venv)
python -m pip install --upgrade pip
pip install -r requirements.txt   # dbt, DuckDB, pandas, matplotlib, jupyter...
```

Si PowerShell dice que **"la ejecución de scripts está deshabilitada"**, ejecuta esto una vez y vuelve a activar el entorno:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Cada vez que abras una terminal nueva para trabajar en el proyecto, vuelve a activar el entorno con `.\.venv\Scripts\Activate.ps1`.

## 3. Copiar los datos crudos desde el ZIP (recomendado)

El repositorio no trae los CSV de la API, que pesan 315 MB. Los tienes dos opciones:

- **A. Copiarlos del ZIP** (1 minuto). Así la ingesta no vuelve a descargar nada:
  ```powershell
  Expand-Archive -Path "$HOME\Downloads\proyecto_umbral_precipitacion.zip" -DestinationPath "$HOME\Downloads\zip_umbral"
  Copy-Item -Recurse -Force "$HOME\Downloads\zip_umbral\proyecto\data\raw\*" ".\data\raw\"
  ```
  Ajusta la ruta si guardaste el ZIP en otra carpeta. Al terminar, `data\raw\` debe tener 67 carpetas
  `estacion=...`, más `catalogo_estaciones.json` y `manifiesto_extraccion.json`.
- **B. Descargarlos de la API** (unos 17 minutos). Es la etapa 5 sin el paso A.

## 4. Prueba corta de la ingesta (1 estación, 1 mes)

Sirve para ver la API en acción sin esperar. Escribe en una carpeta aparte (`data\raw_prueba`), así no se mezcla con los datos reales:

```powershell
python ingestion\extract_ideam.py --start 2026-11 --end 2026-11 --estaciones 0027010810 --raw-dir data\raw_prueba
```

**Qué mirar:**
- En la consola, el log: catálogo → 1 bloque → `listo: ~3.500 filas, 0 bloques con error`.
- `data\raw_prueba\estacion=0027010810\2026-11.csv`: ábrelo en Excel. Cada fila es una observación cada 10 minutos de Santa Elena.
- `data\raw_prueba\manifiesto_extraccion.json`: la procedencia (endpoint, licencia, fecha de extracción, filas).
- Si la corres otra vez, el bloque sale como `cache` y no se descarga de nuevo. Eso es lo que la hace reanudable.

Código para leer: `ingestion\extract_ideam.py` (funciones `fetch_catalog`, `fetch_block`, `get_with_retry`).

## 5. Ingesta completa

```powershell
python ingestion\extract_ideam.py --start 2024-01 --end 2026-11 --departamento Antioquia
```
Si copiaste los datos del ZIP, termina en segundos, porque todos los bloques salen como `cache`. Sin el ZIP tarda unos 17 minutos.
Puede que veas avisos `HTTP 500/503 ... reintento`: es el manejo de errores funcionando.

## 6. Transformación con dbt

```powershell
cd dbt_project
dbt debug --profiles-dir .        # verifica la conexión a DuckDB
dbt build --profiles-dir .        # crea los modelos Y corre las pruebas (unos 30 s)
```

**Qué mirar:**
- El resultado esperado es `PASS=55 WARN=1 ERROR=0`. El WARN es la alerta de completitud: varias series tienen menos del 80 % de los datos esperados.
- Se crea la base `..\data\warehouse\umbral.duckdb`, con todas las tablas.
- El orden en que se construyen los modelos es staging → intermediate → marts.

Otros comandos útiles para entender el modelo:
```powershell
dbt ls --profiles-dir .                                     # lista modelos y pruebas
dbt test --profiles-dir . --select fct_precipitacion        # solo las pruebas del hecho
dbt docs generate --profiles-dir .
dbt docs serve --profiles-dir .                             # abre en el navegador el diagrama de linaje (Ctrl+C para cerrar)
cd ..
```
`dbt docs serve` sirve mucho para la sustentación, porque muestra gráficamente cómo cada modelo depende del anterior.

**Para explorar la base con SQL** (opcional):
```powershell
python -c "import duckdb; c=duckdb.connect('data/warehouse/umbral.duckdb', read_only=True); print(c.sql('select * from mart_intensidad_estacion order by max_intensidad_mm_min desc limit 5'))"
```

## 7. Calidad

```powershell
python quality\run_quality_checks.py
```
Imprime la tabla de las 12 comprobaciones y la guarda en `quality\resultados_calidad.md`. Si alguna comprobación
bloqueante falla, el script termina con error y el flujo se detiene. Las reglas están explicadas en `quality\diccionario_datos.md`.

## 8. Consultas SQL y tablero

```powershell
python sql\run_queries.py        # corre sql\01 ... sql\07 y guarda cada resultado en reports\resultados\*.csv
python reports\build_report.py   # genera las figuras y reports\tablero_umbral.html
```
Abre los `.sql` en VS Code mientras ves sus resultados. La pregunta 1 es `03_...` y la pregunta 2 es `04_...`.

## 9. Todo de una vez

```powershell
python run_pipeline.py                 # las 4 etapas en orden, igual que el DAG
python run_pipeline.py --desde dbt     # sin tocar la API (útil en la presentación)
```
Si una etapa falla, el flujo se detiene ahí y te dice cuál fue.

## 10. Notebook

```powershell
jupyter notebook analysis.ipynb
```
También puedes abrirlo en VS Code y elegir el kernel `.venv`. Corre las celdas en orden: cada una lee la base DuckDB y ejecuta una de las consultas.

> **Importante:** DuckDB no deja que dos programas escriban en la base al mismo tiempo. Antes de volver a correr
> `dbt build` o `run_pipeline.py`, **cierra el notebook** (o reinicia el kernel). Si no, verás el error
> `Could not set lock on file ... umbral.duckdb`.

## 11. El tablero para la presentación

```powershell
start reports\tablero_umbral.html
```
Es un solo archivo HTML, no necesita internet ni servidor y se puede copiar a cualquier computador.

| Tecla | Acción |
|---|---|
| → / ↓ / espacio / AvPág | siguiente diapositiva |
| ← / ↑ / RePág | anterior |
| F | pantalla completa |
| T | índice (saltar a una sección) |
| Inicio / Fin | primera / última |

Las 13 diapositivas son: portada, problema y decisión, datos, flujo, modelo, calidad, 4 de hallazgos (una es el mapa interactivo de estaciones),
recomendación, limitaciones y equipo. En el mapa, los límites municipales se ven siempre; el mapa de fondo (claro, topográfico o
satélite) necesita internet y se cambia con el control de capas. En "Los 16 registros..." hay un desplegable con la tabla de la validación cruzada.
Para imprimir o exportar a PDF usa Ctrl+P: cada diapositiva sale en una página.

## 12. Ejecutar el flujo con Airflow (WSL)

Airflow no corre nativo en Windows, así que se ejecuta dentro de **WSL** (Ubuntu dentro de Windows), y la interfaz
web se abre en el navegador de Windows. Este camino está probado de punta a punta: el DAG corrió sus 4 tareas en
unos 40 segundos (con los datos ya copiados).

### 12.1 Instalar WSL (una vez, unos 10 minutos)
En **PowerShell como administrador**:
```powershell
wsl --install -d Ubuntu
```
Reinicia si lo pide. Al abrir "Ubuntu" desde el menú Inicio, te pide crear un usuario y una contraseña de Linux:
anótalos, porque la contraseña se usa con `sudo`.

### 12.2 Clonar el proyecto dentro de Ubuntu e instalar (una vez, unos 10 minutos)
En la terminal de **Ubuntu**:
```bash
cd ~
git clone https://github.com/edwinduque11/umbral-precipitacion-ideam.git
cd umbral-precipitacion-ideam
bash orchestration/airflow_wsl/instalar.sh
```
`instalar.sh` instala **uv** (un gestor de entornos de Python) y con él crea dos entornos con **Python 3.12**:
`.venv` para el proyecto (dbt, DuckDB...) y `~/airflow-venv` para Airflow. Van separados para que sus dependencias no
choquen. Se usa Python 3.12 aunque Ubuntu traiga otra versión, porque Airflow 3.1 no funciona con Python 3.14; uv la
descarga solo si hace falta. Al final imprime la versión de Python y la de Airflow (3.1.8).

Si antes corriste una versión vieja de `instalar.sh` y falló con `No matching distribution found for apache-airflow==3.1.8`,
actualiza el repo (`git pull`) y vuelve a correrlo: recrea los dos entornos desde cero.

> Clona el repo en la carpeta de Linux (`~`), **no** en `/mnt/c/...`. Ahí es mucho más rápido, y el `.venv` de
> Windows no sirve en Linux.

Copia los datos crudos que ya tienes en Windows, así la extracción no descarga nada. Cambia `<TU_USUARIO>` por tu usuario de Windows:
```bash
cp -r /mnt/c/Users/<TU_USUARIO>/Documents/umbral-precipitacion-ideam/data/raw/* data/raw/
ls data/raw | head      # deben aparecer carpetas estacion=...
```
Si te saltas este paso, la tarea `extraer_socrata` descarga todo de la API (unos 17 minutos).

### 12.3 Iniciar Airflow (cada vez que lo vayas a usar)
```bash
cd ~/umbral-precipitacion-ideam
bash orchestration/airflow_wsl/iniciar.sh
```
Deja esa terminal abierta: ahí corren el scheduler, la API y la interfaz web. Espera hasta ver la línea
`standalone | Airflow is ready` (cerca de 1 minuto). Para detener Airflow, presiona `Ctrl+C` en esa terminal.

### 12.4 Usar la interfaz web
1. En el navegador de Windows abre **http://localhost:8080**. No pide usuario ni contraseña, porque es un modo demo local.
2. Menú izquierdo → **Dags**. Aparece `ideam_umbral_precipitacion`, con las etiquetas `ideam, socrata, dbt, calidad`.
   ![Lista de DAGs](img/airflow_01_lista.png)
3. **Activa el DAG** con el interruptor de la fila (a la derecha). Un DAG nuevo arranca pausado, y uno pausado no corre.
4. Haz clic en **▷ (Trigger Dag)** → deja **Single Run** → botón **Trigger**.
   ![Disparar el DAG](img/airflow_02_trigger.png)
5. Haz clic en el nombre del DAG para ver la **grilla**. Cada columna es una ejecución y cada fila una tarea:
   `extraer_socrata → dbt_build → validar_calidad → consultas_y_reporte`. Los cuadros cambian de gris
   (en cola) a verde claro (corriendo) y a **verde (success)**. El ícono junto a la grilla muestra la vista de **grafo**,
   con las flechas de dependencia: muy útil para explicar el flujo en la presentación.
6. **Logs de cada tarea:** haz clic en el cuadro de una tarea → pestaña **Logs**. Allí ves el comando que corrió y toda su salida:
   - `extraer_socrata`: bloques en caché o descargados, y `listo: N filas, 0 bloques con error`.
   - `dbt_build`: cada modelo y prueba, y al final `Done. PASS=55 WARN=1 ERROR=0`.
   - `validar_calidad`: la tabla de las 12 comprobaciones.
   - `consultas_y_reporte`: las 7 consultas y `tablero escrito en reports/tablero_umbral.html`.
   ![Logs de una tarea](img/airflow_03_logs.png)
7. Para volver a correrlo, pulsa de nuevo **Trigger**. Para repetir solo una tarea, selecciónala y usa **Clear Task Instance**.

El resultado queda en la carpeta de Linux. Para abrir el tablero generado desde Windows, escribe en el Explorador de archivos:
`\\wsl$\Ubuntu\home\<usuario_linux>\umbral-precipitacion-ideam\reports\tablero_umbral.html`

**Notas sobre el DAG** (`orchestration/dags/ideam_umbral_dag.py`):
- Se dispara **manualmente** (`schedule=None`); en operación sería `@monthly`.
- `max_active_runs=1`: nunca corren dos ejecuciones a la vez, porque DuckDB admite un solo escritor.
- Cada tarea reintenta hasta 2 veces, con 5 minutos de espera.
- Si una tarea falla, las siguientes no corren. Por ejemplo, si la calidad falla, no se genera el tablero con datos malos.

**Por si WSL falla el día de la presentación:** el repo trae evidencia de una ejecución exitosa en
`orchestration/evidencia/airflow_ui/` (el log de cada tarea) y en `orchestration/evidencia/airflow_dags_test.log`.
Desde Windows, `python run_pipeline.py` corre las mismas 4 etapas.

**Alternativa por línea de comandos** (sin interfaz web; ejecuta el DAG una vez y muestra el resultado de cada tarea):
```bash
export AIRFLOW_HOME=~/airflow AIRFLOW__CORE__DAGS_FOLDER=$PWD/orchestration/dags AIRFLOW__CORE__LOAD_EXAMPLES=False PROYECTO_UMBRAL_HOME=$PWD
~/airflow-venv/bin/airflow db migrate
~/airflow-venv/bin/airflow dags test ideam_umbral_precipitacion
```

## Problemas comunes

| Síntoma | Solución |
|---|---|
| `py` no se reconoce | Reinstala Python marcando "Add to PATH", o usa `python` en lugar de `py`. |
| La ejecución de scripts está deshabilitada | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `dbt` no se reconoce | No activaste el entorno: `.\.venv\Scripts\Activate.ps1` |
| `Could not set lock on file ... umbral.duckdb` | Cierra el notebook u otro Python que tenga la base abierta. |
| `No files found that match the pattern ... estacion=*` | Faltan los datos crudos: paso 3 o paso 5. |
| La API da timeout o 503 | Es normal a ratos. Vuelve a correr el comando: solo baja los bloques que faltan. |
| Caracteres raros (Ã±) en la consola | Ejecuta `chcp 65001` antes de correr los scripts. |
| `No matching distribution found for apache-airflow==3.1.8` | Tu Python es 3.14. Haz `git pull` y vuelve a correr `instalar.sh`, que ya usa Python 3.12 con uv. |
| `uv: command not found` al reintentar | Abre una terminal nueva o ejecuta `export PATH="$HOME/.local/bin:$PATH"`. |
| http://localhost:8080 no abre | Espera a `Airflow is ready`. Si el puerto está ocupado: `AIRFLOW_PORT=8081 bash orchestration/airflow_wsl/iniciar.sh` y abre :8081. |
| El DAG no aparece en Airflow | Espera unos 30 s y recarga la página. Revisa errores en Browse → Dag Import Errors. |
| Una tarea queda en rojo (failed) | Abre su pestaña Logs: el error aparece al final. Corrígelo y usa Clear Task Instance. |
