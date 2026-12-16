-- Intensidad (mm/min) de cada observación válida.
-- Regla del intervalo efectivo: nunca se divide por menos que el periodo nominal de acumulación del
-- sensor (10 min el 0240, 2 min el 0257), porque un intervalo más corto suele ser un reporte fuera de
-- horario y no una acumulación más corta. Si hay un hueco (dato faltante) mayor a 2 veces el nominal,
-- se usa el nominal, porque no se sabe en cuánto tiempo cayó el acumulado.
with validos as (
    select codigo_estacion, codigo_sensor, id_observacion, fecha_observacion, valor_mm,
           lote_mes, intervalo_nominal_min
    from {{ ref('int_precipitacion_depurada') }}
    where not es_duplicado_desplazado
),
con_intervalo as (
    select
        *,
        datediff('minute',
                 lag(fecha_observacion) over (partition by codigo_estacion, codigo_sensor
                                              order by fecha_observacion),
                 fecha_observacion) as minutos_desde_anterior
    from validos
)
select
    *,
    case
        when minutos_desde_anterior between intervalo_nominal_min and 2 * intervalo_nominal_min
            then minutos_desde_anterior
        else intervalo_nominal_min
    end as intervalo_efectivo_min,
    valor_mm / case
        when minutos_desde_anterior between intervalo_nominal_min and 2 * intervalo_nominal_min
            then minutos_desde_anterior
        else intervalo_nominal_min
    end as intensidad_mm_min
from con_intervalo
