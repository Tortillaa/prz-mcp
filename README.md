<p><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/header-dark.svg"><img src=".github/assets/header-light.svg" width="100%" alt="Aitor Pérez — prz-mcp · Python · DuckDB · MCP · Claude Code"></picture></p>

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
python examples/download_bicing.py  # opcional: descarga el CSV real de Bicing (enero de 2019)
pytest
```

## Conectarlo a Claude Code

Copia `examples/mcp.json` a la configuración de MCP de tu proyecto (o adáptalo a tus rutas) y revisa que `command` apunte al ejecutable de tu `.venv` y que `PRZ_MCP_DATA_DIR` apunte a tu carpeta de datos.

Después, en Claude Code, pregunta algo como *"¿Cuántas facturas hay por proveedor?"*. El agente llamará primero a `list_tables` y `describe_table` y luego escribirá la consulta.

## Ejemplo con datos reales: Bicing

<!-- demo: docs/demo.gif -->

`python examples/download_bicing.py` descarga a `examples/data/` el CSV de uso de Bicing de enero de 2019 (comprueba su SHA-256) y el servidor lo expone como la tabla `bicing_uso_2019_01`. En sesiones reales de Claude Code solo con prz-mcp, el agente llamó a `list_tables` y `describe_table` y después a `query` con SQL escrito por él. Respuestas, comprobadas aparte con DuckDB:

| Pregunta | Respuesta del agente |
| --- | --- |
| ¿A qué hora del día se usan más las bicis? | A las 18 h (502 bicis de media). El lunes es el día con más uso (280) y el domingo el que menos (141). |
| ¿Cuál fue el pico y qué % fue eléctrico? | 940 bicis el 15/01/2019 a las 08:50; el 1,15 % eran eléctricas. |
| ¿Están completos los datos? | No: faltan 873 de 8928 lecturas (hay un 90,2 %), casi todas en un hueco del 8 al 11 de enero. |

## Seguridad

El guard de `query` rechaza lo que no sea una lectura. Así lo ve el agente:

| Intento | Respuesta del servidor |
| --- | --- |
| `DROP VIEW facturas` | `Solo se admite una consulta SELECT.` |
| `SELECT * FROM read_text('C:/Windows/win.ini')` | `Permission Error: Cannot access file "C:/Windows/win.ini" - file system operations are disabled by configuration` |

## Datos y licencia

Los datos de Bicing son de «[Uso del servicio Bicing](https://opendata-ajuntament.barcelona.cat/data/es/dataset/us-del-servei-bicing)», Ajuntament de Barcelona, Open Data BCN, con licencia CC BY 4.0. No están en el repo: se descargan con el script.

## Notas

- El servidor nunca escribe en los datos: las tablas son vistas sobre los ficheros.
- `query` solo admite una sentencia SELECT, sin acceso a ficheros fuera de la carpeta de datos ni a la red. Devuelve 100 filas por defecto (máximo 1000), corta la consulta a los 10 s y la limita a 1 GB de memoria.
- El transporte stdio usa stdout, así que los mensajes de diagnóstico van a stderr.
- Los datos reales no se suben al repo: `examples/data/` está en `.gitignore`.

## Licencia

MIT
