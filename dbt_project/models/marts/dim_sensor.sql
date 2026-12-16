-- Dimensión de sensores. Clave: sensor_key (= código de sensor IDEAM).
select
    codigo_sensor as sensor_key,
    descripcion_sensor,
    intervalo_nominal_min,
    unidad_medida
from {{ ref('stg_ideam__sensores') }}
