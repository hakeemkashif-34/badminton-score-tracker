"""The AWS setup in terraform/, checked as text so the tests need no AWS
account and no Terraform. terraform validate checks the syntax."""

import re
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parent.parent
TERRAFORM = FOLDER / "terraform"


def tf(name):
    return (TERRAFORM / name).read_text()


def all_tf():
    return "\n".join(path.read_text() for path in sorted(TERRAFORM.glob("*.tf")))


def block(text, kind, name):
    """The body of resource/variable/data "kind" "name" { ... }, by counting braces."""
    pattern = rf'{kind} "{name}"' if kind == "variable" else rf'"{kind}" "{name}"'
    match = re.search(pattern + r"\s*\{", text)
    assert match, f"no {kind} {name}"
    depth, start = 0, match.end() - 1
    for index in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[index], 0)
        if depth == 0:
            return text[start:index + 1]
    raise AssertionError("unbalanced braces")


def test_region_is_us_east_2():
    variable = block(all_tf(), "variable", "region")

    assert 'default     = "us-east-2"' in variable or 'default = "us-east-2"' in variable
    assert "ca-central-1" not in all_tf()


def test_state_stays_on_the_mac():
    assert "backend" not in all_tf()  # the default local backend


def test_state_and_variable_files_are_ignored_by_git():
    ignored = (FOLDER / ".gitignore").read_text().splitlines()

    for pattern in ["*.tfstate", "*.tfstate.*", ".terraform/", "*.tfvars", "*.tfplan"]:
        assert pattern in ignored, pattern


# S3


def test_bucket_is_private():
    access = block(all_tf(), "aws_s3_bucket_public_access_block", "data")

    for setting in ["block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"]:
        assert re.search(rf"{setting}\s*=\s*true", access), setting


def test_bucket_is_encrypted():
    encryption = block(all_tf(), "aws_s3_bucket_server_side_encryption_configuration", "data")

    assert re.search(r'sse_algorithm\s*=\s*"AES256"', encryption)


def test_bucket_name_is_an_output_for_the_scripts():
    assert 'output "bucket_name"' in all_tf()


# GPU machine


def test_gpu_machine_is_off_by_default():
    variable = block(all_tf(), "variable", "gpu_enabled")
    instance = block(all_tf(), "aws_instance", "gpu")

    assert re.search(r"default\s*=\s*false", variable)
    assert re.search(r"count\s*=\s*var\.gpu_enabled \? 1 : 0", instance)


def test_gpu_machine_is_a_g4dn_xlarge():
    variable = block(all_tf(), "variable", "gpu_instance_type")

    assert '"g4dn.xlarge"' in variable


def test_powering_off_deletes_the_machine():
    instance = block(all_tf(), "aws_instance", "gpu")

    assert re.search(r'instance_initiated_shutdown_behavior\s*=\s*"terminate"', instance)


def test_gpu_machine_has_no_way_in():
    group = block(all_tf(), "aws_security_group", "gpu")

    assert "ingress" not in group
    assert "key_name" not in block(all_tf(), "aws_instance", "gpu")


def test_gpu_machine_can_only_reach_this_bucket():
    policy = block(all_tf(), "aws_iam_role_policy", "gpu_s3")

    assert "aws_s3_bucket.data.arn" in policy
    assert '"s3:*"' not in policy


def test_gpu_machine_uses_imdsv2():
    instance = block(all_tf(), "aws_instance", "gpu")

    assert re.search(r'http_tokens\s*=\s*"required"', instance)


# The script the GPU machine runs when it starts


@pytest.fixture
def startup_script():
    return tf("train_on_gpu.sh.tftpl")


def test_the_first_thing_it_does_is_schedule_power_off(startup_script):
    commands = [line for line in startup_script.splitlines() if line.strip() and not line.startswith("#")]

    assert commands[0].strip() == "shutdown -h +${max_minutes}"


def test_it_powers_off_when_it_ends_however_it_ends(startup_script):
    assert "trap finish EXIT" in startup_script
    assert "shutdown -h now" in startup_script


def test_training_stops_before_the_power_off(startup_script):
    assert "timeout" in startup_script
    assert "yolo" in startup_script


def test_it_saves_the_model_log_and_failure_to_s3(startup_script):
    assert "models/${run_id}/shuttle.pt" in startup_script
    assert "training/${run_id}/train.log" in startup_script
    assert "training/${run_id}/FAILED" in startup_script


def test_the_2_hour_limit_is_passed_to_the_script():
    instance = block(all_tf(), "aws_instance", "gpu")

    assert "train_on_gpu.sh.tftpl" in instance
    assert "max_minutes" in instance
    assert re.search(r"default\s*=\s*120", block(all_tf(), "variable", "max_training_minutes"))


# Budget


def test_budget_alert_over_10_dollars_a_month():
    budget = block(all_tf(), "aws_budgets_budget", "monthly")

    assert re.search(r'limit_amount\s*=\s*"10"', budget)
    assert re.search(r'limit_unit\s*=\s*"USD"', budget)
    assert re.search(r'time_unit\s*=\s*"MONTHLY"', budget)
    assert re.search(r'threshold\s*=\s*100', budget)
    assert re.search(r'notification_type\s*=\s*"ACTUAL"', budget)
    assert "var.alert_email" in budget


def test_budget_emails_hakeem():
    assert '"hakeemkashif34@gmail.com"' in block(all_tf(), "variable", "alert_email")


def test_no_secrets_in_terraform():
    text = all_tf() + tf("train_on_gpu.sh.tftpl")

    assert not re.search(r"AKIA[0-9A-Z]{16}", text)
    assert "secret_key" not in text
    assert "access_key" not in text
