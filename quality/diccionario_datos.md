# Diccionario de datos y reglas de calidad

## Fuente

| Campo | Valor |
|---|---|
| Dataset | Precipitación, IDEAM |
| Portal / API | datos.gov.co, Socrata SODA 2.x, id `s54a-sgyg` (`https://www.datos.gov.co/resource/s54a-sgyg.csv`) |
| Licencia | CC BY-SA 4.0 (citar al IDEAM y compartir derivados con la misma licencia) |
| Alcance extraído | Departamento de Antioquia, 67 estaciones / 70 sensores activos en nov. 2026, de 2024-01 a 2026-11 |
| Fecha de extracción | ver `data/raw/manifiesto_extraccion.json` (`fecha_extraccion_utc`) |
| Advertencia de la fuente | "Datos crudos instantáneos... no han sido validados por el IDEAM", con control de calidad básico OMM (valores corregidos o eliminados) |

## Columnas de la fuente (API)

| Columna | Tipo | Descripción |
|---|---|---|
| codigoestacion | texto | Código de la estación en el catálogo IDEAM (10 dígitos) |
| codigosensor | texto | `0240` pluviómetro con transmisión satelital (~10 min), `0257` pluviómetro con transmisión GPRS (~2 min) |
| fechaobservacion | fecha-hora | Fin del intervalo de acumulación |
| valorobservado | número | Precipitación acumulada en el intervalo (mm) |
| nombreestacion, departamento, municipio, zonahidrografica, latitud, longitud | texto/número | Atributos de la estación (solo se usan en el catálogo) |
| descripcionsensor, unidadmedida | texto | Descripción del sensor y unidad (`mm`) |

## Modelo (dbt, DuckDB)

| Tabla | Grano | Clave | Columnas principales |
|---|---|---|---|
| `stg_ideam__precipitacion` | estación + sensor + fecha | `id_observacion` | codigo_estacion, codigo_sensor, fecha_observacion, valor_mm, lote_mes |
| `int_precipitacion_depurada` | igual | `id_observacion` | + `es_duplicado_desplazado` |
| `int_precipitacion_intensidad` | igual (solo válidos) | `id_observacion` | + minutos_desde_anterior, intervalo_efectivo_min, intensidad_mm_min |
| `fct_precipitacion` | **una observación = estación + sensor + fecha/hora** | `id_observacion` (PK); FK `estacion_key`, `sensor_key`, `fecha_key` | valor_mm, intensidad_mm_min, supera_umbral_siata, hubo_lluvia, hora |
| `dim_estacion` | estación | `estacion_key` | nombre, municipio, departamento, zona hidrográfica, lat/lon, es_valle_aburra |
| `dim_sensor` | sensor | `sensor_key` | descripción, intervalo_nominal_min (10 / 2), unidad |
| `dim_tiempo` | día | `fecha_key` (YYYYMMDD) | fecha, año, mes, trimestre, día de la semana, temporada (lluvias mar-may y sep-nov) |
| `mart_intensidad_estacion` | estación + sensor | (estacion_key, sensor_key) | percentiles 99 y 99,9, máximo, conteos sobre 1 a 6 mm/min |

**Intensidad.** `intensidad_mm_min = valor_mm / intervalo_efectivo_min`. El intervalo efectivo es el real si está entre
1 y 2 veces el nominal del sensor; si es menor (reporte fuera de horario) o mayor (hueco), se usa el nominal. Nunca se
divide por menos que el periodo de acumulación, para no inflar intensidades.

## Reglas de calidad

| Dimensión | Regla | Dónde se comprueba | Tipo |
|---|---|---|---|
| Completitud | Ningún bloque estación-mes con error en la extracción | `quality/run_quality_checks.py` (manifiesto) | bloqueante |
| Completitud | Mediana de completitud por serie >= 80 % (registros / esperados según intervalo nominal) | script de calidad + test dbt `assert_completitud_por_estacion` | bloqueante / alerta por serie |
| Completitud | Claves y valores no nulos | tests dbt `not_null` | bloqueante |
| Exactitud | Sin valores negativos | test dbt `rango_valido` + script | bloqueante |
| Exactitud | Coordenadas dentro de Colombia | test dbt `rango_valido` en dim_estacion | bloqueante |
| Exactitud | Registros > 6 mm/min y máximo por registro | script (informativo, es la pregunta del proyecto) | informativo |
| Consistencia | Grano único (sin duplicados) en staging, hecho y dimensiones | tests dbt `unique`, `unique_combination` | bloqueante |
| Consistencia | Duplicados de la API con valores distintos = 0 | script | bloqueante |
| Consistencia | Integridad referencial hecho -> dimensiones | tests dbt `relationships` | bloqueante |
| Consistencia | Reconciliación staging = hecho + descartados, y hecho = hecho unido (filas y mm) | test dbt `assert_reconciliacion_staging_hecho` + `sql/02` | bloqueante |
| Consistencia | Unidad única `mm`, sensores solo `0240`/`0257` | script + test `accepted_values` | bloqueante |
| Oportunidad | Sin observaciones en el futuro; última observación dentro del último mes pedido | test dbt `assert_oportunidad_ultimo_dato` + script | bloqueante / alerta |

## Acceso y privacidad

- Datos abiertos, sin datos personales. La licencia CC BY-SA 4.0 exige atribución al IDEAM y compartir derivados igual.
- El token de aplicación de Socrata es opcional y se lee de `SOCRATA_APP_TOKEN`; no se guarda en el repositorio (`.env` está en `.gitignore`).
- No se usan datos internos del SIATA. Si se incorporan después, requieren autorización y no se publican en el repositorio.
