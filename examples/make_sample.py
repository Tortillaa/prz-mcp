"""Genera datos de ejemplo ficticios en examples/data/ (facturas.parquet).

Uso: python examples/make_sample.py
"""

from pathlib import Path

import duckdb

OUT_DIR = Path(__file__).resolve().parent / "data"


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    target = (OUT_DIR / "facturas.parquet").as_posix()
    duckdb.execute(
        f"""
        COPY (
            SELECT
                i AS factura_id,
                DATE '2026-01-01' + CAST(i % 300 AS INTEGER) AS fecha,
                ['Proveedor A', 'Proveedor B', 'Proveedor C'][1 + i % 3] AS proveedor,
                round(50 + (i * 37 % 950) + 0.5, 2) AS importe_eur
            FROM range(1, 501) t(i)
        ) TO '{target}' (FORMAT parquet)
        """
    )
    print(f"Datos de ejemplo escritos en {target}")


if __name__ == "__main__":
    main()
