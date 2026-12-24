MATH_RULES = """\
Write math as LaTeX between dollar signs: `$...$` in a line and `$$...$$` for a block.
Never use `\\(...\\)` or `\\[...\\]`.
"""
"""How every agent writes math. The client can show only this form."""

ANSWER_RULES = f"""\
Answer in the language of the user's question, in Markdown. Be concise.
{MATH_RULES}\
If you do not know something, say so instead of guessing.
"""
"""How every workflow writes its answer to the user."""
