<p><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/header-dark.svg"><img src=".github/assets/header-light.svg" width="100%" alt="Aitor Pérez — prz-mcp · Python · DuckDB · MCP · Claude Code"></picture></p>

A read-only [MCP](https://modelcontextprotocol.io) server that lets AI agents such as Claude Code query local Parquet and CSV files.

> Status: **phase 2** (catalogue, exploration tools and read-only SQL queries).

## What it exposes

| Tool | What it does |
| --- | --- |
| `list_tables` | Lists the available tables and their row counts. |
| `describe_table` | Shows a table's columns and types. |
| `sample_rows` | Returns a handful of sample rows (20 at most). |
| `query` | Runs a read-only SQL query and returns `columns`, `rows` and `truncated` (whether there were more rows than the limit). |

Every `.parquet` or `.csv` file in the data folder becomes a table named after the file.

## Getting started

Requires Python 3.11 or later.

```bash
python -m venv .venv
.venv\Scripts\activate          # on Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
python examples/make_sample.py  # generates made-up sample data
python examples/download_bicing.py  # optional: downloads the real Bicing CSV (January 2019)
pytest
```

## Connecting it to Claude Code

Copy `examples/mcp.json` into your project's MCP configuration (or adapt it to your paths). Make sure `command` points to the executable in your `.venv` and `PRZ_MCP_DATA_DIR` to your data folder.

Then ask Claude Code something like *"How many invoices are there per supplier?"*. The agent will call `list_tables` and `describe_table` first, then write the query itself.

## A real-world example: Bicing

<!-- demo: docs/demo.gif -->

Bicing is Barcelona's public bike-sharing service. `python examples/download_bicing.py` downloads its usage CSV for January 2019 into `examples/data/` (and verifies its SHA-256), and the server exposes it as the `bicing_uso_2019_01` table. In real Claude Code sessions with nothing but prz-mcp, the agent called `list_tables` and `describe_table`, then `query` with SQL it had written on its own. These are its answers, checked separately with DuckDB:

| Question | The agent's answer |
| --- | --- |
| What time of day are the bikes used most? | At 18:00 (502 bikes on average). Monday is the busiest day (280) and Sunday the quietest (141). |
| When was the peak, and what share of usage was electric? | 940 bikes on 15 January 2019 at 08:50. Over the whole month, 1.15% of the bikes in use were electric. |
| Is the data complete? | No: 873 of 8,928 readings are missing (90.2% are there), almost all of them in a gap from 8 to 11 January. |

## Security

The guard on `query` rejects anything that isn't a read. This is what the agent sees:

| Attempt | Server response |
| --- | --- |
| `DROP VIEW facturas` | `Solo se admite una consulta SELECT.` (only SELECT queries are allowed) |
| `SELECT * FROM read_text('C:/Windows/win.ini')` | `Permission Error: Cannot access file "C:/Windows/win.ini" - file system operations are disabled by configuration` |

## Data and licensing

The Bicing data comes from "[Uso del servicio Bicing](https://opendata-ajuntament.barcelona.cat/data/es/dataset/us-del-servei-bicing)", published by Ajuntament de Barcelona on Open Data BCN under CC BY 4.0. It isn't stored in the repo; the script downloads it.

## Notes

- The server never writes to your data: tables are views over the files.
- `query` accepts a single SELECT statement, with no network access and no access to files outside the data folder. It returns 100 rows by default (1,000 at most), stops after 10 s and is capped at 1 GB of memory.
- The stdio transport uses stdout, so diagnostic messages go to stderr.
- Real data never goes into the repo: `examples/data/` is in `.gitignore`.

## License

[MIT](LICENSE)
