-- Insumo para la decisión: ¿cuántos registros (y cuánta lluvia) quedarían marcados como "dudosos"
-- con distintos umbrales? Muestra el costo de bajar el umbral (falsos positivos sobre lluvia real).
with umbrales as (select unnest([1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0]) as umbral),
lluvia as (select intensidad_mm_min, valor_mm, estacion_key from fct_precipitacion where hubo_lluvia)
select u.umbral,
       count(l.intensidad_mm_min)                        as registros_marcados,
       count(distinct l.estacion_key)                    as estaciones_afectadas,
       round(coalesce(sum(l.valor_mm), 0), 1)            as lluvia_marcada_mm,
       round(100.0 * count(l.intensidad_mm_min) / (select count(*) from lluvia), 4) as pct_intervalos_lluvia
from umbrales u
left join lluvia l on l.intensidad_mm_min > u.umbral
group by u.umbral
order by u.umbral;
