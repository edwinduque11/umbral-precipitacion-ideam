-- Los 20 intervalos más intensos del periodo, con contexto (anterior, siguiente, acumulado 60 min).
with serie as (
    select f.*, e.nombre_estacion, e.municipio, e.es_valle_aburra,
           lag(valor_mm)  over w as valor_anterior,
           lead(valor_mm) over w as valor_siguiente,
           sum(valor_mm) over (partition by f.estacion_key, f.sensor_key order by fecha_observacion
                               range between interval 60 minutes preceding and current row) as acum_60min
    from fct_precipitacion f join dim_estacion e using (estacion_key)
    window w as (partition by f.estacion_key, f.sensor_key order by fecha_observacion)
)
select nombre_estacion, municipio, es_valle_aburra, sensor_key, fecha_observacion,
       valor_mm, intervalo_efectivo_min, round(intensidad_mm_min, 3) as intensidad_mm_min,
       valor_anterior, valor_siguiente, round(acum_60min, 1) as acum_60min
from serie
qualify row_number() over (order by intensidad_mm_min desc) <= 20
order by intensidad_mm_min desc;
