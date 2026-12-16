# Ficha de inicio (actualizada con la verificación de datos, 16-dic-2026)

**Integrantes:** Ana María Gutiérrez, José Luis Quintero y Edwin Duque.

**Problema y decisión:** El SIATA marca como dudoso todo registro de precipitación por encima de 6 mm/min, porque supone
que esa intensidad es físicamente imposible en Colombia. Evaluamos con observaciones del IDEAM qué intensidades se
observan realmente y qué registros superan el umbral. *Decisión:* mantener el umbral de 6 mm/min, ajustarlo o regionalizarlo.

**Fuente/API y licencia:** Dataset "Precipitación" del IDEAM en datos.gov.co (id `s54a-sgyg`), API Socrata (SoQL).
Paginación `$limit/$offset` por estación y mes (las consultas grandes hacen timeout), token opcional en variable de
entorno, copia local reproducible. Licencia CC BY-SA 4.0. Alcance: Antioquia (67 estaciones, 2024-01 a 2026-11), con foco
en el Valle de Aburrá (Santa Elena, Aeropuerto Olaya Herrera, Metromedellín, La Salada). Apoyo: récord de 1 minuto de la OMM.

**Qué representa una fila:** una observación de precipitación (mm acumulados) de un sensor en una estación, en una
fecha y hora. Sensor 0240 cada 10 min; 0257 (GPRS) cada 2 min. Clave: estación + sensor + fecha de observación.

**Dos dimensiones:** `dim_estacion` (código, nombre, municipio, zona hidrográfica, coordenadas, marca de Valle de Aburrá)
y `dim_tiempo` (fecha, mes, año, temporada). Tercera: `dim_sensor` (código, descripción, intervalo nominal).

**Pregunta SQL 1 y 2:**
1. ¿Cuál es la distribución de intensidades (mm/min) por estación (p99, p99,9, máximo) y cuántos registros superan 6 mm/min? CTE + `rank()`.
2. ¿Los registros que pasan el umbral son picos aislados (probable error) o están dentro de tormentas? `LAG`/`LEAD` y acumulados móviles de 30 y 60 min.

**Indicadores y visualizaciones:** intensidad máxima por estación con la línea de 6 mm/min; curva de excedencia;
sensibilidad del umbral (registros marcados con 1 a 6 mm/min); mapa de estaciones; tabla de picos aislados vs. tormentas
y validación cruzada entre sensores.

**Indicador de calidad y riesgo:** completitud por serie, bloques con error en la ingesta, negativos, duplicados
(exactos y desplazados), unidad única, intervalos irregulares, última observación. Riesgos: pocas estaciones en el valle,
datos ya filtrados por el IDEAM (tope aparente de 30 mm por registro), API inestable (mitigado con reintentos y copia local).

**Reparto de tareas:** Edwin: ingesta y DAG. Ana María: modelo dbt y pruebas. José Luis: SQL, notebook y tablero.
Los tres: calidad, README y sustentación.

**Qué podremos demostrar en clase 10:** el DAG de extracción a validación (`airflow dags test`), `dbt build` con 46
pruebas en verde, las dos consultas con el total reconciliado antes y después de unir, y el tablero con la recomendación
(mantener 6 mm/min con nuevo argumento + regla de picos aislados > 3 mm/min) y sus limitaciones.
