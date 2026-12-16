-- Grano: una fila por código de sensor.
select distinct
    trim(codigosensor) as codigo_sensor,
    case trim(codigosensor)
        when '0240' then 'Pluviómetro automático (transmisión satelital, ~10 min)'
        when '0257' then 'Pluviómetro automático (transmisión GPRS, ~2 min)'
        else descripcionsensor
    end as descripcion_sensor,
    case trim(codigosensor) when '0240' then 10 when '0257' then 2 end as intervalo_nominal_min,
    unidadmedida as unidad_medida
from {{ source('ideam', 'catalogo_estaciones') }}
