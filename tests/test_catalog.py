import duckdb
import pytest

from prz_mcp.catalog import Catalog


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
