-- Oportunidad: ninguna observación en el futuro respecto a la fecha de ejecución.
{{ config(severity = 'error') }}
select * from {{ ref('fct_precipitacion') }}
where fecha_observacion > now() + interval 1 day
