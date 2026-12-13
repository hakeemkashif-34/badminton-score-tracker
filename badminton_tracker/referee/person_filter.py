"""Ignore shuttles in a person's hands.

A shuttle box whose centre is inside a person's box is being held, unless
it is in the bottom 15% of that person box: near their feet, where a real
shuttle on the floor can be. People are found every few checks, since
they move slowly compared with the shuttle.
"""

FEET_FRACTION = 0.15
PERSON_EVERY_CHECKS = 5
HANDS_MESSAGE = "Ignored: shuttle in a person's hands"


def in_hands(shuttle, person):
    x, y = (shuttle.x1 + shuttle.x2) / 2, (shuttle.y1 + shuttle.y2) / 2
    feet_top = person.y2 - FEET_FRACTION * (person.y2 - person.y1)
    return person.x1 <= x <= person.x2 and person.y1 <= y < feet_top


def split_by_people(shuttles, people):
    """(shuttles not in anyone's hands, whether any were dropped)."""
    kept = [s for s in shuttles if not any(in_hands(s, p) for p in people)]
    return kept, len(kept) < len(shuttles)


class PersonSchedule:
    """True on the first check, then every `every` checks."""

    def __init__(self, every=PERSON_EVERY_CHECKS):
        self.every = every
        self.count = 0

    def due(self):
        due = self.count % self.every == 0
        self.count += 1
        return due
