# Python formatting

- Blank line before and after `with`, `if`, `for` and `try` blocks.
- Blank line before a final `return`.
- No blank line between an assignment and the `if` that checks it.

```python
row = conn.execute(query).fetchone()
if row is None:
    return None

with open_mailer() as mailer:
    mailer.send(row)

return row
```
