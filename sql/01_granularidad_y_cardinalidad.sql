-- Verifica el grano del hecho (una fila por estación+sensor+fecha) y la cardinalidad de las uniones.
select
    'fct_precipitacion'                                   as tabla,
    count(*)                                              as filas,
    count(distinct (estacion_key, sensor_key, fecha_observacion)) as combinaciones_grano,
    count(*) = count(distinct (estacion_key, sensor_key, fecha_observacion)) as grano_ok
from fct_precipitacion
union all
select 'dim_estacion', count(*), count(distinct estacion_key), count(*) = count(distinct estacion_key) from dim_estacion
union all
select 'dim_sensor',   count(*), count(distinct sensor_key),   count(*) = count(distinct sensor_key)   from dim_sensor
union all
select 'dim_tiempo',   count(*), count(distinct fecha_key),    count(*) = count(distinct fecha_key)    from dim_tiempo;
