-- Reconciliación de indicadores antes y después de unir el hecho con las tres dimensiones.
-- Si la relación es N:1 correcta, filas, lluvia total y registros sobre el umbral no cambian.
with antes as (
    select count(*) as filas,
           round(sum(valor_mm), 2) as lluvia_total_mm,
           count(*) filter (where supera_umbral_siata) as n_supera_umbral
    from fct_precipitacion
),
despues as (
    select count(*) as filas,
           round(sum(f.valor_mm), 2) as lluvia_total_mm,
           count(*) filter (where f.supera_umbral_siata) as n_supera_umbral
    from fct_precipitacion f
    join dim_estacion e on e.estacion_key = f.estacion_key
    join dim_sensor   s on s.sensor_key   = f.sensor_key
    join dim_tiempo   t on t.fecha_key    = f.fecha_key
)
select 'antes del join' as etapa, * from antes
union all
select 'después del join', * from despues;
