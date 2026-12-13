"""Shared by the referee tests."""


def after_air(referee, until=0.0):
    """No shuttle seen for the second before `until`, as if it was in the
    air: a landing only counts after that."""
    referee.update([], until - 1.0)
    referee.update([], until - 0.5)
    return referee
