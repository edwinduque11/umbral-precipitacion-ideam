-- Completitud: alerta (warn) si alguna estación+sensor tiene < 80 % de los registros esperados
-- según su intervalo nominal, entre su primera y última observación.
{{ config(severity = 'warn') }}
select
    f.estacion_key, f.sensor_key,
    count(*) as n,
    datediff('minute', min(fecha_observacion), max(fecha_observacion)) / any_value(s.intervalo_nominal_min) as esperados,
    round(count(*) / nullif(datediff('minute', min(fecha_observacion), max(fecha_observacion)) / any_value(s.intervalo_nominal_min), 0), 3) as completitud
from {{ ref('fct_precipitacion') }} f
join {{ ref('dim_sensor') }} s using (sensor_key)
group by 1, 2
having completitud < 0.8
