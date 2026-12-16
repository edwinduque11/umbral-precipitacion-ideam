-- PREGUNTA SQL 2: Los registros más intensos, ¿son picos aislados (sin lluvia antes ni después,
-- típico de un error del sensor o de transmisión) o están dentro de tormentas reales?
-- Funciones ventana: LAG/LEAD y acumulados móviles de 30 y 60 minutos.
with serie as (
    select
        estacion_key, sensor_key, fecha_observacion, valor_mm, intensidad_mm_min,
        lag(valor_mm)  over w as valor_anterior,
        lead(valor_mm) over w as valor_siguiente,
        sum(valor_mm) over (partition by estacion_key, sensor_key order by fecha_observacion
                            range between interval 30 minutes preceding and current row) as acum_30min,
        sum(valor_mm) over (partition by estacion_key, sensor_key order by fecha_observacion
                            range between interval 60 minutes preceding and current row) as acum_60min
    from fct_precipitacion
    window w as (partition by estacion_key, sensor_key order by fecha_observacion)
),
top as (               -- registros con intensidad >= 1 mm/min (cola extrema de la distribución)
    select *,
           case when coalesce(valor_anterior, 0) = 0 and coalesce(valor_siguiente, 0) = 0
                then 'pico aislado' else 'dentro de tormenta' end as tipo_evento
    from serie
    where intensidad_mm_min >= 1
)
select t.tipo_evento,
       count(*)                                  as n_registros,
       round(max(t.intensidad_mm_min), 3)        as max_intensidad,
       round(avg(t.acum_60min), 1)               as acum_60min_promedio,
       count(*) filter (where e.es_valle_aburra) as n_en_valle
from top t join dim_estacion e using (estacion_key)
group by 1
order by 1;
