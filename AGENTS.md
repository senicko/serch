# Layers

- `api/` → `service.py` → `unit_of_work.py` → `repository.py`. Never skip a layer.
- SQL only in repositories. Repositories never commit.
- One unit of work class per service; add repositories to it as needed.
- No email, HTTP, LLM, Redis or LanceDB calls inside a unit of work.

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

- Mirror the source: `src/serch/auth/service.py` → `tests/auth/test_service.py`.
- `tests/db`: rules enforced by the database schema.
- `tests/support`: helpers. `conftest.py`: fixtures only, in the narrowest folder that needs them.
- Name tests after behaviour, not functions.
