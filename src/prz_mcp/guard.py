"""Guard de SQL: solo deja pasar una única sentencia SELECT (deny by default)."""

from __future__ import annotations

import duckdb


def check_select(sql: str) -> None:
    """Lanza ValueError salvo que `sql` sea exactamente una sentencia SELECT (incluye WITH, FROM t, SUMMARIZE)."""
    try:
        statements = duckdb.extract_statements(sql)
    except duckdb.Error as exc:
        raise ValueError(f"SQL no válido: {exc}") from exc
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("Solo se admite una consulta SELECT.")
