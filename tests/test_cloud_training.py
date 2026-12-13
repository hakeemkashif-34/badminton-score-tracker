"""Training on a cloud GPU: upload the dataset, turn the GPU machine on with
Terraform, wait for shuttle.pt in S3, then always turn the machine off.

Fakes stand in for S3, Terraform and the clock, so nothing is created in AWS.
"""

import zipfile
from pathlib import Path

import pytest

from badminton_tracker.cloud.training import (
    MAX_TRAINING_MINUTES,
    REMOTE_DATASET,
    Terraform,
    download_model,
    latest_run_id,
    run_keys,
    train_in_cloud,
    wait_for_result,
    zip_dataset,
)


class Missing(Exception):
    pass


class FakeS3:
    """Keys appear in the bucket when the fake GPU machine 'finishes'."""

    def __init__(self, keys=None):
        self.keys = dict(keys or {})
        self.uploaded = []
        self.downloaded = []
        self.appear_after = {}  # key -> number of checks before it shows up
        self.checks = 0

    def upload_file(self, filename, bucket, key):
        self.uploaded.append(key)
        self.keys[key] = Path(filename).read_bytes()

    def head_object(self, Bucket, Key):
        self.checks += 1
        if Key in self.appear_after:
            self.appear_after[Key] -= 1
            if self.appear_after[Key] <= 0:
                self.keys[Key] = b"model"
                del self.appear_after[Key]
        if Key not in self.keys:
            raise Missing(Key)
        return {}

    def download_file(self, bucket, key, filename):
        if key not in self.keys:
            raise Missing(key)
        Path(filename).write_bytes(self.keys[key])
        self.downloaded.append((key, Path(filename)))

    def list_objects_v2(self, Bucket, Prefix):
        found = [{"Key": key} for key in sorted(self.keys) if key.startswith(Prefix)]
        return {"Contents": found} if found else {}


class FakeTerraform:
    def __init__(self, fail_on=None):
        self.applies = []
        self.fail_on = fail_on

    def apply(self, gpu_enabled, **variables):
        self.applies.append((gpu_enabled, variables))
        if self.fail_on == gpu_enabled:
            raise RuntimeError("terraform apply failed")


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def dataset(tmp_path):
    folder = tmp_path / "dataset"
    for split in ("train", "val"):
        (folder / "images" / split).mkdir(parents=True)
        (folder / "labels" / split).mkdir(parents=True)
        (folder / "images" / split / f"{split}_1.jpg").write_bytes(b"jpg")
        (folder / "labels" / split / f"{split}_1.txt").write_text("0 0.5 0.5 0.1 0.1\n")
    (folder / "data.yaml").write_text(
        f"path: {folder.resolve()}\ntrain: images/train\nval: images/val\nnames:\n  0: shuttle\n")
    (folder / ".label_progress.json").write_text("{}")
    return folder


def test_the_machine_turns_itself_off_after_2_hours():
    assert MAX_TRAINING_MINUTES == 120


def test_run_keys_keep_each_run_apart():
    keys = run_keys("2026-12-13_18-05-09")

    assert keys["dataset"] == "training/2026-12-13_18-05-09/dataset.zip"
    assert keys["model"] == "models/2026-12-13_18-05-09/shuttle.pt"
    assert keys["log"] == "training/2026-12-13_18-05-09/train.log"
    assert keys["failed"] == "training/2026-12-13_18-05-09/FAILED"


def test_zip_has_the_images_labels_and_a_data_yaml_for_the_gpu_machine(dataset, tmp_path):
    zip_path = zip_dataset(dataset, tmp_path / "dataset.zip")

    with zipfile.ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        data_yaml = archive.read("data.yaml").decode()

    assert {"images/train/train_1.jpg", "labels/val/val_1.txt", "data.yaml"} <= names
    assert f"path: {REMOTE_DATASET}\n" in data_yaml
    assert str(dataset.resolve()) not in data_yaml
    assert "names:\n  0: shuttle" in data_yaml


def test_zip_leaves_out_hidden_files(dataset, tmp_path):
    with zipfile.ZipFile(zip_dataset(dataset, tmp_path / "dataset.zip")) as archive:
        assert ".label_progress.json" not in archive.namelist()


def test_zip_needs_a_split_dataset(tmp_path):
    (tmp_path / "dataset").mkdir()

    with pytest.raises(FileNotFoundError, match="run_split.py"):
        zip_dataset(tmp_path / "dataset", tmp_path / "dataset.zip")


def test_wait_finds_the_model():
    s3 = FakeS3()
    keys = run_keys("run1")
    s3.appear_after[keys["model"]] = 3
    clock = FakeClock()

    assert wait_for_result(s3, "bucket", keys, timeout_s=600, poll_s=30,
                           clock=clock.time, sleep=clock.sleep) == "done"


def test_wait_sees_a_failed_run():
    keys = run_keys("run1")
    s3 = FakeS3({keys["failed"]: b""})
    clock = FakeClock()

    assert wait_for_result(s3, "bucket", keys, timeout_s=600, poll_s=30,
                           clock=clock.time, sleep=clock.sleep) == "failed"


def test_wait_gives_up_after_the_timeout():
    clock = FakeClock()

    result = wait_for_result(FakeS3(), "bucket", run_keys("run1"), timeout_s=600, poll_s=30,
                             clock=clock.time, sleep=clock.sleep)

    assert result == "timeout"
    assert clock.now >= 600


def train(dataset, tmp_path, s3, terraform, clock=None):
    clock = clock or FakeClock()
    return train_in_cloud(dataset, s3, terraform, "bucket", "run1", epochs=50, imgsz=1280, batch=8,
                          work_folder=tmp_path, clock=clock.time, sleep=clock.sleep)


def test_training_uploads_turns_on_waits_then_turns_off(dataset, tmp_path, capsys):
    s3 = FakeS3()
    s3.appear_after[run_keys("run1")["model"]] = 2
    terraform = FakeTerraform()

    assert train(dataset, tmp_path, s3, terraform) == "done"

    assert s3.uploaded == ["training/run1/dataset.zip"]
    assert [gpu for gpu, _ in terraform.applies] == [True, False]
    on = terraform.applies[0][1]
    assert on == {"training_run_id": "run1", "epochs": 50, "imgsz": 1280, "batch": 8}
    assert "run_download_model.py" in capsys.readouterr().out


def test_the_machine_is_turned_off_when_training_fails(dataset, tmp_path, capsys):
    s3 = FakeS3({run_keys("run1")["failed"]: b""})
    terraform = FakeTerraform()

    assert train(dataset, tmp_path, s3, terraform) == "failed"

    assert terraform.applies[-1][0] is False


def test_the_machine_is_turned_off_when_turning_it_on_fails(dataset, tmp_path, capsys):
    terraform = FakeTerraform(fail_on=True)

    with pytest.raises(RuntimeError):
        train(dataset, tmp_path, FakeS3(), terraform)

    assert terraform.applies[-1][0] is False


def test_the_machine_is_turned_off_on_ctrl_c(dataset, tmp_path, capsys):
    terraform = FakeTerraform()

    class Interrupting(FakeClock):
        def sleep(self, seconds):
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        train(dataset, tmp_path, FakeS3(), terraform, clock=Interrupting())

    assert terraform.applies[-1][0] is False


def test_the_wait_stops_before_the_machine_turns_itself_off(dataset, tmp_path, capsys):
    clock = FakeClock()
    terraform = FakeTerraform()

    assert train(dataset, tmp_path, FakeS3(), terraform, clock=clock) == "timeout"

    assert clock.now <= (MAX_TRAINING_MINUTES + 15) * 60
    assert terraform.applies[-1][0] is False


def test_terraform_turns_the_gpu_on_with_variables(tmp_path):
    commands = []

    class Done:
        returncode = 0

    def run(command, **kwargs):
        commands.append(command)
        return Done()

    Terraform(Path("terraform"), run=run).apply(True, training_run_id="run1", epochs=50)

    command = commands[0]
    assert command[:3] == ["terraform", "-chdir=terraform", "apply"]
    assert "-auto-approve" in command
    assert "gpu_enabled=true" in command
    assert "training_run_id=run1" in command
    assert "epochs=50" in command


def test_terraform_turns_the_gpu_off():
    commands = []

    class Done:
        returncode = 0

    Terraform(Path("terraform"), run=lambda command, **kwargs: commands.append(command) or Done()).apply(False)

    assert "gpu_enabled=false" in commands[0]


def test_terraform_failure_is_an_error():
    class Failed:
        returncode = 1

    with pytest.raises(RuntimeError):
        Terraform(Path("terraform"), run=lambda command, **kwargs: Failed()).apply(False)


def test_latest_run_is_the_newest_model():
    s3 = FakeS3({
        "models/2026-12-01_10-00-00/shuttle.pt": b"old",
        "models/2026-12-13_18-05-09/shuttle.pt": b"new",
        "training/2026-12-20_00-00-00/dataset.zip": b"zip",
    })

    assert latest_run_id(s3, "bucket") == "2026-12-13_18-05-09"


def test_no_models_yet():
    assert latest_run_id(FakeS3(), "bucket") is None


def test_download_never_replaces_models_shuttle_pt(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    (models / "shuttle.pt").write_bytes(b"current")
    s3 = FakeS3({"models/2026-12-13_18-05-09/shuttle.pt": b"new"})

    path = download_model(s3, "bucket", models_folder=models)

    assert path == models / "shuttle-2026-12-13_18-05-09.pt"
    assert path.read_bytes() == b"new"
    assert (models / "shuttle.pt").read_bytes() == b"current"


def test_download_a_chosen_run(tmp_path):
    s3 = FakeS3({"models/a/shuttle.pt": b"a", "models/b/shuttle.pt": b"b"})

    path = download_model(s3, "bucket", run_id="a", models_folder=tmp_path)

    assert path.read_bytes() == b"a"


def test_download_with_no_models_says_so(tmp_path):
    with pytest.raises(FileNotFoundError, match="run_cloud_train.py"):
        download_model(FakeS3(), "bucket", models_folder=tmp_path)
