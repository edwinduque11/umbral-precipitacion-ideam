-- Dimensión de estaciones. Clave: estacion_key (= código IDEAM).
select
    codigo_estacion as estacion_key,
    nombre_estacion,
    municipio,
    departamento,
    zona_hidrografica,
    latitud,
    longitud,
    es_valle_aburra
from {{ ref('stg_ideam__estaciones') }}
