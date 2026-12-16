-- Reconciliación en dos pasos:
-- (1) staging = hecho + duplicados desplazados descartados (no se pierde ninguna fila sin explicación);
-- (2) el hecho no gana ni pierde filas ni lluvia al unir con las tres dimensiones.
with s as (select count(*) n from {{ ref('stg_ideam__precipitacion') }}),
     d as (select count(*) n from {{ ref('int_precipitacion_depurada') }} where es_duplicado_desplazado),
     f as (select count(*) n, round(sum(valor_mm), 3) mm from {{ ref('fct_precipitacion') }}),
     j as (select count(*) n, round(sum(valor_mm), 3) mm
           from {{ ref('fct_precipitacion') }} x
           join {{ ref('dim_estacion') }} using (estacion_key)
           join {{ ref('dim_sensor') }} using (sensor_key)
           join {{ ref('dim_tiempo') }} using (fecha_key))
select s.n as staging, d.n as descartados, f.n as hecho, j.n as hecho_unido, f.mm, j.mm as mm_unido
from s, d, f, j
where s.n <> f.n + d.n or f.n <> j.n or f.mm <> j.mm
