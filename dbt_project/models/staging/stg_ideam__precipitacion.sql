{{ config(materialized="table") }}
-- Grano: una fila por estación + sensor + fecha de observación (se eliminan duplicados exactos de la API).
with fuente as (
    select
        trim(codigoestacion)                         as codigo_estacion,
        trim(codigosensor)                           as codigo_sensor,
        cast(fechaobservacion as timestamp)          as fecha_observacion,
        try_cast(valorobservado as double)           as valor_mm,
        regexp_extract(filename, '([0-9]{4}-[0-9]{2})\.csv$', 1) as lote_mes
    from {{ source('ideam', 'precipitacion_raw') }}
),

numerado as (
    select
        *,
        row_number() over (
            partition by codigo_estacion, codigo_sensor, fecha_observacion
            order by valor_mm desc nulls last
        ) as n_dup
    from fuente
)

select
    codigo_estacion || '-' || codigo_sensor || '-' || strftime(fecha_observacion, '%Y%m%d%H%M') as id_observacion,
    codigo_estacion,
    codigo_sensor,
    fecha_observacion,
    valor_mm,
    lote_mes
from numerado
where n_dup = 1
