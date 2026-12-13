"""GitHub Actions: tests on every push and pull request, and the Go
scoreboard image pushed to GitHub Container Registry on every merge to main."""

from pathlib import Path

import yaml

FOLDER = Path(__file__).resolve().parent.parent
WORKFLOW = FOLDER / ".github" / "workflows" / "ci.yml"


def workflow():
    return yaml.safe_load(WORKFLOW.read_text())


def triggers():
    # YAML reads the key "on" as True.
    data = workflow()
    return data.get("on", data.get(True))


def steps(job):
    return workflow()["jobs"][job]["steps"]


def commands(job):
    return "\n".join(step.get("run", "") for step in steps(job))


def uses(job):
    return [step.get("uses", "") for step in steps(job)]


def test_runs_on_every_push_and_pull_request():
    on = triggers()

    assert "push" in on
    assert "pull_request" in on
    assert on["push"] is None or "branches" not in on["push"]


def test_python_tests_run_with_redis():
    job = workflow()["jobs"]["python-tests"]

    assert job["services"]["redis"]["image"].startswith("redis:7")
    assert "6379:6379" in job["services"]["redis"]["ports"]
    assert "pytest" in commands("python-tests")


def test_python_tests_also_run_the_go_server_end_to_end():
    assert any(use.startswith("actions/setup-go") for use in uses("python-tests"))


def test_go_tests_run():
    job = workflow()["jobs"]["go-tests"]

    assert "go test ./..." in commands("go-tests")
    assert job["defaults"]["run"]["working-directory"] == "scoreboard_server"


def test_image_is_pushed_only_on_main_after_the_tests_pass():
    job = workflow()["jobs"]["scoreboard-image"]

    assert set(job["needs"]) == {"python-tests", "go-tests"}
    assert "refs/heads/main" in job["if"]
    assert "push" in job["if"]
    assert job["permissions"]["packages"] == "write"


def test_image_goes_to_github_container_registry():
    job_steps = steps("scoreboard-image")
    login = next(step for step in job_steps if step.get("uses", "").startswith("docker/login-action"))
    build = next(step for step in job_steps if step.get("uses", "").startswith("docker/build-push-action"))

    assert login["with"]["registry"] == "ghcr.io"
    assert login["with"]["password"] == "${{ secrets.GITHUB_TOKEN }}"
    assert build["with"]["context"] == "scoreboard_server"
    assert build["with"]["push"] is True


def test_no_aws_keys_in_the_workflow():
    text = WORKFLOW.read_text()

    assert "AWS_ACCESS_KEY" not in text
    assert "AWS_SECRET" not in text


def test_readme_has_the_ci_badge():
    readme = (FOLDER / "README.md").read_text()

    assert ("https://github.com/hakeemkashif-34/badminton-score-tracker/actions/workflows/ci.yml/badge.svg"
            in readme)
