-- Grano: una fila por estación. El catálogo trae una fila por estación+sensor y a veces
-- variantes del nombre (tildes); se queda la variante con más registros.
with cat as (
    select
        trim(codigoestacion)                               as codigo_estacion,
        trim(regexp_replace(nombreestacion, '\s*\[[0-9]+\]\s*$', '')) as nombre_estacion,
        departamento,
        municipio,
        zonahidrografica                                   as zona_hidrografica,
        cast(latitud as double)                            as latitud,
        cast(longitud as double)                           as longitud,
        cast(n as bigint)                                  as n_registros_catalogo
    from {{ source('ideam', 'catalogo_estaciones') }}
),
ranked as (
    select *, row_number() over (partition by codigo_estacion order by n_registros_catalogo desc) as rn
    from cat
)
select
    codigo_estacion,
    nombre_estacion,
    departamento,
    municipio,
    zona_hidrografica,
    latitud,
    longitud,
    municipio in (
        {%- for m in var('municipios_valle_aburra') %}'{{ m }}'{{ ',' if not loop.last }}{% endfor -%}
    ) as es_valle_aburra
from ranked
where rn = 1
