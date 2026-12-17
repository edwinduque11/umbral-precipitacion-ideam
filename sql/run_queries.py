"""Ejecuta las consultas de sql/ contra el almacén DuckDB y guarda cada resultado en reports/resultados/."""
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "warehouse" / "umbral.duckdb"
OUT = ROOT / "reports" / "resultados"


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)
    for f in sorted((ROOT / "sql").glob("*.sql")):
        df = con.sql(f.read_text(encoding="utf-8")).df()
        df.to_csv(OUT / f"{f.stem}.csv", index=False)
        print(f"\n=== {f.name} ({len(df)} filas)")
        print(df.head(25).to_string(index=False))
    con.close()


if __name__ == "__main__":
    sys.exit(main())
