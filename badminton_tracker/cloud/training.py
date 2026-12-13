"""Train the shuttle detector on a cloud GPU, with one command (run_cloud_train.py):

1. Zip dataset/ and upload it to S3.
2. Turn the GPU machine on with Terraform (gpu_enabled=true).
3. The machine trains, saves shuttle.pt to S3 and powers itself off,
   which deletes it (terraform/train_on_gpu.sh.tftpl).
4. Wait here for shuttle.pt, or a FAILED marker, in S3.
5. Always turn the machine off with Terraform (gpu_enabled=false), even
   after an error or Ctrl+C.

The machine also powers itself off after 2 hours, whatever happens, so
it can't run up a bill if this laptop goes to sleep. Download the new
model with run_download_model.py: models/shuttle.pt is never replaced.

    s3://<bucket>/training/<run>/dataset.zip   the dataset
    s3://<bucket>/training/<run>/train.log     what the machine printed
    s3://<bucket>/training/<run>/FAILED        only if training failed
    s3://<bucket>/models/<run>/shuttle.pt      the new model
"""

import subprocess
import time
import zipfile
from pathlib import Path

MAX_TRAINING_MINUTES = 120  # the machine powers itself off by then
REMOTE_DATASET = "/opt/training/dataset"  # where the GPU machine unzips it
TERRAFORM_FOLDER = Path("terraform")
MODELS_FOLDER = Path("models")
POLL_SECONDS = 30
# Start up, upload and power off take a few minutes more than the 2 hours.
WAIT_SECONDS = (MAX_TRAINING_MINUTES + 10) * 60


def run_keys(run_id):
    return {
        "dataset": f"training/{run_id}/dataset.zip",
        "log": f"training/{run_id}/train.log",
        "failed": f"training/{run_id}/FAILED",
        "model": f"models/{run_id}/shuttle.pt",
    }


def zip_dataset(dataset_folder, zip_path):
    """images/, labels/ and a data.yaml that points at REMOTE_DATASET."""
    dataset_folder = Path(dataset_folder)
    if not (dataset_folder / "data.yaml").exists():
        raise FileNotFoundError(f"No {dataset_folder / 'data.yaml'}. Run run_split.py first.")
    zip_path = Path(zip_path)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for subfolder in ("images", "labels"):
            for path in sorted((dataset_folder / subfolder).rglob("*")):
                relative = path.relative_to(dataset_folder)
                if path.is_file() and not any(part.startswith(".") for part in relative.parts):
                    archive.write(path, relative.as_posix())
        archive.writestr("data.yaml", remote_data_yaml((dataset_folder / "data.yaml").read_text()))
    return zip_path


def remote_data_yaml(text):
    """The same data.yaml, with path: pointing at the GPU machine's copy."""
    lines = [f"path: {REMOTE_DATASET}" if line.startswith("path:") else line for line in text.splitlines()]
    return "\n".join(lines) + "\n"


class Terraform:
    """Runs terraform in terraform/, with your AWS login from aws configure."""

    def __init__(self, folder=TERRAFORM_FOLDER, run=subprocess.run):
        self.folder = Path(folder)
        self.run = run

    def apply(self, gpu_enabled, **variables):
        command = ["terraform", f"-chdir={self.folder}", "apply", "-auto-approve", "-input=false",
                   "-var", f"gpu_enabled={'true' if gpu_enabled else 'false'}"]
        for name, value in variables.items():
            command += ["-var", f"{name}={value}"]
        if self.run(command).returncode != 0:
            state = "on" if gpu_enabled else "off"
            raise RuntimeError(f"terraform apply couldn't turn the GPU machine {state}.")


def _exists(s3, bucket, key):
    try:
        s3.head_object(Bucket=bucket, Key=key)
        return True
    except Exception:  # botocore's ClientError 404, or a fake's
        return False


def wait_for_result(s3, bucket, keys, timeout_s=WAIT_SECONDS, poll_s=POLL_SECONDS,
                    clock=time.monotonic, sleep=time.sleep):
    """"done" when shuttle.pt is in S3, "failed" for the FAILED marker, or "timeout"."""
    started = clock()
    while True:
        if _exists(s3, bucket, keys["model"]):
            return "done"
        if _exists(s3, bucket, keys["failed"]):
            return "failed"
        waited = clock() - started
        if waited >= timeout_s:
            return "timeout"
        if round(waited) % 300 < poll_s:
            print(f"  Training... {waited / 60:.0f} minutes so far")
        sleep(min(poll_s, timeout_s - waited))


def train_in_cloud(dataset_folder, s3, terraform, bucket, run_id, epochs, imgsz, batch,
                   work_folder=Path("runs"), clock=time.monotonic, sleep=time.sleep):
    """Upload, turn on, wait, and always turn off. Returns "done", "failed" or "timeout"."""
    keys = run_keys(run_id)
    zip_path = zip_dataset(dataset_folder, Path(work_folder) / f"dataset-{run_id}.zip")
    print(f"Uploading {zip_path} to s3://{bucket}/{keys['dataset']}")
    s3.upload_file(str(zip_path), bucket, keys["dataset"])
    try:
        print("Turning the GPU machine on with Terraform...")
        terraform.apply(True, training_run_id=run_id, epochs=epochs, imgsz=imgsz, batch=batch)
        print(f"Training run {run_id}. It powers itself off when done, "
              f"or after {MAX_TRAINING_MINUTES // 60} hours at most.")
        result = wait_for_result(s3, bucket, keys, clock=clock, sleep=sleep)
    finally:
        print("Turning the GPU machine off with Terraform...")
        terraform.apply(False)
    if result == "done":
        print(f"New model: s3://{bucket}/{keys['model']}")
        print(f"Download it with: python run_download_model.py --run {run_id}")
    else:
        print(f"Training {'failed' if result == 'failed' else 'took too long'}. "
              f"The log is at s3://{bucket}/{keys['log']}")
    return result


def latest_run_id(s3, bucket):
    """The newest run with a shuttle.pt in S3, or None. Run names sort by time."""
    found = s3.list_objects_v2(Bucket=bucket, Prefix="models/").get("Contents", [])
    runs = [item["Key"].split("/")[1] for item in found
            if item["Key"].count("/") == 2 and item["Key"].endswith("/shuttle.pt")]
    return max(runs, default=None)


def download_model(s3, bucket, run_id=None, models_folder=MODELS_FOLDER):
    """Download a run's shuttle.pt to models/shuttle-<run>.pt. Never models/shuttle.pt."""
    run_id = run_id or latest_run_id(s3, bucket)
    if run_id is None:
        raise FileNotFoundError(f"No models in s3://{bucket}/models/ yet. Train one with run_cloud_train.py.")
    path = Path(models_folder) / f"shuttle-{run_id}.pt"
    path.parent.mkdir(parents=True, exist_ok=True)
    s3.download_file(bucket, run_keys(run_id)["model"], str(path))
    return path
