"""
Comprobaciones automatizadas de calidad sobre el almacén DuckDB (después de dbt build).
Escribe quality/resultados_calidad.json y quality/resultados_calidad.md.
Sale con código 1 si falla alguna comprobación bloqueante (el DAG se detiene).
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "warehouse" / "umbral.duckdb"
RAW = ROOT / "data" / "raw"


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    con = duckdb.connect(str(DB), read_only=True)
    manif = json.loads((RAW / "manifiesto_extraccion.json").read_text(encoding="utf-8"))
    extraccion = datetime.fromisoformat(manif["fecha_extraccion_utc"])
    q = lambda s: con.execute(s).fetchall()[0]  # noqa: E731

    res = []

    def add(dim, nombre, valor, umbral, ok, bloqueante, detalle=""):
        res.append(dict(dimension=dim, comprobacion=nombre, valor=valor, criterio=umbral,
                        resultado="OK" if ok else ("FALLA" if bloqueante else "ALERTA"),
                        bloqueante=bloqueante, detalle=detalle))

    # 1. Completitud: registros recibidos vs esperados por estación+sensor
    comp = con.sql("""
        select f.estacion_key, f.sensor_key, count(*) n,
               count(*) / (datediff('minute', min(fecha_observacion), max(fecha_observacion))
                           / any_value(s.intervalo_nominal_min) + 1) as completitud
        from fct_precipitacion f join dim_sensor s using (sensor_key) group by 1, 2""").df()
    med = float(comp.completitud.median())
    bajas = comp[comp.completitud < 0.8]
    add("Completitud", "Mediana de completitud por estación+sensor", round(med, 3), ">= 0.80",
        med >= 0.8, True, f"{len(bajas)} de {len(comp)} series bajo 0.80: "
        + ", ".join(f"{r.estacion_key}-{r.sensor_key} ({r.completitud:.2f})" for r in bajas.itertuples()))

    # 2. Completitud de la ingesta: bloques con error en el manifiesto
    add("Completitud", "Bloques estación-mes con error en la extracción", manif["bloques_error"], "= 0",
        manif["bloques_error"] == 0, True)

    # 3. Exactitud: valores negativos
    neg = q("select count(*) from fct_precipitacion where valor_mm < 0")[0]
    add("Exactitud", "Valores negativos", neg, "= 0", neg == 0, True)

    # 4. Exactitud: registros sobre el umbral SIATA (6 mm/min)
    sup = q("select count(*) from fct_precipitacion where supera_umbral_siata")[0]
    add("Exactitud", "Registros con intensidad > 6 mm/min", sup, "informativo", True, False)

    # 4b. Exactitud: máximo valor por registro (tope aparente del control de calidad del IDEAM)
    mx = q("select max(valor_mm) from fct_precipitacion")[0]
    add("Exactitud", "Máximo mm en un solo registro", mx, "informativo (<= 30 sugiere tope del control IDEAM)",
        True, False, "Ningún registro supera ~30 mm: el IDEAM declara que corrige o elimina valores en su control básico.")

    # 5. Consistencia: duplicados en la fuente cruda (misma estación+sensor+fecha)
    crudo_sql = f"read_csv('{RAW.as_posix()}/estacion=*/*.csv', all_varchar=true)"
    crudo = q(f"select count(*) from {crudo_sql}")[0]
    stg = q("select count(*) from stg_ideam__precipitacion")[0]
    add("Consistencia", "Duplicados exactos en la API eliminados en staging", crudo - stg,
        "informativo", True, False,
        f"crudo={crudo}, staging={stg} ({100 * (crudo - stg) / crudo:.1f} % del crudo)")
    conflictivos = q(f"""select count(*) from (select codigoestacion, codigosensor, fechaobservacion
                         from {crudo_sql} group by all having count(distinct valorobservado) > 1)""")[0]
    add("Consistencia", "Duplicados con valores distintos (conflicto)", conflictivos, "= 0", conflictivos == 0, True)
    despl = q("select count(*) from int_precipitacion_depurada where es_duplicado_desplazado")[0]
    add("Consistencia", "Duplicados desplazados 1 min (mismo valor) descartados", despl, "informativo", True, False)

    # 6. Consistencia: unidad de medida única
    unidades = [r[0] for r in con.execute("select distinct unidad_medida from dim_sensor").fetchall()]
    add("Consistencia", "Unidad de medida única", ", ".join(unidades), "solo 'mm'", unidades == ["mm"], True)

    # 7. Consistencia: intervalos irregulares (distintos al nominal) por sensor
    irr = q("""select round(100.0 * count(*) filter (where minutos_desde_anterior <> s.intervalo_nominal_min)
                       / count(*), 2)
               from fct_precipitacion f join dim_sensor s using (sensor_key)""")[0]
    add("Consistencia", "% de intervalos distintos al nominal", irr, "< 20 %", irr < 20, False)

    # 8. Oportunidad: desfase entre el último dato y la fecha de extracción
    ultima = q("select max(fecha_observacion) from fct_precipitacion")[0]
    fin_periodo = manif["parametros"]["end"]
    add("Oportunidad", "Última observación cargada", str(ultima), f"dentro del último mes pedido ({fin_periodo})",
        str(ultima)[:7] == fin_periodo, False,
        f"extracción {extraccion:%Y-%m-%d %H:%M} UTC")

    # 9. Pruebas dbt (not_null, unique, relationships, singulares)
    rr = ROOT / "dbt_project" / "target" / "run_results.json"
    if rr.exists():
        r = json.loads(rr.read_text(encoding="utf-8"))["results"]
        tests = [x for x in r if x["unique_id"].startswith("test.")]
        fallas = [x["unique_id"] for x in tests if x["status"] in ("fail", "error")]
        add("Pruebas dbt", "Pruebas dbt en verde", f"{len(tests) - len(fallas)}/{len(tests)}",
            "todas pass/warn", not fallas, True, "; ".join(fallas))

    con.close()
    salida = {"ejecutado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "comprobaciones": res}
    here = Path(__file__).parent
    (here / "resultados_calidad.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    md = ["# Resultados de calidad", "", f"Ejecutado: {salida['ejecutado_utc']}", "",
          "| Dimensión | Comprobación | Valor | Criterio | Resultado |", "|---|---|---|---|---|"]
    md += [f"| {c['dimension']} | {c['comprobacion']} | {c['valor']} | {c['criterio']} | {c['resultado']} |" for c in res]
    md += ["", "## Detalle", ""] + [f"- **{c['comprobacion']}**: {c['detalle']}" for c in res if c["detalle"]]
    (here / "resultados_calidad.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 1 if any(c["resultado"] == "FALLA" for c in res) else 0


if __name__ == "__main__":
    sys.exit(main())
