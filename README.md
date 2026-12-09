# prz-mcp

Servidor [MCP](https://modelcontextprotocol.io) de solo lectura para consultar ficheros Parquet y CSV locales desde agentes de IA, como Claude Code.

> Estado: **fase 2** (catálogo, herramientas de exploración y consultas SQL de solo lectura).

## Qué expone

| Herramienta | Para qué sirve |
| --- | --- |
| `list_tables` | Tablas disponibles con su número de filas. |
| `describe_table` | Columnas y tipos de una tabla. |
| `sample_rows` | Unas pocas filas de ejemplo (máximo 20). |
| `query` | Una consulta SQL de solo lectura; devuelve `columns`, `rows` y `truncated` (si había más filas que el límite). |

Cada fichero `.parquet` o `.csv` de la carpeta de datos se convierte en una tabla con el nombre del fichero.

## Puesta en marcha

Requiere Python 3.11 o superior.

```bash
python -m venv .venv
.venv\Scripts\activate          # en Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
python examples/make_sample.py  # genera datos de ejemplo ficticios
pytest
```

## Conectarlo a Claude Code

Copia `examples/mcp.json` a la configuración de MCP de tu proyecto (o adáptalo a tus rutas) y revisa que `command` apunte al ejecutable de tu `.venv` y que `PRZ_MCP_DATA_DIR` apunte a tu carpeta de datos.

Después, en Claude Code, pregunta algo como *"¿Cuántas facturas hay por proveedor?"*. El agente llamará primero a `list_tables` y `describe_table` y luego escribirá la consulta.

## Notas

- El servidor nunca escribe en los datos: las tablas son vistas sobre los ficheros.
- `query` solo admite una sentencia SELECT, sin acceso a ficheros fuera de la carpeta de datos ni a la red. Devuelve 100 filas por defecto (máximo 1000) y corta la consulta a los 10 s.
- El transporte stdio usa stdout, así que los mensajes de diagnóstico van a stderr.
- Los datos reales no se suben al repo: `examples/data/` está en `.gitignore`.

## Licencia

MIT
