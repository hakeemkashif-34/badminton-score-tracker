"""python run_game.py --k8s: Redis, the Go scoreboard, the Go match history
service, the rules service, Prometheus and Grafana in a local kind cluster.
The detector and the game service stay on the Mac (camera, windows, voice).

Checked as YAML, so the tests need no cluster. kubectl kustomize builds them.
"""

from pathlib import Path

import pytest
import yaml

from badminton_tracker.cluster.kind import (
    CLUSTER,
    HOST_PORTS,
    IMAGES,
    kind_config,
    kustomize_folders,
)

FOLDER = Path(__file__).resolve().parent.parent
K8S = FOLDER / "k8s"


def documents(folder):
    docs = []
    for path in sorted((K8S / folder).glob("*.yaml")):
        if path.name != "kustomization.yaml":
            docs += [doc for doc in yaml.safe_load_all(path.read_text()) if doc]
    return docs


def of_kind(kind, folder=None):
    folders = [folder] if folder else ["base", "dashboard"]
    return {doc["metadata"]["name"]: doc for f in folders for doc in documents(f) if doc["kind"] == kind}


def test_the_six_services_run_in_the_cluster():
    deployments = of_kind("Deployment")

    assert set(deployments) == {"redis", "scoreboard", "match-history", "rules", "prometheus", "grafana"}


def test_the_detector_and_game_service_stay_on_the_mac():
    text = "\n".join(path.read_text() for path in K8S.rglob("*.yaml"))

    assert "run_detector" not in text and "run_game_service" not in text


def test_prometheus_and_grafana_are_separate_so_they_can_be_skipped():
    assert set(of_kind("Deployment", "base")) == {"redis", "scoreboard", "match-history", "rules"}
    assert set(of_kind("Deployment", "dashboard")) == {"prometheus", "grafana"}
    assert kustomize_folders(dashboard=True) == [K8S / "base", K8S / "dashboard"]
    assert kustomize_folders(dashboard=False) == [K8S / "base"]


def test_our_images_are_loaded_into_kind_not_pulled():
    for name in ("scoreboard", "match-history", "rules"):
        container = of_kind("Deployment")[name]["spec"]["template"]["spec"]["containers"][0]
        assert container["image"] in IMAGES
        assert container["imagePullPolicy"] == "Never"


def test_every_container_has_a_memory_limit_for_an_8_gb_mac():
    for name, deployment in of_kind("Deployment").items():
        for container in deployment["spec"]["template"]["spec"]["containers"]:
            assert "memory" in container["resources"]["limits"], name


def test_the_mac_reaches_the_cluster_on_the_same_ports_as_docker_compose():
    services = of_kind("Service")
    node_ports = {port["nodePort"] for service in services.values() for port in service["spec"]["ports"]
                  if "nodePort" in port}
    config = yaml.safe_load(kind_config(FOLDER / "rules", Path.home() / ".aws"))
    mappings = {(m["containerPort"], m["hostPort"]) for m in config["nodes"][0]["extraPortMappings"]}

    for host_port, node_port in HOST_PORTS.items():
        assert node_port in node_ports
        assert (node_port, host_port) in mappings
    assert {6379, 8080, 50051, 3000, 9090} == set(HOST_PORTS)


def test_only_the_phone_scoreboard_is_open_to_the_wifi():
    config = yaml.safe_load(kind_config(FOLDER / "rules", Path.home() / ".aws"))
    for mapping in config["nodes"][0]["extraPortMappings"]:
        if mapping["hostPort"] == 8080:
            assert mapping.get("listenAddress", "0.0.0.0") == "0.0.0.0"
        else:
            assert mapping["listenAddress"] == "127.0.0.1"


def test_the_rules_folder_and_aws_login_are_mounted_from_the_mac():
    config = yaml.safe_load(kind_config(Path("/Users/me/rules"), Path("/Users/me/.aws")))
    mounts = {m["hostPath"]: m for m in config["nodes"][0]["extraMounts"]}

    assert mounts["/Users/me/rules"].get("readOnly", False) is False  # the index is made there
    assert mounts["/Users/me/.aws"]["readOnly"] is True
    assert config["name"] == CLUSTER == "badminton"


def test_the_api_key_comes_from_a_secret_that_isnt_in_the_repo():
    rules = of_kind("Deployment")["rules"]["spec"]["template"]["spec"]["containers"][0]
    key = next(env for env in rules["env"] if env["name"] == "ANTHROPIC_API_KEY")

    assert key["valueFrom"]["secretKeyRef"]["name"] == "anthropic"
    assert key["valueFrom"]["secretKeyRef"]["optional"] is True
    assert of_kind("Secret") == {}


def test_the_scoreboard_talks_to_the_rules_and_match_history_services():
    scoreboard = of_kind("Deployment")["scoreboard"]["spec"]["template"]["spec"]["containers"][0]
    env = {item["name"]: item.get("value") for item in scoreboard["env"]}

    assert env["REDIS_ADDR"] == "redis:6379"
    assert env["RULES_ADDR"] == "rules:50052"


def test_match_history_uses_the_real_dynamodb_table_in_us_east_2():
    history = of_kind("Deployment")["match-history"]["spec"]["template"]["spec"]["containers"][0]
    env = {item["name"]: item.get("value") for item in history["env"]}

    assert env["AWS_REGION"] == "us-east-2"
    assert env["TABLE_NAME"] == "badminton-matches"
    assert "DYNAMODB_ENDPOINT" not in env


@pytest.mark.parametrize("folder", ["base", "dashboard"])
def test_each_folder_has_a_kustomization(folder):
    kustomization = yaml.safe_load((K8S / folder / "kustomization.yaml").read_text())

    assert kustomization["resources"]
