-- Mart de decisión. GRANO: una fila por estación + sensor.
-- Resume la distribución de intensidades y cuántos registros superarían cada umbral.
select
    f.estacion_key,
    e.nombre_estacion,
    e.municipio,
    e.es_valle_aburra,
    f.sensor_key,
    count(*)                                                    as n_observaciones,
    count(*) filter (where f.hubo_lluvia)                       as n_con_lluvia,
    min(f.fecha_observacion)                                    as primera_obs,
    max(f.fecha_observacion)                                    as ultima_obs,
    round(sum(f.valor_mm), 1)                                   as lluvia_total_mm,
    max(f.valor_mm)                                             as max_valor_intervalo_mm,
    round(max(f.intensidad_mm_min), 3)                          as max_intensidad_mm_min,
    round(quantile_cont(f.intensidad_mm_min, 0.99)  filter (where f.hubo_lluvia), 3) as p99_lluvia_mm_min,
    round(quantile_cont(f.intensidad_mm_min, 0.999) filter (where f.hubo_lluvia), 3) as p999_lluvia_mm_min,
    {%- for u in var('umbrales_alternativos') %}
    count(*) filter (where f.intensidad_mm_min > {{ u }}) as n_supera_{{ (u | int) }}_mm_min,
    {%- endfor %}
    round(100.0 * count(*) filter (where f.supera_umbral_siata) / count(*), 4) as pct_supera_umbral_siata
from {{ ref('fct_precipitacion') }} f
join {{ ref('dim_estacion') }} e on e.estacion_key = f.estacion_key
group by all
