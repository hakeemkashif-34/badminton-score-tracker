"""Redis for the events (a stream for landings, publish and subscribe for
scores and keys) and the live state (keys)."""

import json

import redis

from badminton_tracker.services.events import LANDINGS, decode, encode

REDIS_URL = "redis://localhost:6379/0"
# The landing stream keeps about this many landings, far more than a game has.
LANDINGS_KEPT = 1000
NO_REDIS_MESSAGE = "Can't reach Redis on localhost:6379. Start everything with: python run_game.py"


class RedisBus:
    def __init__(self, channels, url=REDIS_URL):
        """Subscribes to the given channels straight away, so no event is missed."""
        self.redis = redis.Redis.from_url(url, decode_responses=True)
        self.pubsub = None
        if channels:
            self.pubsub = self.redis.pubsub(ignore_subscribe_messages=True)
            self.pubsub.subscribe(*channels)

    def publish(self, channel, event):
        self.redis.publish(channel, encode(event))

    def add_landing(self, event):
        """Add a landing to the stream. Returns its ID."""
        return self.redis.xadd(LANDINGS, {"event": encode(event)}, maxlen=LANDINGS_KEPT, approximate=True)

    def landings_after(self, last_id):
        """Every (id, event) in the stream after last_id, without waiting for more."""
        found = self.redis.xread({LANDINGS: last_id})
        landings = []
        for _stream, entries in found:
            for entry_id, fields in entries:
                try:
                    landings.append((entry_id, decode(fields["event"])))
                except (ValueError, KeyError) as error:
                    print(f"Ignored a bad landing: {error}")
        return landings

    def last_landing_id(self):
        """The newest landing's ID, or "0-0" if there are none."""
        newest = self.redis.xrevrange(LANDINGS, count=1)
        return newest[0][0] if newest else "0-0"

    def save(self, key, value):
        self.redis.set(key, json.dumps(value))

    def load(self, key):
        text = self.redis.get(key)
        return None if text is None else json.loads(text)

    def messages(self):
        """Every (channel, event) waiting now, without waiting for more."""
        if self.pubsub is None:
            return
        while True:
            message = self.pubsub.get_message(timeout=0.0)
            if message is None:
                return
            if message["type"] != "message":
                continue
            try:
                event = decode(message["data"])
            except ValueError as error:
                print(f"Ignored a bad message: {error}")
                continue
            yield message["channel"], event

    def close(self):
        if self.pubsub is not None:
            self.pubsub.close()
        self.redis.close()
