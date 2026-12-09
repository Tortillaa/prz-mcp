"""Prueba de extremo a extremo: arranca el servidor como lo haría un cliente MCP (stdio)."""

import json
import os
import sys
from pathlib import Path

import anyio
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from test_catalog import REJECTED

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def data_dir(tmp_path):
    import duckdb

    duckdb.execute(
        f"COPY (SELECT i AS id, i * 2 AS doble FROM range(1, 11) t(i)) "
        f"TO '{(tmp_path / 'numeros.parquet').as_posix()}' (FORMAT parquet)"
    )
    return tmp_path


def _params(data_dir: Path) -> StdioServerParameters:
    env = {**os.environ, "PRZ_MCP_DATA_DIR": str(data_dir)}
    return StdioServerParameters(command=sys.executable, args=["-m", "prz_mcp.server"], env=env, cwd=str(ROOT))


async def _run(data_dir: Path):
    async with stdio_client(_params(data_dir)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            listed = await session.call_tool("list_tables", {})
            sample = await session.call_tool("sample_rows", {"table": "numeros", "limit": 2})
            unknown = await session.call_tool("describe_table", {"table": "nope"})
            return tools, listed, sample, unknown


def test_server_exposes_tools_over_stdio(data_dir):
    tools, listed, sample, unknown = anyio.run(_run, data_dir)

    names = {t.name for t in tools.tools}
    assert {"list_tables", "describe_table", "sample_rows"} <= names

    assert not listed.is_error
    assert "numeros" in listed.content[0].text

    assert not sample.is_error
    assert '"doble"' in sample.content[0].text or "doble" in sample.content[0].text

    assert unknown.is_error
    assert "Tabla desconocida" in unknown.content[0].text


async def _run_queries(data_dir: Path):
    async with stdio_client(_params(data_dir)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            total = await session.call_tool("query", {"sql": "SELECT sum(doble) AS total FROM numeros"})
            rejected = [await session.call_tool("query", {"sql": sql}) for sql in REJECTED]
            zero = await session.call_tool("query", {"sql": "SELECT 1", "limit": 0})
            after = await session.call_tool("query", {"sql": "SELECT count(*) AS n FROM numeros"})
            return total, rejected, zero, after


def test_query_over_stdio(data_dir):
    total, rejected, zero, after = anyio.run(_run_queries, data_dir)

    assert not total.is_error
    assert json.loads(total.content[0].text) == {"columns": ["total"], "rows": [[110]], "truncated": False}

    for result in rejected:
        assert result.is_error
        assert "Solo se admite una consulta SELECT" in result.content[0].text

    assert len(rejected) == 8
    assert zero.is_error
    assert "limit debe ser al menos 1" in zero.content[0].text

    assert json.loads(after.content[0].text)["rows"] == [[10]]
