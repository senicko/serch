class RunNotFoundError(Exception):
    """The run does not exist or belongs to another user."""


class RunIdTakenError(Exception):
    """The run ID is already used outside this chat."""


class ChatHasActiveRunError(Exception):
    """The chat already has a run that is queued or running."""


class EventLogUnavailableError(Exception):
    """The live events of runs cannot be read or written at the moment."""


class RunLostError(Exception):
    """The run has ended or another worker has claimed it, so its worker must stop."""
