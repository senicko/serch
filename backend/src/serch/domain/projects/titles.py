MAX_PROVISIONAL_TITLE_LENGTH = 60


def build_provisional_title(question: str) -> str:
    """Return the beginning of a question as the title of its chat, cut between two words."""

    text = " ".join(question.split())
    if len(text) <= MAX_PROVISIONAL_TITLE_LENGTH:
        return text

    beginning = text[:MAX_PROVISIONAL_TITLE_LENGTH]

    return beginning.rsplit(" ", 1)[0] + "…"
