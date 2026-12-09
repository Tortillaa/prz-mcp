<!-- prz-factory:begin (managed by `factory agents-md`; edits inside are overwritten) -->
## prz-factory

This project is worked by prz-factory: cards on a local board, one Orca worker per card and lane.
Pipeline: spec (an idea) → ready → building → review (a panel, one reviewer per lens) → merge → done.
Also backlog (parked), qa (`qa` cards) and blocked (waiting for a person).

| When | Use | Never |
|---|---|---|
| Ask for a change | ask the IDE agent in the chat: `factory-intake` writes the card and creates it in ready (a loose idea: `factory add "<idea>" --column spec`) | Move a card to ready with lint errors |
| Write a card yourself | `factory-lint` skill · `factory lint` | Invent a product decision |
| Drain the board | `factory-run` skill | Write specs, build, review or merge from the coordinator |
| Spec / build / review / merge one card | `factory-spec` · `factory-build` · `factory-review` (one lens) · `factory-merge` | Work outside your own worktree |
| Land a card | `factory verdict` (the panel) → `factory-merge` (the merge agent) → `factory merge` (the gate) | `git merge` or push to main by hand |
| Turn problems into cards | `factory-collect` skill | File a card without verifying the problem |

| Rule | Value |
|---|---|
| CLI | `factory`, or `node .prz-factory/bin/factory.mjs` (the factory lives in this repo: nothing to install) |
| Base branch | `main` (protected: main) |
| Proof of build | `if not exist .venv\Scripts\python.exe (python -m venv .venv && .venv\Scripts\python -m pip install -q -e ".[dev]")`, `.venv\Scripts\python -m pytest -q` |
| Review panel | qa · security · code · ops (Low risk with no business label: qa · code): every lens must pass the same commit |
| Merge by a person | risk high · labels auth, payments, pricing, schema, ops, money, needs-human · paths `src/**/guard*.py`, `src/**/*sql*.py`, `pyproject.toml`, `.claude/**` · diff > 400 lines |
| Business labels | agents may add one (or `needs-human`), never remove one |
| Craft | every step loads `ponytail` (spec, build) or `ponytail-review` (reviewers): the smallest change that fully works, and no code that should not exist |
| Writing | commits and comments: `.claude/skills/factory-board/references/writing-standard.md` |
| Agents | every lane on claude; Claude Code and Grok read the same `.claude/` skills, this file and the guard hooks |
| Secrets | never read `.env` or key files; never write a key literal (guard hooks block both) |
<!-- prz-factory:end -->

## Informes al usuario (por tarjeta y por paso)

El usuario quiere seguir el desarrollo de cada tarjeta paso a paso. Responde siempre en español.

**Coordinador (`factory-run`) y agente del IDE.** Cada vez que una tarjeta termina un paso (spec, build,
cada lente del review, merge, qa, o vuelve a building/blocked), además de la línea corta del evento,
presenta un informe de ese paso. Lee lo que el worker dejó con `factory show <id> --json` (último
comentario de handoff o verdict, historial, rama y diff con `git diff main...<rama> --stat`):

```
### #<id> <título> · <paso> (<lente si es review>) · <resultado: ✔ / ✖ / ⏸>
- Qué se hizo: 2-4 frases en lenguaje llano.
- Decisiones: qué se eligió y por qué (y lo que se descartó).
- Cambios: ficheros tocados y líneas (+/-); commit o SHA revisado.
- Pruebas: verify y tests nuevos, con su resultado.
- Riesgos / hallazgos: lo que preocupa, o "ninguno".
- Siguiente paso: a qué columna pasa y quién actúa (worker o tú).
```

Un informe por paso, en el momento en que ocurre; no los agrupes al final. Si el paso necesita tu
aprobación (merge por persona, blocked), dilo en la primera línea del informe.

**Workers (spec, build, review, merge, qa).** El texto de `factory handoff` y `factory verdict` debe
traer esos mismos apartados (qué se hizo, decisiones, cambios, pruebas, riesgos), para que el
coordinador pueda escribir el informe sin adivinar.

## Rama y PR antes del merge

Cada tarjeta se ve en GitHub antes de llegar a `main`. Cuando una tarjeta pasa a `merge` (el panel
completo aprobó), el coordinador ejecuta `factory pr <id> --json` antes de despachar al agente de
merge, y pone el enlace del PR en el informe. El gate hace push de `main` tras cada merge
(`github.pushBase: true`) y GitHub marca el PR como mergeado. Si `factory pr` falla, dilo en el
informe y no despaches el merge hasta que el usuario decida.
