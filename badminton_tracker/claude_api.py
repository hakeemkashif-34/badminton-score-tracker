"""The Claude API, for the rulebook assistant and the match report summary.

The key is read from the ANTHROPIC_API_KEY environment variable, or from a
.env file in the project folder (git ignores it). It is never in the code.

    ANTHROPIC_API_KEY=sk-ant-...
"""

import json
import os
from pathlib import Path

MODEL = "claude-opus-5-5"
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
KEY_NAME = "ANTHROPIC_API_KEY"
MAX_TOKENS = 4000
# If Claude declines a request, the API tries again on another model by itself.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def load_env_file(path=ENV_FILE, environ=None):
    """Read NAME=value lines from a .env file into environ, without
    replacing anything already set. A missing file is fine."""
    environ = os.environ if environ is None else environ
    path = Path(path)
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip().removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        environ.setdefault(name, value)


class ClaudeJSON:
    """Asks Claude for a JSON reply that matches a schema."""

    def __init__(self, client, model=MODEL):
        self.client = client
        self.model = model

    def ask_json(self, system, prompt, schema):
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            # Short, simple answers: low effort keeps them quick and cheap.
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("Claude declined to answer.")
        if response.stop_reason == "max_tokens":
            raise RuntimeError("Claude's answer was cut off.")
        text = next(block.text for block in response.content if block.type == "text")
        return json.loads(text)


def claude_from_env(environ=None):
    """A ClaudeJSON if ANTHROPIC_API_KEY is set, otherwise None."""
    environ = os.environ if environ is None else environ
    key = environ.get(KEY_NAME, "").strip()
    if not key:
        return None
    import anthropic

    return ClaudeJSON(anthropic.Anthropic(api_key=key, timeout=60.0))
