# Resultados de calidad

Ejecutado: 2026-12-17T01:00:24+00:00

| Dimensión | Comprobación | Valor | Criterio | Resultado |
|---|---|---|---|---|
| Completitud | Mediana de completitud por estación+sensor | 0.805 | >= 0.80 | OK |
| Completitud | Bloques estación-mes con error en la extracción | 0 | = 0 | OK |
| Exactitud | Valores negativos | 0 | = 0 | OK |
| Exactitud | Registros con intensidad > 6 mm/min | 16 | informativo | OK |
| Exactitud | Máximo mm en un solo registro | 30.0 | informativo (<= 30 sugiere tope del control IDEAM) | OK |
| Consistencia | Duplicados exactos en la API eliminados en staging | 936931 | informativo | OK |
| Consistencia | Duplicados con valores distintos (conflicto) | 0 | = 0 | OK |
| Consistencia | Duplicados desplazados 1 min (mismo valor) descartados | 90 | informativo | OK |
| Consistencia | Unidad de medida única | mm | solo 'mm' | OK |
| Consistencia | % de intervalos distintos al nominal | 0.43 | < 20 % | OK |
| Oportunidad | Última observación cargada | 2026-11-30 23:58:00 | dentro del último mes pedido (2026-11) | OK |
| Pruebas dbt | Pruebas dbt en verde | 46/46 | todas pass/warn | OK |

## Detalle

- **Mediana de completitud por estación+sensor**: 33 de 69 series bajo 0.80: 0027027060-0240 (0.75), 0011110110-0240 (0.73), 0026187040-0240 (0.67), 0027030140-0240 (0.59), 2620500210-0240 (0.77), 0027037020-0240 (0.76), 0011110010-0240 (0.64), 0023087150-0240 (0.77), 0012015060-0240 (0.65), 0027025030-0240 (0.70), 0026207030-0240 (0.71), 0026255030-0240 (0.76), 0026175040-0240 (0.78), 0023087230-0240 (0.11), 0026207080-0240 (0.57), 0023087210-0240 (0.53), 0026180180-0240 (0.62), 0023057140-0240 (0.80), 2621500070-0240 (0.60), 0026217010-0240 (0.61), 0026225060-0240 (0.80), 0023087160-0240 (0.40), 2308500071-0240 (0.56), 0012025040-0240 (0.65), 0023105030-0240 (0.21), 0023050420-0240 (0.66), 0026185020-0240 (0.44), 0026237100-0240 (0.71), 0012015100-0240 (0.65), 2619700161-0240 (0.64), 0025021480-0240 (0.51), 0023087190-0240 (0.49), 0026185050-0240 (0.79)
- **Máximo mm en un solo registro**: Ningún registro supera ~30 mm: el IDEAM declara que corrige o elimina valores en su control básico.
- **Duplicados exactos en la API eliminados en staging**: crudo=7475594, staging=6538663 (12.5 % del crudo)
- **Última observación cargada**: extracción 2026-12-16 00:24 UTC
