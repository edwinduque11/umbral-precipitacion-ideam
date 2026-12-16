-- Hecho principal.
-- GRANO: una fila por observación = estación + sensor + fecha/hora de observación.
-- Claves: id_observacion (PK), estacion_key -> dim_estacion, sensor_key -> dim_sensor, fecha_key -> dim_tiempo.
select
    id_observacion,
    codigo_estacion                                     as estacion_key,
    codigo_sensor                                       as sensor_key,
    cast(strftime(fecha_observacion, '%Y%m%d') as integer) as fecha_key,
    fecha_observacion,
    hour(fecha_observacion)                             as hora,
    valor_mm,
    minutos_desde_anterior,
    intervalo_efectivo_min,
    intensidad_mm_min,
    intensidad_mm_min > {{ var('umbral_siata_mm_min') }} as supera_umbral_siata,
    valor_mm > 0                                        as hubo_lluvia
from {{ ref('int_precipitacion_intensidad') }}
