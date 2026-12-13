"""Shuttle boxes inside a person's box are in their hands, except near
their feet (the bottom 15% of the person box), where a real shuttle on
the floor can be."""

from badminton_tracker.detector.detector import Detection
from badminton_tracker.referee.person_filter import (
    FEET_FRACTION,
    HANDS_MESSAGE,
    PersonSchedule,
    in_hands,
    split_by_people,
)

# A person standing from y = 100 (head) to y = 500 (feet): the bottom 15%
# starts at y = 440.
PERSON = Detection(200, 100, 400, 500, 0.9)


def shuttle_centred_at(x, y):
    return Detection(x - 5, y - 10, x + 5, y + 10, 0.8)


def test_settings():
    assert FEET_FRACTION == 0.15
    assert HANDS_MESSAGE == "Ignored: shuttle in a person's hands"


def test_shuttle_in_the_middle_of_a_person_is_ignored():
    shuttle = shuttle_centred_at(300, 300)

    assert in_hands(shuttle, PERSON)
    assert split_by_people([shuttle], [PERSON]) == ([], True)


def test_shuttle_at_their_feet_is_kept():
    shuttle = shuttle_centred_at(300, 480)

    assert not in_hands(shuttle, PERSON)
    assert split_by_people([shuttle], [PERSON]) == ([shuttle], False)


def test_shuttle_just_above_the_bottom_15_percent_is_ignored():
    assert in_hands(shuttle_centred_at(300, 435), PERSON)
    assert not in_hands(shuttle_centred_at(300, 440), PERSON)


def test_shuttle_outside_every_person_is_kept():
    shuttle = shuttle_centred_at(700, 300)

    assert split_by_people([shuttle], [PERSON]) == ([shuttle], False)


def test_no_people_keeps_every_shuttle():
    shuttles = [shuttle_centred_at(300, 300), shuttle_centred_at(700, 300)]

    assert split_by_people(shuttles, []) == (shuttles, False)


def test_only_the_shuttle_in_hands_is_dropped():
    held = shuttle_centred_at(300, 300)
    on_floor = shuttle_centred_at(700, 450)

    assert split_by_people([held, on_floor], [PERSON]) == ([on_floor], True)


def test_people_are_found_on_the_first_check_then_every_5th():
    schedule = PersonSchedule(every=5)

    due = [schedule.due() for _ in range(11)]

    assert due == [True, False, False, False, False, True, False, False, False, False, True]
