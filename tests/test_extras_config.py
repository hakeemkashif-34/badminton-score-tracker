"""Milestone 8's setup, checked as text: Docker Compose, the DynamoDB table in
Terraform, the .proto files, CI and .gitignore."""

import re
from pathlib import Path

import yaml

from badminton_tracker.history.listing import format_matches
from test_terraform_config import all_tf, block

FOLDER = Path(__file__).resolve().parent.parent


def compose():
    return yaml.safe_load((FOLDER / "compose.yaml").read_text())


def ci():
    return yaml.safe_load((FOLDER / ".github" / "workflows" / "ci.yml").read_text())


# Docker Compose (the default, without --k8s)


def test_compose_runs_the_match_history_and_rules_services():
    services = compose()["services"]

    assert services["match-history"]["ports"] == ["127.0.0.1:50051:50051"]
    assert services["rules"]["ports"] == ["127.0.0.1:50052:50052"]
    assert services["scoreboard"]["environment"]["RULES_ADDR"] == "rules:50052"


def test_prometheus_and_grafana_only_start_with_the_dashboard_profile():
    services = compose()["services"]

    assert services["prometheus"]["profiles"] == ["dashboard"]
    assert services["grafana"]["profiles"] == ["dashboard"]
    for name in ("redis", "scoreboard", "match-history", "rules"):
        assert "profiles" not in services[name], name


def test_compose_reads_the_api_key_from_the_environment_only():
    rules = compose()["services"]["rules"]

    assert rules["environment"]["ANTHROPIC_API_KEY"] == "${ANTHROPIC_API_KEY:-}"


def test_match_history_uses_the_aws_login_read_only_and_never_a_key_in_the_file():
    history = compose()["services"]["match-history"]

    assert any(volume.endswith(":/aws:ro") for volume in history["volumes"])
    assert history["environment"]["AWS_REGION"] == "us-east-2"
    assert "AWS_ACCESS_KEY_ID" not in history["environment"]


def test_the_rules_folder_is_mounted_into_the_rules_service():
    rules = compose()["services"]["rules"]

    assert "./rules:/app/rules" in rules["volumes"]


# Terraform: the DynamoDB table


def test_dynamodb_table_is_on_demand():
    table = block(all_tf(), "aws_dynamodb_table", "matches")

    assert re.search(r'billing_mode\s*=\s*"PAY_PER_REQUEST"', table)
    assert re.search(r'name\s*=\s*"badminton-matches"', table)
    assert re.search(r'hash_key\s*=\s*"match_id"', table)


def test_dynamodb_table_name_is_an_output():
    assert 'output "matches_table"' in all_tf()


# gRPC


def test_every_message_is_in_a_proto_file():
    protos = {path.name: path.read_text() for path in (FOLDER / "proto").glob("*.proto")}

    assert re.search(r"service MatchHistory\s*\{", protos["match_history.proto"])
    assert re.search(r"service Rules\s*\{", protos["rules.proto"])
    assert "message Match " in protos["match.proto"]
    for rpc in ("SaveMatch", "GetMatch", "ListMatches", "AttachRecording"):
        assert f"rpc {rpc}(" in protos["match_history.proto"]
    for rpc in ("Ask", "MatchReport"):
        assert f"rpc {rpc}(" in protos["rules.proto"]


def test_landings_still_go_through_redis_not_grpc():
    protos = "\n".join(path.read_text() for path in (FOLDER / "proto").glob("*.proto"))
    detector = (FOLDER / "badminton_tracker" / "services" / "detector_app.py").read_text()

    assert "Landing" not in re.findall(r"rpc (\w+)\(", protos)
    assert "self.bus.add_landing(" in detector
    assert "grpc" not in detector


# CI


def test_ci_runs_dynamodb_local_for_the_tests():
    jobs = ci()["jobs"]

    assert "amazon/dynamodb-local" in jobs["python-tests"]["services"]["dynamodb"]["image"]
    assert "amazon/dynamodb-local" in jobs["go-tests"]["services"]["dynamodb"]["image"]


def test_ci_runs_the_go_tests_of_both_go_services():
    job = ci()["jobs"]["go-tests"]
    steps = "\n".join(str(step.get("run", "")) + " " + step.get("working-directory", "") for step in job["steps"])
    steps += job["defaults"]["run"]["working-directory"]

    assert "scoreboard_server" in steps
    assert "match_history" in steps
    assert "go test" in steps


def test_ci_has_no_aws_or_anthropic_secrets():
    text = (FOLDER / ".github" / "workflows" / "ci.yml").read_text()

    assert "ANTHROPIC_API_KEY" not in text
    assert "secrets.AWS" not in text


# .gitignore


def test_the_rulebook_pdf_and_its_index_are_not_committed():
    ignored = (FOLDER / ".gitignore").read_text().splitlines()

    assert "rules/*.pdf" in ignored
    assert "rules/index/" in ignored
    assert ".env" in ignored


# run_history.py


def test_run_history_lines():
    lines = format_matches([
        {"match_id": "a1", "date": "2026-12-12T21:53:57", "replay": True, "score_a": 19, "score_b": 21,
         "winner": "B", "rally_count": 40, "recording": ""},
        {"match_id": "b2", "date": "2026-12-13T18:05:09", "replay": False, "score_a": 5, "score_b": 3,
         "winner": "", "rally_count": 8, "recording": "s3://bucket/recordings/x/x.mp4"},
    ])

    assert lines[0].startswith("2026-12-12 21:53")
    assert "Player B won 21 to 19" in lines[0]
    assert "REPLAY" in lines[0]
    assert "40 calls" in lines[0]
    assert "a1" in lines[0]
    assert "5 to 3" in lines[1] and "not finished" in lines[1]
    assert "s3://bucket/recordings/x/x.mp4" in lines[1]


def test_run_history_with_no_matches():
    assert format_matches([]) == ["No matches saved yet."]
