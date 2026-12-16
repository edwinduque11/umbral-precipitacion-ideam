-- PREGUNTA SQL 1: ¿Qué intensidades (mm/min) se observan realmente por estación y cuántos registros
-- superan el umbral SIATA de 6 mm/min? Ranking de estaciones por intensidad máxima (función ventana).
with lluvia as (                      -- CTE: solo intervalos con lluvia, unidos a la dimensión
    select f.estacion_key, e.nombre_estacion, e.municipio, e.es_valle_aburra, f.sensor_key,
           f.intensidad_mm_min, f.valor_mm, f.fecha_observacion
    from fct_precipitacion f
    join dim_estacion e using (estacion_key)
    where f.hubo_lluvia
),
resumen as (
    select estacion_key, nombre_estacion, municipio, es_valle_aburra, sensor_key,
           count(*)                                         as n_intervalos_lluvia,
           round(quantile_cont(intensidad_mm_min, 0.50), 3) as p50,
           round(quantile_cont(intensidad_mm_min, 0.99), 3) as p99,
           round(quantile_cont(intensidad_mm_min, 0.999), 3) as p999,
           round(max(intensidad_mm_min), 3)                 as maximo,
           arg_max(fecha_observacion, intensidad_mm_min)    as fecha_maximo,
           count(*) filter (where intensidad_mm_min > 6)    as n_supera_6
    from lluvia
    group by all
)
select *,
       rank() over (order by maximo desc)                                  as rank_antioquia,
       rank() over (partition by es_valle_aburra order by maximo desc)    as rank_en_grupo,
       round(maximo / 6.0 * 100, 1)                                        as pct_del_umbral
from resumen
order by maximo desc;
