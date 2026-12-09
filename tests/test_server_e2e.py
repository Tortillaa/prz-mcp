"""Prueba de extremo a extremo: arranca el servidor como lo haría un cliente MCP (stdio)."""

import json
import os
import sys
from pathlib import Path

import anyio
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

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
