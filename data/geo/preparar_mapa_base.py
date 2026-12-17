"""
Prepara el mapa base de Antioquia (límites municipales) que usa el tablero.

Fuente: DANE, Marco Geoestadístico Nacional 2018 (MGN2018_MPIO_POLITICO), versión simplificada en GeoJSON
publicada en https://github.com/caticoa3/colombia_mapa (archivo co_2018_MGN_MPIO_POLITICO.geojson).

Uso:
    python data/geo/preparar_mapa_base.py RUTA/co_2018_MGN_MPIO_POLITICO.geojson
Escribe data/geo/antioquia_municipios.geojson (solo Antioquia, coordenadas a 4 decimales ~ 11 m).
"""
import json
import sys
from pathlib import Path

VALLE = {"05001", "05088", "05360", "05266", "05631", "05380", "05129", "05212", "05308", "05079"}


def redondear(coords):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], 4), round(coords[1], 4)]
    return [redondear(c) for c in coords]


def main(origen: str) -> None:
    d = json.loads(Path(origen).read_text(encoding="utf-8"))
    feats = []
    for f in d["features"]:
        p = f["properties"]
        if str(p.get("DPTO_CCDGO")) != "05":
            continue
        feats.append({
            "type": "Feature",
            "properties": {"codigo": p["MPIO_CCNCT"], "municipio": p["MPIO_CNMBR"].title(),
                           "valle_aburra": p["MPIO_CCNCT"] in VALLE},
            "geometry": {"type": f["geometry"]["type"], "coordinates": redondear(f["geometry"]["coordinates"])},
        })
    out = {"type": "FeatureCollection",
           "fuente": "DANE MGN 2018 (MPIO_POLITICO), simplificado; github.com/caticoa3/colombia_mapa",
           "features": feats}
    dest = Path(__file__).with_name("antioquia_municipios.geojson")
    dest.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(feats)} municipios -> {dest} ({dest.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main(sys.argv[1])
