from pydantic_core import PydanticCustomError


def reject_nul(text: str) -> str:
    """
    Return the text unchanged.

    Raises:
        PydanticCustomError: The text contains NUL, which Postgres cannot store.
    """

    if "\0" in text:
        raise PydanticCustomError("nul_character", "Remove the NUL character")

    return text
