"""Prometheus and Grafana in Docker, with the dashboard saved as code,
started by python run_game.py."""

import json
from pathlib import Path

import yaml

from badminton_tracker.monitoring.metrics import DETECTOR_METRICS_PORT, GAME_METRICS_PORT
from run_game import DASHBOARD_URL, dashboard_message

FOLDER = Path(__file__).resolve().parent.parent
MONITORING = FOLDER / "monitoring"


def compose():
    return yaml.safe_load((FOLDER / "compose.yaml").read_text())


def dashboard():
    return json.loads((MONITORING / "grafana" / "dashboards" / "badminton.json").read_text())


def all_queries():
    return [target["expr"] for panel in dashboard()["panels"] for target in panel.get("targets", [])]


def test_compose_starts_prometheus_and_grafana():
    services = compose()["services"]

    assert "prometheus" in services
    assert "grafana" in services
    assert "redis" in services and "scoreboard" in services  # still there


def test_prometheus_and_grafana_are_only_open_on_this_mac():
    services = compose()["services"]

    assert services["prometheus"]["ports"] == ["127.0.0.1:9090:9090"]
    assert services["grafana"]["ports"] == ["127.0.0.1:3000:3000"]


def test_prometheus_can_reach_the_services_running_on_the_mac():
    prometheus = compose()["services"]["prometheus"]

    assert "host.docker.internal:host-gateway" in prometheus["extra_hosts"]


def test_prometheus_scrapes_the_detector_the_game_service_and_the_scoreboard():
    config = yaml.safe_load((MONITORING / "prometheus" / "prometheus.yml").read_text())
    targets = {job["job_name"]: job["static_configs"][0]["targets"] for job in config["scrape_configs"]}

    assert targets["detector"] == [f"host.docker.internal:{DETECTOR_METRICS_PORT}"]
    assert targets["game_service"] == [f"host.docker.internal:{GAME_METRICS_PORT}"]
    assert targets["scoreboard"] == ["scoreboard:8080"]


def test_grafana_starts_with_prometheus_as_its_data_source():
    config = yaml.safe_load((MONITORING / "grafana" / "provisioning" / "datasources" / "prometheus.yml").read_text())
    source = config["datasources"][0]

    assert source["type"] == "prometheus"
    assert source["url"] == "http://prometheus:9090"
    assert source["uid"] == "prometheus"
    assert source["isDefault"] is True


def test_grafana_loads_the_dashboard_from_the_repo():
    config = yaml.safe_load((MONITORING / "grafana" / "provisioning" / "dashboards" / "dashboards.yml").read_text())
    grafana = compose()["services"]["grafana"]
    volumes = " ".join(grafana["volumes"])

    assert config["providers"][0]["options"]["path"] == "/var/lib/grafana/dashboards"
    assert "./monitoring/grafana/dashboards:/var/lib/grafana/dashboards" in volumes
    assert "./monitoring/grafana/provisioning:/etc/grafana/provisioning" in volumes


def test_grafana_needs_no_login_and_opens_on_the_dashboard():
    environment = compose()["services"]["grafana"]["environment"]

    assert environment["GF_AUTH_ANONYMOUS_ENABLED"] == "true"
    assert environment["GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH"] == "/var/lib/grafana/dashboards/badminton.json"


def test_dashboard_shows_every_number():
    queries = " ".join(all_queries())

    for name in ["detector_frames_per_second", "detector_shuttles_found_total",
                 "detector_shuttles_ignored_total", "game_calls_total",
                 "game_stop_to_call_seconds", "scoreboard_phones_connected"]:
        assert name in queries, name


def test_every_panel_uses_the_prometheus_data_source():
    for panel in dashboard()["panels"]:
        assert panel["datasource"]["uid"] == "prometheus", panel["title"]


def test_dashboard_has_a_fixed_id_and_refreshes_by_itself():
    board = dashboard()

    assert board["uid"] == "badminton"
    assert board["refresh"] == "5s"


def test_run_game_prints_the_dashboard_address():
    assert DASHBOARD_URL == "http://localhost:3000"
    assert DASHBOARD_URL in dashboard_message()
