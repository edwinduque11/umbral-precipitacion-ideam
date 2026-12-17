"""
Ingesta del dataset "Precipitación" del IDEAM (datos.gov.co, id s54a-sgyg) con la API Socrata (SoQL).

Por qué así:
- Las consultas agregadas o con rangos largos hacen timeout en el servidor. Por eso la
  extracción se parte en bloques de (estación x mes) y cada bloque se pagina con
  $limit/$offset ordenando por :id (orden estable y barato para Socrata).
- Cada bloque se guarda como CSV en data/raw/ (copia local reproducible). Si un bloque ya
  existe se salta, así la ingesta se puede reanudar sin repetir descargas.
- Los errores (HTTP 5xx, 429, timeouts) se reintentan con espera exponencial. Los bloques
  que fallan después de los reintentos quedan registrados en el manifiesto.
- El token de aplicación es opcional y se lee de la variable de entorno SOCRATA_APP_TOKEN.
  Nunca se escribe en el repositorio.

Uso:
    python ingestion/extract_ideam.py --start 2024-01 --end 2026-11 --departamento Antioquia
    # prueba corta (1 estación, 1 mes, carpeta aparte):
    python ingestion/extract_ideam.py --start 2026-11 --end 2026-11 --estaciones 0027010810 --raw-dir data/raw_prueba
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

DATASET_ID = "s54a-sgyg"
BASE = f"https://www.datos.gov.co/resource/{DATASET_ID}"
PAGE_SIZE = 50_000
MAX_RETRIES = 5
TIMEOUT_S = 120
FIELDS = ["codigoestacion", "codigosensor", "fechaobservacion", "valorobservado"]

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
log = logging.getLogger("ingesta")


def session() -> requests.Session:
    s = requests.Session()
    s.headers["Accept"] = "text/csv"
    token = os.getenv("SOCRATA_APP_TOKEN")
    if token:
        s.headers["X-App-Token"] = token
    return s


def get_with_retry(s: requests.Session, url: str, params: dict) -> requests.Response:
    """GET con reintentos y espera exponencial (2, 4, 8, 16, 32 s)."""
    last_err: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = s.get(url, params=params, timeout=TIMEOUT_S)
            if r.status_code == 200:
                return r
            if r.status_code in (429, 500, 502, 503, 504):
                last_err = RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
            else:  # 4xx de consulta mal formada: no tiene sentido reintentar
                r.raise_for_status()
        except (requests.Timeout, requests.ConnectionError) as e:
            last_err = e
        wait = 2 ** attempt
        log.warning("intento %s/%s falló (%s); reintento en %ss", attempt, MAX_RETRIES, last_err, wait)
        time.sleep(wait)
    raise RuntimeError(f"falló tras {MAX_RETRIES} intentos: {last_err}")


def fetch_catalog(s: requests.Session, departamento: str, desde: str) -> list[dict]:
    """Catálogo de estaciones y sensores con datos desde `desde` (una sola consulta agrupada)."""
    params = {
        "$select": "codigoestacion,codigosensor,nombreestacion,departamento,municipio,"
                   "zonahidrografica,latitud,longitud,descripcionsensor,unidadmedida,count(*) as n",
        "$where": f"departamento='{departamento}' AND fechaobservacion >= '{desde}'",
        "$group": "codigoestacion,codigosensor,nombreestacion,departamento,municipio,"
                  "zonahidrografica,latitud,longitud,descripcionsensor,unidadmedida",
        "$limit": 5000,
    }
    r = get_with_retry(s, f"{BASE}.json", params)
    return r.json()


def months(start: str, end: str) -> list[str]:
    y, m = map(int, start.split("-"))
    ye, me = map(int, end.split("-"))
    out = []
    while (y, m) <= (ye, me):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def month_bounds(ym: str) -> tuple[str, str]:
    y, m = map(int, ym.split("-"))
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    return f"{y:04d}-{m:02d}-01T00:00:00", f"{ny:04d}-{nm:02d}-01T00:00:00"


def fetch_block(s: requests.Session, estacion: str, ym: str) -> dict:
    """Descarga un bloque estación x mes, paginando. Devuelve una entrada del manifiesto."""
    out = RAW_DIR / f"estacion={estacion}" / f"{ym}.csv"
    if out.exists():
        with out.open(encoding="utf-8") as f:
            n = sum(1 for _ in f) - 1
        return {"estacion": estacion, "mes": ym, "filas": n, "paginas": 0, "estado": "cache"}
    ini, fin = month_bounds(ym)
    rows: list[list[str]] = []
    offset, pages = 0, 0
    try:
        while True:
            params = {
                "$select": ",".join(FIELDS),
                "$where": f"codigoestacion='{estacion}' AND fechaobservacion >= '{ini}' "
                          f"AND fechaobservacion < '{fin}'",
                "$order": ":id",
                "$limit": PAGE_SIZE,
                "$offset": offset,
            }
            r = get_with_retry(s, f"{BASE}.csv", params)
            page = list(csv.reader(io.StringIO(r.text)))[1:]  # sin encabezado
            rows.extend(page)
            pages += 1
            if len(page) < PAGE_SIZE:
                break
            offset += PAGE_SIZE
    except Exception as e:  # noqa: BLE001 - se registra y la ingesta sigue con otros bloques
        log.error("bloque %s %s falló: %s", estacion, ym, e)
        return {"estacion": estacion, "mes": ym, "filas": 0, "paginas": pages, "estado": f"error: {e}"}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        w.writerows(rows)
    tmp.replace(out)  # escritura atómica: un bloque a medias nunca queda como "cache"
    return {"estacion": estacion, "mes": ym, "filas": len(rows), "paginas": pages, "estado": "ok"}


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    global RAW_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2024-01", help="primer mes YYYY-MM")
    ap.add_argument("--end", default="2026-11", help="último mes YYYY-MM")
    ap.add_argument("--departamento", default="Antioquia")
    ap.add_argument("--catalogo-desde", default="2026-11-15T00:00:00",
                    help="ventana para descubrir estaciones activas")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--estaciones", nargs="*", default=None,
                    help="limitar a estos códigos (prueba corta), p. ej. --estaciones 0027010810")
    ap.add_argument("--raw-dir", default=str(RAW_DIR),
                    help="carpeta de salida (para una prueba usa otra, p. ej. data/raw_prueba)")
    args = ap.parse_args()
    RAW_DIR = Path(args.raw_dir).resolve()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    s = session()
    extraido = datetime.now(timezone.utc).isoformat(timespec="seconds")

    cat_path = RAW_DIR / "catalogo_estaciones.json"
    if cat_path.exists():
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
    else:
        catalog = fetch_catalog(s, args.departamento, args.catalogo_desde)
        cat_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")
    estaciones = sorted({c["codigoestacion"] for c in catalog})
    if args.estaciones:
        estaciones = [e for e in estaciones if e in set(args.estaciones)]
    log.info("%s estaciones, %s sensores en el catálogo", len(estaciones), len(catalog))

    previo = {}
    man_path = RAW_DIR / "manifiesto_extraccion.json"
    if man_path.exists():
        previo = {(d["estacion"], d["mes"]): d.get("extraido_utc", json.loads(man_path.read_text(encoding="utf-8"))
                  ["fecha_extraccion_utc"]) for d in json.loads(man_path.read_text(encoding="utf-8"))["detalle"]}

    tareas = [(e, ym) for e in estaciones for ym in months(args.start, args.end)]
    manifest = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(fetch_block, s, e, ym): (e, ym) for e, ym in tareas}
        for i, f in enumerate(as_completed(futs), 1):
            d = f.result()
            d["extraido_utc"] = previo.get((d["estacion"], d["mes"]), extraido) if d["estado"] == "cache" else extraido
            manifest.append(d)
            if i % 50 == 0:
                log.info("%s/%s bloques", i, len(tareas))

    manifest.sort(key=lambda d: (d["estacion"], d["mes"]))
    resumen = {
        "fuente": "IDEAM - Precipitación (datos.gov.co)",
        "dataset_id": DATASET_ID,
        "endpoint": f"{BASE}.csv",
        "licencia": "CC BY-SA 4.0",
        "fecha_extraccion_utc": min(m["extraido_utc"] for m in manifest),
        "ultima_ejecucion_utc": extraido,
        "parametros": vars(args),
        "bloques": len(manifest),
        "bloques_error": sum(m["estado"].startswith("error") for m in manifest),
        "filas_totales": sum(m["filas"] for m in manifest),
        "detalle": manifest,
    }
    (RAW_DIR / "manifiesto_extraccion.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("listo: %s filas, %s bloques con error", resumen["filas_totales"], resumen["bloques_error"])
    if resumen["bloques_error"]:
        raise SystemExit(1)  # el DAG lo marca como fallido; volver a correr reanuda solo lo faltante


if __name__ == "__main__":
    main()
