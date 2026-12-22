# Python formatting

- Blank line before and after `with`, `if`, `for` and `try` blocks.
- Blank line before a final `return`.
- No blank line between an assignment and the `if` that checks it.

# Python comments

- Docstrings only, written as reference documentation: behaviour, return value, raised exceptions.
- Start multiline docstrings on the line below the opening `"""`. Keep one-line docstrings on a single line.
- No inline comments, narration or rationale.

# Tests

- Mirror the source: `src/research/auth/service.py` → `tests/auth/test_service.py`.
- `tests/infrastructure`: database schema and Compose services.
- `tests/support`: helpers. `conftest.py`: fixtures only, in the narrowest folder that needs them.
- Name tests after behaviour, not functions.
