from badminton_tracker import config
from badminton_tracker.scoreboard.announcer import (
    build_say_command,
    choose_voice,
    installed_voice_names,
)

# Shortened example of what `say -v '?'` prints on a Mac.
SAY_VOICE_LISTING = """\
Albert              en_US    # Hello! My name is Albert.
Evan (Enhanced)     en_US    # Hello! My name is Evan.
Grandma (English (US)) en_US    # Hello! My name is Grandma.
Samantha            en_US    # Hello! My name is Samantha.
"""


def test_default_voice_settings():
    assert config.PREFERRED_VOICE == "Evan (Enhanced)"
    assert config.SPEAKING_RATE_WORDS_PER_MINUTE == 150


def test_reads_voice_names_from_say_listing():
    assert installed_voice_names(SAY_VOICE_LISTING) == [
        "Albert",
        "Evan (Enhanced)",
        "Grandma (English (US))",
        "Samantha",
    ]


def test_preferred_voice_is_used_when_installed():
    installed = installed_voice_names(SAY_VOICE_LISTING)

    assert choose_voice("Evan (Enhanced)", installed) == "Evan (Enhanced)"


def test_no_voice_chosen_when_preferred_voice_is_missing():
    installed = ["Albert", "Samantha"]

    assert choose_voice("Evan (Enhanced)", installed) is None


def test_say_command_uses_voice_and_rate():
    command = build_say_command("Love all.", voice="Evan (Enhanced)", rate_words_per_minute=150)

    assert command == ["say", "-v", "Evan (Enhanced)", "-r", "150", "Love all."]


def test_say_command_leaves_out_voice_for_system_default():
    command = build_say_command("Love all.", voice=None, rate_words_per_minute=150)

    assert command == ["say", "-r", "150", "Love all."]
