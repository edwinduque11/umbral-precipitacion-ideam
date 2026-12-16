-- Elimina "duplicados desplazados": el mismo acumulado reportado dos veces con 1 minuto de diferencia
-- (p. ej. 05:19 y 05:20 con el mismo valor). Se detectó en el análisis exploratorio (El Bagre, nov 2026).
-- Regla: para el sensor de 10 min (0240), un registro cuyo intervalo con el anterior es menor al nominal
-- y cuyo valor es idéntico al anterior se considera duplicado y se descarta.
with base as (
    select
        p.*,
        s.intervalo_nominal_min,
        lag(p.valor_mm) over w          as valor_anterior,
        datediff('minute', lag(p.fecha_observacion) over w, p.fecha_observacion) as minutos_desde_anterior_crudo
    from {{ ref('stg_ideam__precipitacion') }} p
    left join {{ ref('stg_ideam__sensores') }} s using (codigo_sensor)
    window w as (partition by p.codigo_estacion, p.codigo_sensor order by p.fecha_observacion)
)
select
    *,
    coalesce(codigo_sensor = '0240'
             and minutos_desde_anterior_crudo < intervalo_nominal_min
             and valor_mm = valor_anterior, false) as es_duplicado_desplazado
from base
