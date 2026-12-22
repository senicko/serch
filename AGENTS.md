Rules for `client/` are in `client/AGENTS.md`. The rest of this file covers `backend/`.

# Layers

- `transport` → `application` → `domain`. `infrastructure` implements the Protocols in `application/*/ports.py`.
- Controllers call service Protocols only. SQL only in repositories. Repositories never commit.
- One unit of work per service, exposing only the repositories it needs.
- No email, HTTP, LLM, Redis or LanceDB calls inside a unit of work.
- Document a method on its Protocol, not on the implementation.
- `uv run lint-imports` must pass.

# API errors

- RFC 9457 problem details. Controllers raise `Problem`, never `abort`.
- `type` is stable; do not rename it. `detail` tells the user what to do next.

# Python formatting

- Blank line before and after `with`, `if`, `for` and `try` blocks.
- Blank line before and after multi-line statements.
- Blank line before a final `return`.
- No blank line between an assignment and the `if` or `assert` that checks it.

# Python comments

- Docstrings only, written as reference documentation: behaviour, return value, raised exceptions.
- Start multiline docstrings on the line below the opening `"""`. Keep one-line docstrings on a single line.
- Leave a newline after `"""` comment of function bodies.
- No inline comments, narration or rationale.

# Tests

- `tests/unit`: no database, network or Docker. Mock Protocols with `create_autospec(..., instance=True)`. Mirror the source: `src/serch/application/auth/service.py` → `tests/unit/application/auth/test_service.py`.
- `tests/integration`: real services. Required for SQL, locks and constraints.
- `tests/integration/support`: helpers. `conftest.py`: fixtures only, in the narrowest folder that needs them.
- Name tests after behaviour, not functions.
- No tests for configuration, schema definitions, libraries or code without decisions. Test a constraint through the service that relies on it.
