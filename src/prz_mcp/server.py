"""Punto de entrada del servidor MCP.

Importante: el transporte stdio usa stdout para hablar con el cliente. Nunca hagas print()
aquí; los mensajes de diagnóstico van a stderr.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .catalog import Catalog

DATA_DIR_ENV = "PRZ_MCP_DATA_DIR"

mcp = MCPServer(
    "prz-mcp",
    instructions=(
        "Acceso de solo lectura a ficheros Parquet y CSV locales. "
        "Antes de escribir SQL, llama a list_tables y describe_table."
    ),
)

_catalog: Catalog | None = None

T = TypeVar("T")


def get_catalog() -> Catalog:
    """Carga el catálogo la primera vez que hace falta, desde PRZ_MCP_DATA_DIR."""
    global _catalog
    if _catalog is None:
        raw = os.environ.get(DATA_DIR_ENV)
        if not raw:
            raise ToolError(f"Define la variable {DATA_DIR_ENV} con la carpeta de datos.")
        _catalog = Catalog(Path(raw))
        print(f"prz-mcp: {len(_catalog.table_names())} tablas en {_catalog.data_dir}", file=sys.stderr)
    return _catalog


def _user_errors(call: Callable[[], T]) -> T:
    """Los ValueError del catálogo son errores que el agente puede corregir: se devuelven con su mensaje."""
    try:
        return call()
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool()
def list_tables() -> list[dict[str, Any]]:
    """Lista las tablas disponibles con su número de filas."""
    return _user_errors(lambda: get_catalog().list_tables())


@mcp.tool()
def describe_table(table: str) -> list[dict[str, str]]:
    """Devuelve las columnas de una tabla y su tipo. Úsalo antes de escribir SQL sobre ella."""
    return _user_errors(lambda: get_catalog().describe_table(table))


@mcp.tool()
def sample_rows(table: str, limit: int = 5) -> list[dict[str, Any]]:
    """Devuelve unas pocas filas de ejemplo de una tabla (máximo 20)."""
    return _user_errors(lambda: get_catalog().sample_rows(table, limit))


@mcp.tool()
def query(sql: str, limit: int = 100) -> dict[str, Any]:
    """Ejecuta una única consulta SELECT de solo lectura sobre las tablas (máximo 1000 filas, 10 s).

    Devuelve {"columns", "rows", "truncated"}; truncated indica que había más filas que `limit`.
    """
    return _user_errors(lambda: get_catalog().query(sql, limit))


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
