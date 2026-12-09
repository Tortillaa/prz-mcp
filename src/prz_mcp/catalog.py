"""Catálogo de tablas: cada fichero Parquet o CSV de una carpeta se expone como una vista de DuckDB.

Solo se consultan las tablas que este catálogo conoce. Los nombres nunca se construyen
a partir de texto que llega del cliente, así que no hay inyección por nombre de tabla.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import duckdb

from .guard import check_select

READERS = {
    ".parquet": "read_parquet",
    ".csv": "read_csv",
}

MAX_SAMPLE_ROWS = 20
DEFAULT_SAMPLE_ROWS = 5

DEFAULT_QUERY_ROWS = 100
MAX_QUERY_ROWS = 1000
QUERY_TIMEOUT_SECONDS = 10


def _quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _quote_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


class Catalog:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir).resolve()
        if not self.data_dir.is_dir():
            raise ValueError(f"La carpeta de datos no existe: {self.data_dir}")

        self._con = duckdb.connect(":memory:")
        self._files: dict[str, Path] = {}

        for path in sorted(self.data_dir.iterdir()):
            reader = READERS.get(path.suffix.lower())
            if not path.is_file() or reader is None:
                continue
            name = path.stem
            self._files[name] = path
            self._con.execute(
                f"CREATE VIEW {_quote_identifier(name)} AS "
                f"SELECT * FROM {reader}({_quote_literal(path.as_posix())})"
            )

        # Bloquea la conexión: ni un SELECT válido puede leer fuera de la carpeta, ir a la red
        # ni volver a cambiar la configuración.
        self._con.execute("SET allowed_directories=[?]", [self.data_dir.as_posix() + "/"])
        self._con.execute("SET enable_external_access=false")
        self._con.execute("SET lock_configuration=true")

    def table_names(self) -> list[str]:
        return list(self._files)

    def list_tables(self) -> list[dict[str, Any]]:
        result = []
        for name in self._files:
            (rows,) = self._con.execute(f"SELECT count(*) FROM {_quote_identifier(name)}").fetchone()
            result.append({"name": name, "rows": rows})
        return result

    def describe_table(self, name: str) -> list[dict[str, str]]:
        self._check_table(name)
        rows = self._con.execute(f"DESCRIBE {_quote_identifier(name)}").fetchall()
        return [{"column": col, "type": col_type} for col, col_type, *_ in rows]

    def sample_rows(self, name: str, limit: int = DEFAULT_SAMPLE_ROWS) -> list[dict[str, Any]]:
        self._check_table(name)
        limit = max(1, min(int(limit), MAX_SAMPLE_ROWS))
        cursor = self._con.execute(f"SELECT * FROM {_quote_identifier(name)} LIMIT ?", [limit])
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, _jsonable(row))) for row in cursor.fetchall()]

    def query(self, sql: str, limit: int = DEFAULT_QUERY_ROWS) -> dict[str, Any]:
        check_select(sql)
        if int(limit) < 1:
            raise ValueError("limit debe ser al menos 1.")
        limit = min(int(limit), MAX_QUERY_ROWS)
        timer = threading.Timer(QUERY_TIMEOUT_SECONDS, self._con.interrupt)
        timer.start()
        try:
            cursor = self._con.execute(sql)
            rows = cursor.fetchmany(limit + 1)
        except duckdb.InterruptException as exc:
            raise ValueError(f"La consulta superó el tiempo máximo de {QUERY_TIMEOUT_SECONDS} s.") from exc
        except duckdb.Error as exc:
            raise ValueError(str(exc)) from exc
        finally:
            timer.cancel()
        return {
            "columns": [desc[0] for desc in cursor.description],
            "rows": [_jsonable(row) for row in rows[:limit]],
            "truncated": len(rows) > limit,
        }

    def _check_table(self, name: str) -> None:
        if name not in self._files:
            known = ", ".join(sorted(self._files)) or "ninguna"
            raise ValueError(f"Tabla desconocida: {name!r}. Tablas disponibles: {known}")


def _jsonable(row: tuple[Any, ...]) -> list[Any]:
    """Convierte valores que JSON no admite (fechas, decimales, binarios) en texto."""
    out = []
    for value in row:
        if value is None or isinstance(value, (str, int, float, bool)):
            out.append(value)
        else:
            out.append(str(value))
    return out
