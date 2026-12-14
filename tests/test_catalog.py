import threading
from datetime import datetime, timezone

import duckdb
import pytest

from prz_mcp.catalog import MEMORY_LIMIT, Catalog


@pytest.fixture
def data_dir(tmp_path):
    """Carpeta con un Parquet y un CSV de prueba."""
    parquet = (tmp_path / "facturas.parquet").as_posix()
    duckdb.execute(
        f"COPY (SELECT i AS id, 'Proveedor ' || (i % 3) AS proveedor, i * 10.5 AS importe "
        f"FROM range(1, 26) t(i)) TO '{parquet}' (FORMAT parquet)"
    )
    (tmp_path / "clientes.csv").write_text("id,nombre\n1,Ana\n2,Luis\n", encoding="utf-8")
    (tmp_path / "notas.txt").write_text("no es una tabla", encoding="utf-8")
    return tmp_path


def test_lists_only_supported_files(data_dir):
    catalog = Catalog(data_dir)
    assert catalog.table_names() == ["clientes", "facturas"]


def test_list_tables_reports_row_counts(data_dir):
    tables = {t["name"]: t["rows"] for t in Catalog(data_dir).list_tables()}
    assert tables == {"clientes": 2, "facturas": 25}


def test_describe_table_returns_columns(data_dir):
    columns = Catalog(data_dir).describe_table("facturas")
    assert [c["column"] for c in columns] == ["id", "proveedor", "importe"]


def test_sample_rows_respects_limit(data_dir):
    rows = Catalog(data_dir).sample_rows("facturas", limit=3)
    assert len(rows) == 3
    assert set(rows[0]) == {"id", "proveedor", "importe"}


def test_sample_rows_caps_large_limits(data_dir):
    rows = Catalog(data_dir).sample_rows("facturas", limit=1000)
    assert len(rows) == 20


def test_unknown_table_is_rejected(data_dir):
    with pytest.raises(ValueError, match="Tabla desconocida"):
        Catalog(data_dir).describe_table("no_existe")


def test_table_name_is_not_interpreted_as_sql(data_dir):
    with pytest.raises(ValueError, match="Tabla desconocida"):
        Catalog(data_dir).sample_rows('facturas"; DROP TABLE facturas; --')


def test_missing_directory_fails_clearly(tmp_path):
    with pytest.raises(ValueError, match="no existe"):
        Catalog(tmp_path / "nada")


# --- query ---

REJECTED = [
    "DROP VIEW numeros",
    "INSERT INTO numeros VALUES (1, 2)",
    "ATTACH 'otra.db'",
    "COPY numeros TO 'x.csv'",
    "SET threads=1",
    "PRAGMA version",
    "CREATE TABLE y AS SELECT 1",
    "SELECT 1; DROP VIEW numeros",
]


@pytest.fixture
def numeros(tmp_path):
    """Carpeta con la tabla numeros (id 1..10, doble = 2 * id)."""
    data = tmp_path / "datos"
    data.mkdir()
    duckdb.execute(
        f"COPY (SELECT i AS id, i * 2 AS doble FROM range(1, 11) t(i)) "
        f"TO '{(data / 'numeros.parquet').as_posix()}' (FORMAT parquet)"
    )
    return Catalog(data)


def test_query_returns_columns_rows_and_truncated(numeros):
    assert numeros.query("SELECT sum(doble) AS total FROM numeros") == {
        "columns": ["total"],
        "rows": [[110]],
        "truncated": False,
    }


def test_query_accepts_with_and_from_first(numeros):
    assert numeros.query("WITH x AS (SELECT * FROM numeros) SELECT count(*) FROM x")["rows"] == [[10]]
    assert len(numeros.query("FROM numeros LIMIT 1")["rows"]) == 1


@pytest.mark.parametrize("sql", REJECTED)
def test_query_rejects_anything_but_one_select(numeros, sql):
    with pytest.raises(ValueError, match="Solo se admite una consulta SELECT"):
        numeros.query(sql)
    assert numeros.query("SELECT count(*) FROM numeros")["rows"] == [[10]]


def test_query_cannot_read_outside_data_dir(numeros, tmp_path):
    secret = tmp_path / "fuera" / "secreto.txt"
    secret.parent.mkdir()
    secret.write_text("secreto", encoding="utf-8")
    with pytest.raises(ValueError, match="Permission Error"):
        numeros.query(f"SELECT content FROM read_text('{secret.as_posix()}')")
    with pytest.raises(ValueError, match="Permission Error"):
        numeros.query("SELECT * FROM read_csv('https://example.com/a.csv')")
    with pytest.raises(ValueError):
        numeros.query("SET enable_external_access=true")


def test_query_cannot_read_sibling_dir_sharing_prefix(numeros, tmp_path):
    sibling = tmp_path / "datos2"
    sibling.mkdir()
    (sibling / "x.csv").write_text("a\n1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Permission Error"):
        numeros.query(f"SELECT * FROM read_csv('{(sibling / 'x.csv').as_posix()}')")


def test_query_row_limits(numeros):
    default = numeros.query("SELECT * FROM range(5000)")
    assert len(default["rows"]) == 100 and default["truncated"]
    capped = numeros.query("SELECT * FROM range(5000)", limit=5000)
    assert len(capped["rows"]) == 1000 and capped["truncated"]
    exact = numeros.query("SELECT * FROM range(1000)", limit=1000)
    assert len(exact["rows"]) == 1000 and not exact["truncated"]
    small = numeros.query("SELECT * FROM numeros")
    assert len(small["rows"]) == 10 and not small["truncated"]


@pytest.mark.parametrize("limit", [0, -5])
def test_query_rejects_limit_below_one(numeros, limit):
    with pytest.raises(ValueError, match="limit debe ser al menos 1"):
        numeros.query("SELECT 1", limit=limit)


def test_connection_configuration_is_locked(numeros):
    # Sin el guard: solo SET lock_configuration=true da este error.
    with pytest.raises(duckdb.Error, match="configuration has been locked"):
        numeros._con.execute("SET enable_external_access=true")


def test_query_times_out_and_connection_still_works(numeros, monkeypatch):
    monkeypatch.setattr("prz_mcp.catalog.QUERY_TIMEOUT_SECONDS", 0.5)
    with pytest.raises(ValueError, match="tiempo máximo"):
        numeros.query("SELECT count(*) FROM range(10000000000)")
    assert numeros.query("SELECT count(*) FROM numeros")["rows"] == [[10]]


def test_query_timeout_only_interrupts_its_own_call(numeros, monkeypatch):
    monkeypatch.setattr("prz_mcp.catalog.QUERY_TIMEOUT_SECONDS", 0.5)
    errors = []

    def slow():
        try:
            numeros.query("SELECT count(*) FROM range(10000000000)")
        except ValueError as exc:
            errors.append(str(exc))

    worker = threading.Thread(target=slow)
    worker.start()
    while worker.is_alive():
        assert numeros.query("SELECT count(*) FROM numeros")["rows"] == [[10]]
    worker.join()
    assert len(errors) == 1 and "tiempo máximo" in errors[0]


def test_query_memory_limit_is_set(numeros):
    expected = duckdb.connect()
    expected.execute(f"SET memory_limit='{MEMORY_LIMIT}'")
    (want,) = expected.execute("SELECT current_setting('memory_limit')").fetchone()
    assert numeros.query("SELECT current_setting('memory_limit') AS m")["rows"] == [[want]]
    with pytest.raises(ValueError):
        numeros.query("SET memory_limit='8GB'")


def test_query_out_of_memory_and_connection_still_works(tmp_path, monkeypatch):
    monkeypatch.setattr("prz_mcp.catalog.MEMORY_LIMIT", "20MB")
    catalog = Catalog(tmp_path)
    with pytest.raises(ValueError, match="memoria.*20MB"):
        catalog.query("SELECT list(i) FROM range(50000000) t(i)")
    assert catalog.query("SELECT 1 AS x")["rows"] == [[1]]


# --- TIMESTAMPTZ (necesita tzdata en Windows) ---

UTC_10 = datetime(2019, 1, 1, 10, tzinfo=timezone.utc)


@pytest.fixture
def eventos(tmp_path):
    (tmp_path / "eventos.csv").write_text("id,ts\n1,2019-01-01 10:00:00+00\n", encoding="utf-8")
    return Catalog(tmp_path)


def test_sample_rows_reads_timestamptz(eventos):
    ts = eventos.sample_rows("eventos")[0]["ts"]
    assert isinstance(ts, str)
    assert datetime.fromisoformat(ts) == UTC_10


def test_query_reads_timestamptz(eventos):
    ts = eventos.query("SELECT ts FROM eventos")["rows"][0][0]
    assert isinstance(ts, str)
    assert datetime.fromisoformat(ts) == UTC_10
