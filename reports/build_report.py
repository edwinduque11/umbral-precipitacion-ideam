"""
Construye el tablero/informe visual (reports/tablero_umbral.html) y las figuras PNG (reports/figuras/)
a partir del almacén DuckDB. Es un HTML estático: se abre en cualquier navegador, sin servidor.
"""
import base64
import html
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "warehouse" / "umbral.duckdb"
FIG = ROOT / "reports" / "figuras"
UMBRAL = 6.0
RECORD_OMM_1MIN = 31.2
GEO = ROOT / "data" / "geo" / "antioquia_municipios.geojson"
VENDOR = ROOT / "reports" / "vendor" / "leaflet"  # mm en 1 minuto, Unionville (Maryland, EE. UU.), 4 jul 1956 (OMM)

AZUL, GRIS, TEXTO, TEXTO2, GRILLA = "#257de0", "#9c9c9c", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRILLA, "axes.labelcolor": TEXTO2, "xtick.color": TEXTO2,
    "ytick.color": TEXTO2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRILLA, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "figure.dpi": 130,
})


def guardar(fig, nombre):
    FIG.mkdir(parents=True, exist_ok=True)
    p = FIG / f"{nombre}.png"
    fig.savefig(p, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return p


def linea_umbral(ax, vertical=True, y=0.5):
    if vertical:
        ax.axvline(UMBRAL, color=TEXTO, ls="--", lw=1.2)
        ax.annotate("Umbral SIATA 6 mm/min", (UMBRAL, y), xycoords=("data", "axes fraction"),
                    xytext=(-4, 0), textcoords="offset points", ha="right", va="top", color=TEXTO, fontsize=9)
    else:
        ax.axhline(UMBRAL, color=TEXTO, ls="--", lw=1.2)


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main():
    con = duckdb.connect(str(DB), read_only=True)
    mart = con.sql("select * from mart_intensidad_estacion order by max_intensidad_mm_min desc").df()
    fct_n = con.execute("select count(*), count(*) filter (where hubo_lluvia), min(fecha_observacion), "
                    "max(fecha_observacion), count(distinct estacion_key) from fct_precipitacion").fetchall()[0]
    sens = con.sql((ROOT / "sql" / "05_sensibilidad_umbral.sql").read_text(encoding="utf-8")).df()
    top = con.sql((ROOT / "sql" / "06_top_eventos.sql").read_text(encoding="utf-8")).df()
    picos = con.sql((ROOT / "sql" / "04_p2_picos_aislados_vs_tormentas.sql").read_text(encoding="utf-8")).df()
    recon = con.sql((ROOT / "sql" / "02_reconciliacion_antes_despues_join.sql").read_text(encoding="utf-8")).df()
    cruce = con.sql((ROOT / "sql" / "07_validacion_cruzada_sensores.sql").read_text(encoding="utf-8")).df()
    max240 = con.execute("select max(intensidad_mm_min), quantile_cont(intensidad_mm_min, 0.999) "
                         "filter (where hubo_lluvia) from fct_precipitacion where sensor_key = '0240'").fetchall()[0]

    # Curva de excedencia: % de intervalos con lluvia cuya intensidad supera x
    xs = np.round(np.arange(0.05, 6.55, 0.05), 2)
    exc = con.sql(f"""
        with l as (select f.intensidad_mm_min i, e.es_valle_aburra v
                   from fct_precipitacion f join dim_estacion e using (estacion_key)
                   where hubo_lluvia and f.sensor_key = '0240'),
        x as (select unnest({list(map(float, xs))}) as x)
        select x.x, v, 100.0 * count(*) filter (where i > x.x) / count(*) as pct
        from x, l group by x.x, v order by v, x.x""").df()
    con.close()

    max_int = float(mart.max_intensidad_mm_min.max())
    fila_max = mart.iloc[0]
    n_sup6 = int(mart.n_supera_6_mm_min.sum())
    valle = mart[mart.es_valle_aburra]
    valle240 = valle[valle.sensor_key == "0240"]
    max_valle = float(valle240.max_intensidad_mm_min.max()) if len(valle240) else float("nan")
    p999 = float(np.nanmedian(mart.p999_lluvia_mm_min))

    # Figura 1: intensidad máxima por estación (top 25) vs umbral
    t = mart.head(25).iloc[::-1]
    etiquetas = [f"{n.title()[:28]} ({s})" for n, s in zip(t.nombre_estacion, t.sensor_key)]
    fig, ax = plt.subplots(figsize=(8, 7.5))
    ax.barh(etiquetas, t.max_intensidad_mm_min, color=[AZUL if v else GRIS for v in t.es_valle_aburra],
            height=0.7, edgecolor="white", linewidth=1)
    for y, v in enumerate(t.max_intensidad_mm_min):
        ax.text(v + 0.05, y, f"{v:.2f}", va="center", fontsize=8, color=TEXTO2)
    linea_umbral(ax, y=1.02)
    ax.set_xlim(0, max(UMBRAL, max_int) * 1.12)
    ax.set_xlabel("Intensidad máxima observada (mm/min)")
    ax.grid(axis="y", visible=False)
    ax.set_title("Solo los sensores GPRS (0257) de dos aeropuertos pasan el umbral\nIntensidad máxima por estación y sensor (25 mayores)",
                 loc="left", color=TEXTO, fontsize=11)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=AZUL), plt.Rectangle((0, 0), 1, 1, color=GRIS)],
              labels=["Valle de Aburrá", "Resto de Antioquia"], loc="lower right", frameon=False)
    f1 = guardar(fig, "01_max_intensidad_estaciones")

    # Figura 2: curva de excedencia
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for v, color, nombre in [(False, GRIS, "Resto de Antioquia"), (True, AZUL, "Valle de Aburrá")]:
        d = exc[(exc.v == v) & (exc.pct > 0)]
        ax.plot(d.x, d.pct, color=color, lw=2, label=nombre)
        if len(d):
            ax.annotate(nombre, (d.x.iloc[-1], d.pct.iloc[-1]), xytext=(5, 0), textcoords="offset points",
                        color=TEXTO2, fontsize=9, va="center")
    ax.set_yscale("log")
    linea_umbral(ax)
    ax.set_xlim(0, UMBRAL * 1.1)
    ax.set_xlabel("Intensidad (mm/min)")
    ax.set_ylabel("% de intervalos con lluvia que la superan")
    ax.set_title("Pluviómetros de 10 min: ningún intervalo pasa de 3 mm/min\n"
                 "Curva de excedencia de la intensidad (sensor 0240, intervalos con lluvia)",
                 loc="left", color=TEXTO, fontsize=11)
    f2 = guardar(fig, "02_curva_excedencia")

    # Figura 3: sensibilidad del umbral (registros marcados como dudosos)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar([f"{u:g}" for u in sens.umbral], sens.registros_marcados, color=AZUL, width=0.6,
           edgecolor="white", linewidth=1)
    for i, v in enumerate(sens.registros_marcados):
        ax.text(i, v, f"{v:,}".replace(",", "."), ha="center", va="bottom", fontsize=8, color=TEXTO2)
    ax.set_xlabel("Umbral de intensidad (mm/min)")
    ax.set_ylabel("Registros marcados como dudosos")
    ax.grid(axis="x", visible=False)
    ax.set_title("Costo de bajar el umbral: registros de lluvia real que quedarían marcados",
                 loc="left", color=TEXTO, fontsize=11)
    f3 = guardar(fig, "03_sensibilidad_umbral")

    # Figura 4: mapa de estaciones (intensidad máxima, escala secuencial de un solo tono)
    fig, ax = plt.subplots(figsize=(6.5, 7))
    con = duckdb.connect(str(DB), read_only=True)
    est = con.sql("""select e.*, max(m.max_intensidad_mm_min) mx from dim_estacion e
                     join mart_intensidad_estacion m using (estacion_key)
                     where m.sensor_key = '0240' group by all""").df()
    con.close()
    geo = json.loads(GEO.read_text(encoding="utf-8"))
    for f in geo["features"]:
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            xy = np.array(poly[0])
            valle_m = f["properties"]["valle_aburra"]
            ax.fill(xy[:, 0], xy[:, 1], facecolor="#dbe9f8" if valle_m else "#f6f6f4",
                    edgecolor="#b8b8b8", linewidth=0.4, zorder=0)
    ax.grid(False)
    sc = ax.scatter(est.longitud, est.latitud, c=est.mx, cmap="Blues", vmin=0, vmax=UMBRAL, s=70,
                    edgecolor="#4a4a4a", linewidth=0.6)
    v = est[est.es_valle_aburra]
    ax.scatter(v.longitud, v.latitud, s=150, facecolors="none", edgecolors=TEXTO, linewidths=1.6,
               label="Valle de Aburrá")
    ax.legend(frameon=False, loc="upper left")
    offsets = {"SANTA": (8, -10), "AEROPUERTO": (-8, 8), "METRO": (8, 4), "LA SALADA": (8, -6)}
    for r in est[est.es_valle_aburra].itertuples():
        off = next((v for k, v in offsets.items() if r.nombre_estacion.upper().startswith(k)), (6, 2))
        ax.annotate(r.nombre_estacion.title().replace(" - Aut", ""), (r.longitud, r.latitud), xytext=off,
                    ha="right" if off[0] < 0 else "left",
                    textcoords="offset points", fontsize=8, color=TEXTO)
    cb = fig.colorbar(sc, ax=ax, shrink=0.7)
    cb.set_label("Intensidad máxima, sensor 10 min (mm/min); tope = umbral 6")
    ax.set_xlabel("Longitud")
    ax.set_ylabel("Latitud")
    ax.set_aspect("equal")
    ax.text(0.01, 0.01, "Límites municipales: DANE, MGN 2018. Sombreado: Valle de Aburrá",
            transform=ax.transAxes, fontsize=7, color=TEXTO2)
    ax.set_title("Estaciones IDEAM en Antioquia: todas muy por debajo de 6 mm/min", loc="left", color=TEXTO, fontsize=11)
    f4 = guardar(fig, "04_mapa_estaciones")

    cmap = matplotlib.colormaps["Blues"]
    pts = [{"n": r.nombre_estacion.title().replace(" - Aut", ""), "m": r.municipio,
            "lat": r.latitud, "lon": r.longitud, "mx": round(float(r.mx), 2), "v": bool(r.es_valle_aburra),
            "c": matplotlib.colors.to_hex(cmap(min(float(r.mx), UMBRAL) / UMBRAL * 0.85 + 0.1))}
           for r in est.itertuples()]
    mapa_html = f"""<div id="mapa" role="img" aria-label="Mapa interactivo de estaciones IDEAM en Antioquia"></div>
<div class="mapa-ley"><span>Intensidad máxima, sensor de 10 min:</span>
<span>0</span><span class="grad"></span><span>6 mm/min (umbral)</span></div>
<script>window.__MAPA__ = {json.dumps({"geo": geo, "pts": pts}, ensure_ascii=False)};</script>"""

    def img(p, alt):
        return (f'<img src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}" '
                f'alt="{html.escape(alt)}">')

    def tabla(df, cols=None, nombres=None):
        df = df[cols] if cols else df
        cab = nombres or list(df.columns)
        h = "".join(f"<th>{html.escape(str(c))}</th>" for c in cab)
        rows = "".join("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in r) + "</tr>"
                       for r in df.itertuples(index=False))
        return f'<div class="tw"><table><thead><tr>{h}</tr></thead><tbody>{rows}</tbody></table></div>'

    calidad = json.loads((ROOT / "quality" / "resultados_calidad.json").read_text(encoding="utf-8"))["comprobaciones"]
    manif = json.loads((ROOT / "data" / "raw" / "manifiesto_extraccion.json").read_text(encoding="utf-8"))
    rr_path = ROOT / "dbt_project" / "target" / "run_results.json"
    rr = json.loads(rr_path.read_text(encoding="utf-8"))["results"] if rr_path.exists() else []
    n_tests = sum(r["unique_id"].startswith("test.") for r in rr)
    n_pass = sum(r["status"] == "pass" for r in rr if r["unique_id"].startswith("test."))
    n_warn = sum(r["status"] == "warn" for r in rr)
    n_modelos = sum(r["unique_id"].startswith("model.") for r in rr)

    def fmt(n, d=0):
        s = f"{n:,.{d}f}"
        return s.replace(",", "X").replace(".", ",").replace("X", ".")

    crudo = int(manif["filas_totales"])
    dup = next((int(c["valor"]) for c in calidad if c["comprobacion"].startswith("Duplicados exactos")), crudo - fct_n[0])
    despl = next((int(c["valor"]) for c in calidad if c["comprobacion"].startswith("Duplicados desplazados")), 0)
    sup = cruce[cruce.supera_umbral_siata]
    sin_resp = int((sup.mm_otro_sensor_30min == 0).sum())
    extra_33 = int(((~cruce.supera_umbral_siata) & (cruce.mm_otro_sensor_30min == 0)).sum())
    h_ini = sup.fecha_observacion.dt.strftime("%H:%M").min()
    h_fin = sup.fecha_observacion.dt.strftime("%H:%M").max()
    estaciones_sup = sorted(set(sup.nombre_estacion.str.title().str.replace(" - Aut", "", regex=False)))
    p_aisl = picos.set_index("tipo_evento")
    periodo = f"{str(fct_n[2])[:7]} a {str(fct_n[3])[:7]}"
    n_est = int(fct_n[4])
    pct_dup = 100 * dup / crudo

    cal_df = __import__("pandas").DataFrame(calidad)[["dimension", "comprobacion", "valor", "resultado"]]
    cruce_t = sup.assign(fecha=sup.fecha_observacion.dt.strftime("%Y-%m-%d %H:%M"),
                         estacion=sup.nombre_estacion.str.title(),
                         intensidad=sup.intensidad_mm_min.round(2))
    slides = []

    def slide(id_, titulo, cuerpo, kicker=""):
        k = f'<div class="kicker">{kicker}</div>' if kicker else ""
        slides.append(f'<section class="slide" id="{id_}" aria-label="{html.escape(titulo)}">'
                      f'<div class="inner">{k}<h2>{titulo}</h2>{cuerpo}</div></section>')

    def kpis(items):
        return '<div class="kpis">' + "".join(
            f'<div class="kpi"><div class="v">{v}</div><div class="l">{l}</div></div>' for v, l in items) + "</div>"

    # 1. Portada
    slides.append(f"""<section class="slide portada" id="inicio" aria-label="Portada"><div class="inner">
<div class="kicker">Proyecto integrador de BI · Análisis de Datos, Capa 2</div>
<h1>¿Es adecuado el umbral de <span class="hl">6&nbsp;mm/min</span> para marcar la precipitación como “dudosa”?</h1>
<p class="lead">Evaluación con {fmt(fct_n[0])} observaciones del IDEAM en {n_est} estaciones de Antioquia ({periodo}).</p>
<div class="equipo"><b>Equipo:</b> Ana María Gutiérrez · José Luis Quintero · Edwin Duque</div>
<p class="hint">Usa ← → o la barra espaciadora para avanzar · F para pantalla completa · T para ver el índice</p>
</div></section>""")

    # 2. Problema y decisión
    slide("problema", "El problema y la decisión", f"""
<div class="cols"><div>
<p>El SIATA marca como <b>dudoso</b> todo registro de precipitación por encima de <b>6 mm/min</b> (360 mm/h).
La justificación hasta hoy es que esa intensidad sería <i>físicamente imposible</i> en Colombia.</p>
<p>Si el umbral es <b>muy alto</b>, deja pasar errores. Si es <b>muy bajo</b>, descarta tormentas reales
justo cuando más importan para las alertas tempranas.</p>
</div><div class="box">
<h3>Decisión a tomar</h3>
<ol class="dec"><li><b>Mantener</b> 6 mm/min</li><li><b>Ajustar</b> el valor</li><li><b>Regionalizar</b> (un umbral por zona)</li></ol>
<p class="small">Pregunta medible: ¿qué intensidades se observan realmente y qué registros superan el umbral?</p>
</div></div>""", "1 · Problema")

    # 3. Datos
    slide("datos", "Los datos", kpis([
        (str(n_est), "estaciones IDEAM en Antioquia (4 en el Valle de Aburrá)"),
        ("35 meses", f"periodo analizado ({periodo})"),
        (fmt(crudo / 1e6, 1) + " M", "filas descargadas de la API"),
        (fmt(fct_n[0] / 1e6, 1) + " M", "observaciones limpias en el modelo"),
    ]) + f"""
<div class="cols"><div>
<p><b>Fuente:</b> IDEAM, dataset <i>Precipitación</i> en datos.gov.co (<code>s54a-sgyg</code>), API Socrata, licencia CC BY-SA 4.0.</p>
<p><b>Una fila</b> = la lluvia acumulada (mm) que reporta un sensor de una estación al final de su intervalo.</p>
</div><div>
<p><b>Dos sensores:</b></p>
<ul><li><code>0240</code>: pluviómetro con transmisión satelital, cada <b>10 min</b> (todas las estaciones).</li>
<li><code>0257</code>: transmisión GPRS, cada <b>2 min</b> (solo los aeropuertos Olaya Herrera y José María Córdova).</li></ul>
<p class="small">Intensidad = mm del intervalo ÷ minutos del intervalo.</p>
</div></div>""", "2 · Datos")

    # 4. Flujo
    pasos = [("API Socrata", "datos.gov.co<br>IDEAM s54a-sgyg"),
             ("Ingesta Python", "estación × mes<br>paginación + reintentos"),
             ("Copia local", "data/raw/<br>CSV + manifiesto"),
             ("dbt + DuckDB", "staging → intermediate<br>→ marts + pruebas"),
             ("Calidad", f"{len(calidad)} comprobaciones<br>automáticas"),
             ("SQL + tablero", "7 consultas<br>este tablero")]
    flujo = '<div class="flujo">' + '<div class="flecha">→</div>'.join(
        f'<div class="paso"><b>{a}</b><span>{b}</span></div>' for a, b in pasos) + "</div>"
    slide("flujo", "El flujo de datos", flujo + f"""
<div class="airflow">Orquestado con <b>Airflow</b>: <code>extraer_socrata → dbt_build → validar_calidad → consultas_y_reporte</code>
(también corre sin Airflow con <code>python run_pipeline.py</code>).</div>
<div class="cols"><div class="box">
<h3>¿Por qué consultar la API por estación y por mes?</h3>
<p>Las consultas grandes (agregados, varios años, orden por fecha) <b>daban timeout</b> después de 2 minutos.
Un bloque de <b>una estación × un mes</b>, ordenado por <code>:id</code>, responde en ~1,5 s.</p>
</div><div class="box">
<h3>Robustez</h3>
<ul><li>{fmt(manif['bloques'])} bloques, <b>{manif['bloques_error']} con error</b>.</li>
<li>Reintentos con espera exponencial ante 429/5xx (hubo varios 500 y 503 y todos se recuperaron).</li>
<li>Reanudable: un bloque ya descargado se salta, así que la demo no depende de la API.</li>
<li>Token por variable de entorno, sin secretos en el repositorio.</li></ul>
</div></div>""", "3 · Flujo")

    # 5. Modelo
    slide("modelo", "Modelo dimensional (dbt + DuckDB)", f"""
<div class="cols"><div>
<div class="estrella">
<div class="dim">dim_estacion<br><small>estacion_key · municipio · lat/lon · es_valle_aburra</small></div>
<div class="dim">dim_sensor<br><small>sensor_key · intervalo nominal (10 / 2 min)</small></div>
<div class="fct">fct_precipitacion<br><small>Grano: <b>estación + sensor + fecha/hora</b><br>valor_mm · intensidad_mm_min · supera_umbral</small></div>
<div class="dim">dim_tiempo<br><small>fecha_key · mes · año · temporada</small></div>
<div class="dim">mart_intensidad_estacion<br><small>percentiles y conteos por estación</small></div>
</div></div><div>
<ul>
<li><b>{n_modelos} modelos</b>: 3 staging, 2 intermediate, 5 marts.</li>
<li><b>{n_tests} pruebas</b>: not_null, unique, relationships, accepted_values y 3 singulares
(reconciliación, oportunidad, completitud).</li>
<li><code>dbt build</code>: <b>{n_pass} en verde</b> y {n_warn} alerta (completitud baja en algunas series).</li>
<li><b>Regla clave:</b> nunca se divide por menos que el intervalo nominal del sensor, para no fabricar intensidades.</li>
</ul></div></div>""", "4 · Modelo")

    # 6. Calidad
    slide("calidad", "Calidad de los datos", kpis([
        (fmt(pct_dup, 1) + " %", f"de las filas de la API eran duplicados exactos ({fmt(dup)})"),
        (fmt(despl), "duplicados “desplazados” 1 minuto (inflaban la intensidad en El Bagre)"),
        (f"{n_pass}/{n_tests}", "pruebas dbt en verde"),
        ("= antes / después", f"reconciliación del join: {fmt(recon.filas.iloc[0])} filas y {fmt(recon.lluvia_total_mm.iloc[0], 1)} mm"),
    ]) + tabla(cal_df, nombres=["Dimensión", "Comprobación", "Valor", "Resultado"]), "5 · Calidad")

    # 7. Hallazgo 1
    slide("hallazgo1", f"La lluvia real nunca pasó de {fmt(max240[0], 1)} mm/min", f"""
<div class="cols"><div>{img(f2, "Curva de excedencia de la intensidad, sensor de 10 minutos")}</div><div>
{kpis([(fmt(max240[0], 2), "mm/min: máximo en los pluviómetros de 10 min"),
       (fmt(100 * max240[0] / UMBRAL) + " %", "del umbral alcanza ese máximo"),
       (fmt(max240[1], 2), "mm/min: percentil 99,9 de los intervalos con lluvia"),
       (fmt(max_valle, 2), "mm/min: máximo en el Valle de Aburrá")])}
<p>En {fmt(fct_n[1])} intervalos con lluvia, el umbral de 6 mm/min <b>no descarta ninguna tormenta real</b>
medida por los pluviómetros de 10 minutos.</p>
</div></div>""", "6 · Hallazgos")

    # 8. Hallazgo 2
    slide("hallazgo2", f"Los {n_sup6} registros por encima de 6 mm/min son errores", f"""
<div class="cols"><div>{img(f1, "Intensidad máxima por estación y sensor")}</div><div>
<ul class="big">
<li>Todos vienen del <b>sensor GPRS (0257)</b> de <b>{" y ".join(estaciones_sup)}</b>.</li>
<li>Todos ocurren en la misma franja de la madrugada: <b>entre las {h_ini} y las {h_fin}</b>.</li>
<li>La mayoría son <b>picos aislados</b>: sin lluvia en el intervalo anterior ni en el siguiente.</li>
<li>En <b>{sin_resp} de {n_sup6}</b> casos el otro pluviómetro de la misma estación marcó <b>0 mm</b> en ±30 minutos.</li>
</ul>
<p class="small">Pregunta SQL 2 (LAG/LEAD): de los registros ≥ 1 mm/min, {fmt(p_aisl.loc['pico aislado','n_registros']) if 'pico aislado' in p_aisl.index else 0}
son picos aislados y {fmt(p_aisl.loc['dentro de tormenta','n_registros']) if 'dentro de tormenta' in p_aisl.index else 0} están dentro de tormentas.</p>
</div></div>
<details><summary>Ver los {n_sup6} registros y la validación cruzada</summary>
{tabla(cruce_t, ["estacion", "sensor_key", "fecha", "valor_mm", "intensidad", "mm_otro_sensor_30min", "veredicto"],
       ["Estación", "Sensor", "Fecha", "mm en el intervalo", "mm/min", "mm del otro sensor ±30 min", "Veredicto"])}</details>
""", "6 · Hallazgos")

    # 9a. Mapa
    valle_t = est[est.es_valle_aburra].sort_values("mx", ascending=False)
    lista_valle = "".join(f"<li><b>{html.escape(r.nombre_estacion.title().replace(' - Aut', ''))}</b> ({html.escape(r.municipio)}): "
                          f"{fmt(r.mx, 2)} mm/min</li>" for r in valle_t.itertuples())
    slide("mapa-estaciones", "Estaciones IDEAM en Antioquia: todas muy por debajo de 6 mm/min", f"""
<div class="cols mapa-cols"><div>{mapa_html}</div><div>
<p>Cada punto es una estación, coloreada según la intensidad máxima de su pluviómetro de 10 minutos. Con la escala
llegando hasta el umbral, <b>ningún punto se acerca al azul más oscuro</b>.</p>
<p><b>Valle de Aburrá</b> (borde negro, municipios sombreados):</p><ul>{lista_valle}</ul>
<p class="small">Las 2 estaciones con sensor GPRS (Olaya Herrera y José María Córdova) muestran aquí su sensor de 10 min;
los registros de su sensor GPRS por encima de 6 mm/min son los errores de la diapositiva anterior.</p>
<p class="small">Pasa el cursor sobre una estación para ver su dato. Límites municipales: DANE, MGN 2018 (siempre visibles,
también sin internet). El mapa de fondo (claro, topográfico o satélite) se carga solo con conexión a internet; puedes cambiarlo
o quitarlo con el control de capas, arriba a la derecha.</p>
</div></div>""", "6 · Hallazgos")

    # 9b. Sensibilidad
    slide("sensibilidad", "¿Y si bajamos el umbral?", f"""
<div class="cols"><div>{img(f3, "Registros marcados como dudosos según el umbral")}</div><div>
<ul class="big">
<li>Con <b>2 mm/min</b> se marcarían {fmt(int(sens.set_index('umbral').loc[2.0,'registros_marcados']))} registros de
{int(sens.set_index('umbral').loc[2.0,'estaciones_afectadas'])} estaciones, en su mayoría lluvia real.</li>
<li>Por encima de <b>3 mm/min</b> solo quedan los sensores GPRS de los aeropuertos.</li>
<li>No hay diferencias regionales que justifiquen umbrales distintos.</li>
</ul></div></div>""", "6 · Hallazgos")

    # 10. Decisión
    slide("decision", "Recomendación", f"""
<div class="rec">
<p class="big"><b>Mantener 6 mm/min</b> como umbral de dato dudoso, <b>con el argumento correcto</b>, y <b>agregar una regla</b> para picos aislados.</p>
<ol>
<li><b>El argumento correcto:</b> 6 mm/min <u>no</u> es físicamente imposible. El récord mundial en 1 minuto es <b>31,2 mm</b>
(OMM, Unionville, EE. UU., 1956), así que el umbral equivale al {fmt(UMBRAL / RECORD_OMM_1MIN * 100)} % del récord.
Lo que lo sostiene es que está <b>muy por encima de toda la lluvia observada</b> en Antioquia (máximo {fmt(max240[0], 1)} mm/min)
y que lo que lo supera resultó ser error.</li>
<li><b>Nueva regla:</b> en los sensores de 1 a 2 minutos, <b>revisar los picos aislados mayores de 3 mm/min</b>
(sin lluvia antes ni después y sin respaldo de un sensor vecino). En estos datos habría atrapado {extra_33} errores
más que hoy pasan como válidos.</li>
<li><b>No regionalizar:</b> las distribuciones de intensidad del Valle y del resto de Antioquia son parecidas.</li>
</ol></div>""", "7 · Decisión")

    # 11. Limitaciones
    slide("limites", "Limitaciones", f"""
<ul class="big">
<li><b>Datos IDEAM, no SIATA:</b> la conclusión se extrapola a los sensores SIATA. Falta confirmar el rango de medición en la ficha técnica de sus pluviómetros.</li>
<li><b>Datos ya filtrados:</b> el IDEAM aplica un control de calidad básico y ningún registro supera ~30 mm, así que con el sensor de 10 min no se pueden ver más de ~3 mm/min.</li>
<li><b>Promedios de 10 minutos:</b> subestiman los picos de 1 minuto. El sensor de 2 minutos solo está en 2 estaciones.</li>
<li><b>Periodo corto</b> (~3 años) y solo estaciones activas en noviembre de 2026. La mitad de las series tiene completitud menor al 80 %.</li>
</ul>""", "8 · Límites")

    # 12. Equipo
    slide("equipo", "Equipo y cierre", f"""
<div class="tw"><table><thead><tr><th>Integrante</th><th>Responsabilidad</th><th>Qué explica</th></tr></thead><tbody>
<tr><td><b>Edwin Duque</b></td><td>Ingesta Socrata y DAG de Airflow</td><td>Contexto del umbral SIATA, paginación por estación × mes, manejo de errores</td></tr>
<tr><td><b>Ana María Gutiérrez</b></td><td>Modelo dbt y pruebas</td><td>Grano del hecho, regla de intensidad, duplicados y reconciliación</td></tr>
<tr><td><b>José Luis Quintero</b></td><td>SQL, notebook y tablero</td><td>Preguntas 1 y 2, validación cruzada y recomendación</td></tr>
</tbody></table></div>
<p class="lead">¿Preguntas?</p>
<p class="small">Fuente: IDEAM, Precipitación (datos.gov.co, s54a-sgyg, CC BY-SA 4.0), extraído el {manif['fecha_extraccion_utc'][:10]}.
OMM, archivo de extremos meteorológicos. Generado el {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC por reports/build_report.py.</p>
""", "9 · Equipo")

    indice = "".join(f'<a href="#{s.split(chr(34))[3]}">{html.escape(s.split("aria-label=")[1].split(chr(34))[1])}</a>'
                     for s in slides)
    doc = (PLANTILLA.replace("{{SLIDES}}", "\n".join(slides)).replace("{{INDICE}}", indice)
           .replace("{{LEAFLET_CSS}}", (VENDOR / "leaflet.css").read_text(encoding="utf-8"))
           .replace("{{LEAFLET_JS}}", (VENDOR / "leaflet.js").read_text(encoding="utf-8")))
    (ROOT / "reports" / "tablero_umbral.html").write_text(doc, encoding="utf-8")
    print("tablero escrito en reports/tablero_umbral.html")


PLANTILLA = """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Umbral de 6 mm/min · Tablero y presentación</title>
<style>{{LEAFLET_CSS}}</style>
<style>
#mapa{height:min(66vh,640px);border:1px solid var(--borde);border-radius:8px;background:#fbfbfa}
.mapa-ley{display:flex;align-items:center;gap:8px;font-size:.85rem;color:var(--texto2);margin-top:6px}
.mapa-ley .grad{width:140px;height:10px;border-radius:3px;background:linear-gradient(90deg,#d6e6f4,#08306b)}
.leaflet-tooltip{font-size:.85rem}
.cols.mapa-cols{grid-template-columns:3fr 2fr}
</style>
<style>
:root{--azul:#257de0;--texto:#191919;--texto2:#555;--borde:#e3e3e3;--fondo:#fff;--suave:#f4f8fd}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-snap-type:y mandatory}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--texto);background:var(--fondo)}
.slide{min-height:100vh;scroll-snap-align:start;display:flex;align-items:center;border-bottom:1px solid var(--borde);padding:56px 0 40px}
.inner{width:min(1180px,94vw);margin:0 auto}
h1{font-size:clamp(1.9rem,3.6vw,3rem);line-height:1.15;margin:.3em 0}
h2{font-size:clamp(1.5rem,2.6vw,2.2rem);margin:.2em 0 .7em}
h3{margin:.2em 0 .5em;font-size:1.1rem}
p,li{font-size:1.08rem;line-height:1.5}
.big li,.big{font-size:1.2rem}
.small{font-size:.9rem;color:var(--texto2)}
.lead{font-size:1.35rem;color:var(--texto2)}
.kicker{color:var(--azul);font-weight:600;text-transform:uppercase;letter-spacing:.05em;font-size:.85rem}
.hl{color:var(--azul)}
.portada{background:linear-gradient(135deg,#f4f8fd,#fff)}
.equipo{margin-top:28px;font-size:1.15rem}
.hint{margin-top:40px;color:#888;font-size:.9rem}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:28px;align-items:start}
.box{border:1px solid var(--borde);border-radius:10px;padding:16px 20px;background:#fff}
.dec li{font-size:1.25rem;margin:.3em 0}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin:6px 0 22px}
.kpi{border:1px solid var(--borde);border-radius:10px;padding:14px 16px;background:#fff}
.kpi .v{font-size:1.8rem;font-weight:700;color:var(--texto)}
.kpi .l{color:var(--texto2);font-size:.92rem;margin-top:4px}
.flujo{display:flex;align-items:stretch;gap:6px;margin:10px 0 18px;flex-wrap:wrap}
.paso{flex:1;min-width:130px;border:2px solid var(--azul);border-radius:10px;padding:12px;text-align:center;background:var(--suave)}
.paso b{display:block;margin-bottom:4px}
.paso span{font-size:.85rem;color:var(--texto2)}
.flecha{align-self:center;font-size:1.6rem;color:var(--azul)}
.airflow{border-left:4px solid var(--azul);padding:8px 14px;margin:0 0 18px;background:var(--suave)}
.estrella{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.estrella .fct{grid-column:1/3;border:2px solid var(--azul);background:var(--suave);border-radius:10px;padding:14px;text-align:center;font-weight:700}
.estrella .dim{border:1px solid #999;border-radius:10px;padding:10px;text-align:center;font-weight:600}
.estrella small{font-weight:400;color:var(--texto2)}
.rec{border-left:6px solid var(--azul);background:var(--suave);padding:18px 26px;border-radius:0 10px 10px 0}
.rec li{margin:.6em 0}
img{max-width:100%;max-height:62vh;width:auto;height:auto;display:block;margin:0 auto;border-radius:6px}
@media (prefers-reduced-motion: reduce){html{scroll-behavior:auto}}
.tw{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.9rem;margin:8px 0}
th,td{border-bottom:1px solid var(--borde);padding:6px 8px;text-align:left}
th{background:#f6f6f6}
details{margin-top:14px} summary{cursor:pointer;color:var(--azul);font-weight:600}
code{background:#f2f2f2;padding:1px 5px;border-radius:4px;font-size:.92em}
nav#barra{position:fixed;top:0;left:0;right:0;height:40px;display:flex;align-items:center;gap:14px;padding:0 16px;
  background:rgba(255,255,255,.93);border-bottom:1px solid var(--borde);z-index:10;font-size:.9rem}
nav#barra button{border:1px solid var(--borde);background:#fff;border-radius:6px;padding:4px 10px;cursor:pointer;font-size:.85rem}
#progreso{margin-left:auto;color:var(--texto2)}
#indice{display:none;position:fixed;top:44px;left:16px;background:#fff;border:1px solid var(--borde);border-radius:8px;
  padding:8px;z-index:11;box-shadow:0 6px 24px rgba(0,0,0,.12)}
#indice a{display:block;padding:5px 10px;color:var(--texto);text-decoration:none;border-radius:4px}
#indice a:hover{background:var(--suave)}
#indice.abierto{display:block}
@media(max-width:860px){.cols{grid-template-columns:1fr}html{scroll-snap-type:none}}
@media print{nav#barra,#indice,.hint{display:none}.slide{min-height:auto;page-break-after:always;border:0}html{scroll-snap-type:none}details{display:block}details>*{display:block}}
/* ---- Tema "Llovizna": gotas, olas y tonos de agua ---- */
/* ===== Tema "Llovizna" (propuesta 2, claro) ===== */
:root{--azul:#0f6e8c;--texto:#14303d;--texto2:#4f6874;--borde:#cfe0e8;--fondo:#f3f8fa;--suave:#e6f2f6}
body{background:#f3f8fa;color:var(--texto)}
/* gotas suaves en el fondo de todas las diapositivas */
.slide{position:relative;border-bottom:0;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='140'%3E%3Cg fill='%230f6e8c' fill-opacity='0.06'%3E%3Cpath d='M20 10c4 7 7 11 7 15a7 7 0 0 1-14 0c0-4 3-8 7-15z'/%3E%3Cpath d='M85 55c3 5 5 8 5 11a5 5 0 0 1-10 0c0-3 2-6 5-11z'/%3E%3Cpath d='M50 100c3.5 6 6 9.5 6 13a6 6 0 0 1-12 0c0-3.5 2.5-7 6-13z'/%3E%3C/g%3E%3C/svg%3E");}
.slide:nth-child(even){background-color:#eef5f8}
/* ola al pie de cada diapositiva */
.slide::after{content:"";position:absolute;left:0;right:0;bottom:0;height:46px;pointer-events:none;opacity:.55;
  background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1440 46' preserveAspectRatio='none'%3E%3Cpath d='M0 26 C 240 6 480 46 720 26 S 1200 6 1440 26 V46 H0Z' fill='%23bfdde8'/%3E%3Cpath d='M0 34 C 260 18 520 50 780 34 S 1220 20 1440 34 V46 H0Z' fill='%2390c4d6'/%3E%3C/svg%3E") bottom/100% 100% no-repeat}
h1,h2{color:#0d2b38}
.kicker{color:#0f6e8c}
.hl{color:#0f6e8c;background:linear-gradient(transparent 62%,#bfe3ee 62%)}
/* portada: nube + gotas cayendo */
.portada{background:linear-gradient(180deg,#dcebf1 0%,#f3f8fa 70%)}
.portada .inner{position:relative}
.portada .inner::before{content:"";position:absolute;right:0;top:-230px;width:230px;height:230px;opacity:.9;
  background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 300 300'%3E%3Cpath d='M70 120a40 40 0 0 1 60-34 55 55 0 0 1 104 22 34 34 0 0 1 4 68H74a28 28 0 0 1-4-56z' fill='%23ffffff' stroke='%2390c4d6' stroke-width='3'/%3E%3Cg fill='%230f6e8c' fill-opacity='.55'%3E%3Cpath d='M100 200c5 9 9 14 9 19a9 9 0 0 1-18 0c0-5 4-10 9-19z'/%3E%3Cpath d='M150 222c5 9 9 14 9 19a9 9 0 0 1-18 0c0-5 4-10 9-19z'/%3E%3Cpath d='M200 200c5 9 9 14 9 19a9 9 0 0 1-18 0c0-5 4-10 9-19z'/%3E%3Cpath d='M125 255c4 7 7 11 7 15a7 7 0 0 1-14 0c0-4 3-8 7-15z'/%3E%3Cpath d='M176 258c4 7 7 11 7 15a7 7 0 0 1-14 0c0-4 3-8 7-15z'/%3E%3C/g%3E%3C/svg%3E") center/contain no-repeat;
  animation:flota 6s ease-in-out infinite}
@keyframes flota{0%,100%{transform:translateY(0)}50%{transform:translateY(8px)}}
@media (prefers-reduced-motion: reduce){.portada .inner::before{animation:none}}
@media(max-width:1100px){.portada .inner::before{display:none}}
/* tarjetas */
.kpi,.box{background:#fff;border:1px solid var(--borde);border-top:4px solid #0f6e8c;border-radius:12px;box-shadow:0 4px 14px rgba(15,110,140,.08)}
.kpi .v{color:#0d2b38}
.paso{background:#fff;border:2px solid #0f6e8c;border-radius:14px}
.flecha{color:#0f6e8c}
.airflow,.rec{background:#e3f1f6;border-left-color:#0f6e8c}
.estrella .fct{background:#e3f1f6;border-color:#0f6e8c}
/* subrayado de título como ondas de agua */
.inner h2::after{content:"";display:block;width:160px;height:10px;margin-top:8px;
  background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='10'%3E%3Cpath d='M0 5 Q 10 0 20 5 T 40 5 T 60 5 T 80 5 T 100 5 T 120 5 T 140 5 T 160 5' fill='none' stroke='%230f6e8c' stroke-width='2.5'/%3E%3C/svg%3E") no-repeat}
/* viñetas de gota */
.big li,.inner ul li{list-style:none;position:relative}
.big li::before,.inner ul li::before{content:"";position:absolute;left:-20px;top:.5em;width:9px;height:12px;background:#0f6e8c;
  clip-path:polygon(50% 0,100% 62%,92% 85%,70% 100%,30% 100%,8% 85%,0 62%)}
img{background:#fff;padding:6px;border:1px solid var(--borde);border-radius:10px}
th{background:#e3f1f6;color:#0d2b38}
summary{color:#0f6e8c}
nav#barra{background:rgba(243,248,250,.92);border-bottom:2px solid #bfdde8}
nav#barra b::before{content:"💧 "}
@media print{.slide::after,.portada .inner::before{display:none}}
</style></head><body>
<nav id="barra" aria-label="Navegación">
<b>Umbral 6 mm/min</b>
<button id="btnIndice" aria-expanded="false">Índice (T)</button>
<button id="btnFull">Pantalla completa (F)</button>
<span id="progreso"></span>
</nav>
<div id="indice" role="menu">{{INDICE}}</div>
{{SLIDES}}
<script>{{LEAFLET_JS}}</script>
<script>
(function(){
  const D = window.__MAPA__; if (!D || !window.L || !document.getElementById('mapa')) return;
  const map = L.map('mapa', {keyboard:false, scrollWheelZoom:false, zoomSnap:0.25});
  // Proveedores que funcionan abriendo el archivo localmente (file://), sin exigir cabecera Referer.
  const claro = L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
    {maxZoom:19, subdomains:'abcd', attribution:'&copy; OpenStreetMap &copy; CARTO'});
  const topo = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}',
    {maxZoom:19, attribution:'Tiles &copy; Esri'});
  const sat = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    {maxZoom:19, attribution:'Tiles &copy; Esri, Maxar, Earthstar Geographics'});
  const ninguno = L.layerGroup();
  claro.addTo(map);
  const mun = L.geoJSON(D.geo, {
    style: f => ({color:'#7a7a7a', weight:0.8, fillColor: f.properties.valle_aburra ? '#257de0' : '#ffffff',
                  fillOpacity: f.properties.valle_aburra ? 0.18 : 0.05}),
    onEachFeature: (f, l) => l.bindTooltip(f.properties.municipio + (f.properties.valle_aburra ? ' (Valle de Aburrá)' : ''), {sticky:true})
  }).addTo(map);
  const est = L.layerGroup(D.pts.map(p => L.circleMarker([p.lat, p.lon], {
      radius: p.v ? 8 : 6, color: p.v ? '#191919' : '#4a4a4a', weight: p.v ? 2.5 : 1,
      fillColor: p.c, fillOpacity: 0.95})
    .bindTooltip('<b>' + p.n + '</b><br>' + p.m + '<br>Máx. 10 min: <b>' + p.mx.toFixed(2).replace('.', ',') + ' mm/min</b>'
                 + '<br>' + Math.round(p.mx / 6 * 100) + ' % del umbral'))).addTo(map);
  L.control.layers({'Mapa claro (CARTO)': claro, 'Topográfico (Esri)': topo, 'Satélite (Esri)': sat, 'Sin mapa de fondo': ninguno},
                   {'Municipios (DANE)': mun, 'Estaciones IDEAM': est}, {collapsed:false}).addTo(map);
  L.control.scale({imperial:false}).addTo(map);
  map.fitBounds(mun.getBounds(), {padding:[8, 8]});
  window.addEventListener('resize', () => map.invalidateSize());
})();
</script>
<script>
(function(){
  const slides=[...document.querySelectorAll('.slide')];
  const prog=document.getElementById('progreso');
  const idx=document.getElementById('indice'), bI=document.getElementById('btnIndice');
  function actual(){let m=0,best=1e9;slides.forEach((s,i)=>{const d=Math.abs(s.getBoundingClientRect().top);if(d<best){best=d;m=i}});return m}
  function ir(i){i=Math.max(0,Math.min(slides.length-1,i));slides[i].scrollIntoView({behavior:'smooth'})}
  function upd(){prog.textContent=(actual()+1)+' / '+slides.length}
  document.addEventListener('scroll',()=>requestAnimationFrame(upd),{passive:true});upd();
  function full(){if(!document.fullscreenElement)document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen();else document.exitFullscreen()}
  function tIdx(){idx.classList.toggle('abierto');bI.setAttribute('aria-expanded',idx.classList.contains('abierto'))}
  document.getElementById('btnFull').onclick=full; bI.onclick=tIdx;
  idx.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>tIdx()));
  document.addEventListener('keydown',e=>{
    if(e.target.closest&&e.target.closest('summary,input,textarea'))return;
    const k=e.key;
    if(['ArrowRight','ArrowDown','PageDown',' '].includes(k)){e.preventDefault();ir(actual()+1)}
    else if(['ArrowLeft','ArrowUp','PageUp'].includes(k)){e.preventDefault();ir(actual()-1)}
    else if(k==='Home'){e.preventDefault();ir(0)} else if(k==='End'){e.preventDefault();ir(slides.length-1)}
    else if(k==='f'||k==='F'){full()} else if(k==='t'||k==='T'){tIdx()}
  });
})();
</script>
</body></html>"""


if __name__ == "__main__":
    main()
