"""List the matches saved in DynamoDB, newest first:

    python run_history.py [--limit 20]

Asks the Go match history service over gRPC. If it isn't running (no game
going), it is started in Docker for a moment and stopped again.
Uses your AWS login from aws configure.
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

import grpc

from badminton_tracker.history.client import MatchHistoryClient
from badminton_tracker.history.listing import format_matches

FOLDER = Path(__file__).resolve().parent


def list_matches(limit, tries=1):
    """Tries again for a few seconds while a just-started service gets ready."""
    client = MatchHistoryClient()
    try:
        for attempt in range(tries):
            try:
                return client.list_matches(limit)
            except grpc.RpcError as error:
                if error.code() != grpc.StatusCode.UNAVAILABLE or attempt == tries - 1:
                    raise
                time.sleep(0.5)
    finally:
        client.close()


def main():
    parser = argparse.ArgumentParser(description="List the saved matches")
    parser.add_argument("--limit", type=int, default=20, help="how many, newest first (0: all)")
    args = parser.parse_args()
    started_here = False
    try:
        matches = list_matches(args.limit)
    except grpc.RpcError as error:
        if error.code() != grpc.StatusCode.UNAVAILABLE:
            sys.exit(f"The match history service said: {error.details()}")
        print("Starting the match history service in Docker...")
        compose = ["docker", "compose", "up", "-d", "--build", "--wait", "match-history"]
        if subprocess.run(compose, cwd=FOLDER).returncode != 0:
            sys.exit("Docker didn't start. Open Docker Desktop, wait for it to say it's running, and try again.")
        started_here = True
        try:
            matches = list_matches(args.limit, tries=20)
        except grpc.RpcError as again:
            sys.exit(f"Couldn't read the match history: {again.details()}")
    finally:
        if started_here:
            subprocess.run(["docker", "compose", "rm", "--stop", "--force", "match-history"], cwd=FOLDER,
                           capture_output=True)
    for line in format_matches(matches):
        print(line)


if __name__ == "__main__":
    main()
