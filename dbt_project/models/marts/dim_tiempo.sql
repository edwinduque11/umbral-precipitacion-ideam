-- Dimensión de tiempo a grano día. Clave: fecha_key (YYYYMMDD).
-- Temporadas del Valle de Aburrá (régimen bimodal): lluvias mar-may y sep-nov.
with limites as (
    select cast(min(fecha_observacion) as date) as d0, cast(max(fecha_observacion) as date) as d1
    from {{ ref('stg_ideam__precipitacion') }}
),
dias as (
    select cast(unnest(generate_series(d0, d1, interval 1 day)) as date) as fecha from limites
)
select
    cast(strftime(fecha, '%Y%m%d') as integer) as fecha_key,
    fecha,
    year(fecha)                                as anio,
    month(fecha)                               as mes,
    strftime(fecha, '%Y-%m')                   as anio_mes,
    quarter(fecha)                             as trimestre,
    dayofweek(fecha)                           as dia_semana,
    case when month(fecha) in (3, 4, 5, 9, 10, 11) then 'Lluvias' else 'Seca/transición' end as temporada
from dias
