"""The Claude API wrapper: the key comes from ANTHROPIC_API_KEY (or a .env
file that git ignores), never from the code. A fake client stands in for
the Anthropic SDK, so no request is sent."""

import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from badminton_tracker.claude_api import MODEL, ClaudeJSON, claude_from_env, load_env_file

FOLDER = Path(__file__).resolve().parent.parent


class FakeMessages:
    def __init__(self, reply, stop_reason="end_turn"):
        self.reply = reply
        self.stop_reason = stop_reason
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(stop_reason=self.stop_reason,
                               content=[SimpleNamespace(type="thinking", thinking=""),
                                        SimpleNamespace(type="text", text=json.dumps(self.reply))])


def fake_client(reply, stop_reason="end_turn"):
    messages = FakeMessages(reply, stop_reason)
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


SCHEMA = {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"],
          "additionalProperties": False}


def test_ask_json_returns_the_parsed_reply():
    client, messages = fake_client({"summary": "Level at 4."})

    reply = ClaudeJSON(client).ask_json("Use only the stats.", "Stats: {}", SCHEMA)

    assert reply == {"summary": "Level at 4."}
    sent = messages.calls[0]
    assert sent["model"] == MODEL
    assert sent["system"] == "Use only the stats."
    assert sent["messages"] == [{"role": "user", "content": "Stats: {}"}]
    assert sent["output_config"]["format"] == {"type": "json_schema", "schema": SCHEMA}


def test_a_refusal_is_an_error_not_an_answer():
    client, messages = fake_client({"summary": "x"}, stop_reason="refusal")

    with pytest.raises(RuntimeError):
        ClaudeJSON(client).ask_json("s", "p", SCHEMA)


def test_no_key_means_no_claude():
    assert claude_from_env({}) is None


def test_env_file_sets_the_key_if_it_isnt_set(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("# my keys\nANTHROPIC_API_KEY=sk-ant-test-123\nOTHER = 'quoted value'\n")
    environ = {}

    load_env_file(env_file, environ)

    assert environ == {"ANTHROPIC_API_KEY": "sk-ant-test-123", "OTHER": "quoted value"}


def test_env_file_never_overrides_a_key_already_set(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_API_KEY=from-file\n")
    environ = {"ANTHROPIC_API_KEY": "from-shell"}

    load_env_file(env_file, environ)

    assert environ["ANTHROPIC_API_KEY"] == "from-shell"


def test_missing_env_file_is_fine(tmp_path):
    environ = {}
    load_env_file(tmp_path / ".env", environ)
    assert environ == {}


def test_env_file_is_ignored_by_git():
    ignored = (FOLDER / ".gitignore").read_text().splitlines()

    assert ".env" in ignored


def test_no_api_key_in_the_repo():
    anthropic_key = "sk-ant-" + "api"
    aws_key = re.compile("AKIA" + "[0-9A-Z]{16}")
    names = subprocess.run(["git", "ls-files"], cwd=FOLDER, capture_output=True, text=True).stdout.split()
    for name in names:
        path = FOLDER / name
        if not path.is_file():
            continue
        text = path.read_text(errors="ignore")
        assert anthropic_key not in text, path
        assert not aws_key.search(text), path
