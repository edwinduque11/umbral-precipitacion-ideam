"""
Construye el tablero/informe visual (reports/tablero_umbral.html) y las figuras PNG (reports/figuras/)
a partir del almacén DuckDB. Es un HTML estático: se abre en cualquier navegador, sin servidor.
"""
import base64
import html
import json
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
RECORD_OMM_1MIN = 31.2  # mm en 1 minuto, Unionville (Maryland, EE. UU.), 4 jul 1956 (OMM)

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


def linea_umbral(ax, vertical=True):
    if vertical:
        ax.axvline(UMBRAL, color=TEXTO, ls="--", lw=1.2)
        ax.annotate("Umbral SIATA 6 mm/min", (UMBRAL, 0.5), xycoords=("data", "axes fraction"),
                    xytext=(-4, 0), textcoords="offset points", ha="right", va="top", color=TEXTO, fontsize=9)
    else:
        ax.axhline(UMBRAL, color=TEXTO, ls="--", lw=1.2)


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
    linea_umbral(ax)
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
    ax.set_title("Estaciones IDEAM en Antioquia: todas muy por debajo de 6 mm/min", loc="left", color=TEXTO, fontsize=11)
    f4 = guardar(fig, "04_mapa_estaciones")

    def img(p):
        return f'<img src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}" alt="{p.stem}">'

    def tabla(df, cols=None):
        df = df[cols] if cols else df
        h = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
        rows = "".join("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in r) + "</tr>"
                       for r in df.itertuples(index=False))
        return f"<table><thead><tr>{h}</tr></thead><tbody>{rows}</tbody></table>"

    calidad = json.loads((ROOT / "quality" / "resultados_calidad.json").read_text(encoding="utf-8"))["comprobaciones"]
    manif = json.loads((ROOT / "data" / "raw" / "manifiesto_extraccion.json").read_text(encoding="utf-8"))
    fmt = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731

    kpis = [
        (f"{max240[0]:.2f} mm/min", "intensidad máxima en pluviómetros de 10 min (lluvia real)"),
        (f"{100 * max240[0] / UMBRAL:.0f} %", "del umbral alcanza esa lluvia real"),
        (fmt(n_sup6), "registros sobre 6 mm/min: todos del sensor GPRS a las 04 h"),
        (f"{max_valle:.2f} mm/min", "máximo en el Valle de Aburrá (sensor 10 min)"),
        (f"{UMBRAL / RECORD_OMM_1MIN * 100:.0f} %", "del récord mundial de 1 minuto (31,2 mm, OMM) es el umbral"),
    ]
    kpi_html = "".join(f'<div class="kpi"><div class="v">{v}</div><div class="l">{html.escape(l)}</div></div>'
                       for v, l in kpis)

    doc = f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<title>Tablero: evaluación del umbral de 6 mm/min</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#191919}}
h1{{font-size:1.5rem;margin-bottom:4px}} h2{{font-size:1.15rem;margin-top:32px}} .sub{{color:#666}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:20px 0}}
.kpi{{border:1px solid #e6e6e6;border-radius:8px;padding:12px}} .kpi .v{{font-size:1.5rem;font-weight:600}}
.kpi .l{{color:#666;font-size:.85rem}} .grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
img{{max-width:100%}} table{{border-collapse:collapse;font-size:.8rem;width:100%;margin:8px 0}}
th,td{{border-bottom:1px solid #e6e6e6;padding:4px 6px;text-align:left}} th{{background:#f6f6f6}}
.rec{{border-left:4px solid #257de0;background:#f3f8fe;padding:12px 16px}} details{{margin:8px 0}}
@media(max-width:800px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body>
<h1>¿Es adecuado el umbral de 6 mm/min para marcar precipitación "dudosa"?</h1>
<div class="sub">Proyecto integrador BI · Ana María Gutiérrez, José Luis Quintero, Edwin Duque ·
Fuente: IDEAM, Precipitación (datos.gov.co, s54a-sgyg, CC BY-SA 4.0) · Antioquia, {str(fct_n[2])[:10]} a {str(fct_n[3])[:10]}
· {fmt(fct_n[0])} observaciones de {fct_n[4]} estaciones · extracción {manif['fecha_extraccion_utc'][:10]}</div>
<div class="kpis">{kpi_html}</div>

<h2>Recomendación</h2>
<div class="rec">
<p><b>Mantener 6 mm/min como umbral de dato dudoso, pero cambiar su justificación</b> y agregar una regla
complementaria para los sensores de alta frecuencia. No se recomienda regionalizar.</p>
<ul>
<li><b>La lluvia real queda lejos del umbral.</b> En los pluviómetros de 10 minutos (sensor 0240, {fct_n[4]} estaciones)
la intensidad máxima fue {max240[0]:.2f} mm/min ({100 * max240[0] / UMBRAL:.0f} % del umbral) y el percentil 99,9 de los
intervalos con lluvia fue {max240[1]:.2f} mm/min. El umbral no descarta tormentas reales.</li>
<li><b>Lo que supera 6 mm/min son errores.</b> Los {n_sup6} registros por encima del umbral salen todos del sensor GPRS
(0257) de dos aeropuertos (Olaya Herrera y José María Córdova), entre las 04:00 y las 04:22, y
{int(((cruce.supera_umbral_siata) & (cruce.mm_otro_sensor_30min == 0)).sum())} de ellos no tienen ni una gota en el pluviómetro
vecino de la misma estación en ±30 minutos. El umbral está cumpliendo su función: atrapa errores, no lluvia.</li>
<li><b>Ajuste de argumento:</b> 6 mm/min no es "físicamente imposible" (el récord mundial de 1 minuto es 31,2 mm, OMM).
Se sostiene porque supera con amplio margen todo lo observado en Antioquia y porque, en pluviómetros de balancín,
esa tasa suele estar en el límite del rango de medición (confirmar con la ficha técnica de los sensores SIATA).</li>
<li><b>Regla complementaria:</b> en sensores de 1-2 minutos, marcar para revisión los picos aislados &gt; 3 mm/min
(sin lluvia antes ni después y sin respaldo de un sensor vecino). En estos datos habría atrapado
{int(((~cruce.supera_umbral_siata) & (cruce.mm_otro_sensor_30min == 0)).sum())} errores más que hoy pasan como válidos.</li>
</ul></div>

<h2>Indicadores</h2>
<div class="grid"><div>{img(f1)}</div><div>{img(f4)}</div><div>{img(f2)}</div><div>{img(f3)}</div></div>

<h2>Pregunta 2: ¿picos aislados o tormentas?</h2>
<p>Registros con intensidad ≥ 1 mm/min, clasificados con LAG/LEAD según si hubo lluvia en el intervalo anterior o siguiente.</p>
{tabla(picos)}
<details><summary>Los 20 intervalos más intensos</summary>{tabla(top)}</details>
<details><summary>Sensibilidad del umbral (tabla)</summary>{tabla(sens)}</details>
<details><summary>Distribución por estación (tabla del mart)</summary>{tabla(mart, ['nombre_estacion','municipio','sensor_key','n_observaciones','n_con_lluvia','max_valor_intervalo_mm','max_intensidad_mm_min','p99_lluvia_mm_min','p999_lluvia_mm_min','n_supera_3_mm_min','n_supera_6_mm_min'])}</details>

<h2>Validación cruzada entre sensores de la misma estación</h2>
<p>Registros &gt; 3 mm/min en estaciones con dos sensores, y lluvia que marcó el otro sensor en ±30 min.</p>
{tabla(cruce, ['nombre_estacion','sensor_key','fecha_observacion','valor_mm','intensidad_mm_min','mm_otro_sensor_30min','veredicto'])}

<h2>Reconciliación y calidad</h2>
{tabla(recon)}
{tabla(__import__('pandas').DataFrame(calidad)[['dimension','comprobacion','valor','criterio','resultado']])}

<h2>Limitaciones</h2>
<ul>
<li>Periodo corto (≈3 años) y solo estaciones IDEAM activas en noviembre de 2026; no incluye la red SIATA.</li>
<li>Los datos del IDEAM ya pasaron un control de calidad básico (la ficha del dataset dice que se corrigieron o
eliminaron valores). Ningún registro supera ~30 mm, lo que sugiere un tope en ese control: con el sensor de 10 minutos
no se puede observar más de ~3 mm/min. Conviene repetir el análisis con datos crudos del SIATA.</li>
<li>El 12,5 % de las filas de la API son duplicados exactos (se eliminan en staging) y la mitad de las series tiene
completitud menor al 80 %.</li>
<li>El sensor 0240 acumula cada 10 minutos: la intensidad es un promedio de 10 minutos y subestima picos de 1 minuto.
El sensor 0257 (≈2 min) solo está en 2 estaciones. Los datos son del IDEAM, no de la red SIATA: la conclusión se
extrapola a los sensores SIATA.</li>
<li>Para la decisión final, validar con la ficha técnica de los pluviómetros SIATA (rango máximo de medición).</li>
</ul>
<p class="sub">Generado {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC por reports/build_report.py</p>
</body></html>"""
    (ROOT / "reports" / "tablero_umbral.html").write_text(doc, encoding="utf-8")
    print("tablero escrito en reports/tablero_umbral.html")


if __name__ == "__main__":
    main()
