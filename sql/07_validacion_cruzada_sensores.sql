-- Validación cruzada: en las estaciones con dos sensores (0240 cada 10 min y 0257 GPRS cada 2 min),
-- ¿el sensor vecino también registró lluvia cuando uno de ellos marcó una intensidad > 3 mm/min?
-- Si el otro sensor marca 0 mm en ±30 min, el registro extremo es casi con certeza un error.
with extremos as (
    select estacion_key, sensor_key, fecha_observacion, valor_mm, intensidad_mm_min
    from fct_precipitacion
    where intensidad_mm_min > 3
      and estacion_key in (select estacion_key from fct_precipitacion
                           group by 1 having count(distinct sensor_key) = 2)
),
cruce as (
    select e.*,
           (select coalesce(sum(o.valor_mm), 0) from fct_precipitacion o
             where o.estacion_key = e.estacion_key and o.sensor_key <> e.sensor_key
               and o.fecha_observacion between e.fecha_observacion - interval 30 minutes
                                           and e.fecha_observacion + interval 30 minutes) as mm_otro_sensor_30min
    from extremos e
)
select c.*, d.nombre_estacion,
       hour(c.fecha_observacion) as hora,
       case when mm_otro_sensor_30min = 0 then 'sin respaldo (probable error)'
            else 'con respaldo del otro sensor' end as veredicto,
       c.intensidad_mm_min > 6 as supera_umbral_siata
from cruce c join dim_estacion d using (estacion_key)
order by c.intensidad_mm_min desc;
