"""The one error the domain raises: an edit that cannot be made, with a sentence the person editing can read."""


class EditError(ValueError):
    """An edit that would leave the project invalid. The message is written for the person editing."""
