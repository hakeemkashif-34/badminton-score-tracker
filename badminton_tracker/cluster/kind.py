"""python run_game.py --k8s: the services in a local kind cluster.

    Redis, the Go scoreboard, the Go match history service and the rules
    service (k8s/base), plus Prometheus and Grafana (k8s/dashboard) unless
    --no-dashboard. The detector and the game service stay on the Mac.

The cluster is made when the game starts and deleted when it ends, so it
only uses memory during a game. Every kubectl command names the kind
cluster's context, so no other cluster is ever touched.
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

FOLDER = Path(__file__).resolve().parent.parent.parent
K8S = FOLDER / "k8s"
CLUSTER = "badminton"
CONTEXT = f"kind-{CLUSTER}"

# Mac port: the cluster's node port. The same ports as Docker Compose.
HOST_PORTS = {6379: 30079, 8080: 30080, 50051: 30051, 3000: 30030, 9090: 30090}

# Image: (build folder, Dockerfile). Built on the Mac, loaded into kind.
IMAGES = {
    "badminton-scoreboard:local": ("scoreboard_server", "scoreboard_server/Dockerfile"),
    "badminton-match-history:local": ("match_history", "match_history/Dockerfile"),
    "badminton-rules:local": (".", "docker/rules.Dockerfile"),
}
BASE_DEPLOYMENTS = ["redis", "scoreboard", "match-history", "rules"]
DASHBOARD_DEPLOYMENTS = ["prometheus", "grafana"]
ROLLOUT_TIMEOUT = "300s"  # the first start of the rules service makes the rulebook index


def kind_config(rules_folder, aws_folder):
    """k8s/kind-config.yaml with the Mac's real folders filled in."""
    config = yaml.safe_load((K8S / "kind-config.yaml").read_text())
    for mount in config["nodes"][0]["extraMounts"]:
        mount["hostPath"] = str({"RULES_FOLDER": rules_folder, "AWS_FOLDER": aws_folder}[mount["hostPath"]])
    return yaml.safe_dump(config, sort_keys=False)


def kustomize_folders(dashboard):
    return [K8S / "base"] + ([K8S / "dashboard"] if dashboard else [])


def anthropic_secret(key):
    """The secret for the rules service, sent to kubectl on stdin so the key
    never appears in a command line or a file."""
    return yaml.safe_dump({
        "apiVersion": "v1", "kind": "Secret", "metadata": {"name": "anthropic"},
        "type": "Opaque", "stringData": {"ANTHROPIC_API_KEY": key},
    })


def missing_tools(which=shutil.which):
    return [tool for tool in ("kind", "kubectl", "docker") if which(tool) is None]


def run(*args, **kwargs):
    return subprocess.run(list(args), cwd=FOLDER, **kwargs)


def kubectl(*args, **kwargs):
    return run("kubectl", "--context", CONTEXT, *args, **kwargs)


def cluster_exists():
    result = run("kind", "get", "clusters", capture_output=True, text=True)
    return CLUSTER in result.stdout.split()


class KindCluster:
    """start() and stop() for run_game.py, like Docker Compose's up and down."""

    def __init__(self, dashboard=True, environ=None):
        self.dashboard = dashboard
        self.environ = os.environ if environ is None else environ

    def start(self):
        """True once every service is ready."""
        missing = missing_tools()
        if missing:
            print(f"--k8s needs {', '.join(missing)}. Install with: brew install kind kubectl")
            return False
        rules = FOLDER / "rules"
        rules.mkdir(exist_ok=True)
        aws = Path.home() / ".aws"
        aws.mkdir(exist_ok=True)
        if not cluster_exists():
            print("Making the kind cluster (about a minute)...")
            with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as config:
                config.write(kind_config(rules, aws))
            try:
                if run("kind", "create", "cluster", "--config", config.name, "--wait", "120s").returncode != 0:
                    return False
            finally:
                os.unlink(config.name)
        print("Building the images and loading them into kind...")
        for image, (context, dockerfile) in IMAGES.items():
            if run("docker", "build", "-q", "-t", image, "-f", dockerfile, context).returncode != 0:
                return False
        if run("kind", "load", "docker-image", "--name", CLUSTER, *IMAGES).returncode != 0:
            return False
        key = self.environ.get("ANTHROPIC_API_KEY", "")
        if key and kubectl("apply", "-f", "-", input=anthropic_secret(key), text=True,
                           capture_output=True).returncode != 0:
            return False
        for folder in kustomize_folders(self.dashboard):
            built = run("kubectl", "kustomize", "--load-restrictor", "LoadRestrictionsNone", str(folder),
                        capture_output=True, text=True)
            if built.returncode != 0 or kubectl("apply", "-f", "-", input=built.stdout, text=True).returncode != 0:
                print(built.stderr)
                return False
        deployments = BASE_DEPLOYMENTS + (DASHBOARD_DEPLOYMENTS if self.dashboard else [])
        print("Waiting for the services to be ready...")
        for name in deployments:
            if kubectl("rollout", "status", f"deployment/{name}", f"--timeout={ROLLOUT_TIMEOUT}").returncode != 0:
                kubectl("logs", f"deployment/{name}", "--tail=20")
                return False
        return True

    def follow_scoreboard_log(self):
        return subprocess.Popen(["kubectl", "--context", CONTEXT, "logs", "--follow", "deployment/scoreboard"],
                                cwd=FOLDER)

    def stop(self):
        """Deletes the cluster, so it frees its memory until the next game."""
        run("kind", "delete", "cluster", "--name", CLUSTER)
