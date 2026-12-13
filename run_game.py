"""Start everything for a game, with one command:

    python run_game.py [--camera N | --video PATH] [--imgsz 960] [--conf 0.5] [--max-out 4] [--slide-radius 5] [--recalibrate] [--upload]

1. Redis, the phone scoreboard server, and the Prometheus and Grafana
   monitoring dashboard, in Docker
2. The game service: scoreboard, voice, coin toss and keys
3. The detector service: camera, calibration and landing rules, with
   the options above

With --upload, a live game that ends with Esc uploads its recording,
calibration file and call pictures to S3 (see run_upload.py). Off by default.

Esc in either window stops everything, and so does the end of a --video
replay. A replay starts by itself with Player A serving: no coin toss.
If the game service stops on its own, it is started again and picks up
the same score from Redis.
Needs Docker Desktop running.
"""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from badminton_tracker.cloud.storage import newest_recording_since
from badminton_tracker.services.output import print_line_by_line

print_line_by_line()

FOLDER = Path(__file__).resolve().parent
PYTHON = sys.executable
# Give a service this long to stop by itself after the other one did.
STOP_SECONDS = 5
# A game service that stops sooner than this after starting isn't started again.
SHORTEST_RUN_SECONDS = 5
DASHBOARD_URL = "http://localhost:3000"


def dashboard_message():
    return f"Dashboard: open {DASHBOARD_URL} on this Mac"


def launcher_args(argv):
    """(the detector's options, whether to upload). --upload is run_game.py's own."""
    detector_args = [arg for arg in argv if arg != "--upload"]
    return detector_args, len(detector_args) < len(argv)


def is_replay(detector_args):
    return any(arg == "--video" or arg.startswith("--video=") for arg in detector_args)


def should_upload(upload, detector_args, detector_returncode):
    """Only a live game that ended with Esc, and only with --upload."""
    return upload and not is_replay(detector_args) and detector_returncode == 0


def upload_to_s3(video):
    from badminton_tracker.cloud.storage import bucket_name, s3_client, upload_recording

    upload_recording(video, s3_client(), bucket_name())


def upload_after_game(started, find=newest_recording_since, upload=upload_to_s3):
    """Upload the recording made since started. A failed upload keeps it on the Mac."""
    video = find(started)
    if video is None:
        print("No new recording to upload.")
        return
    try:
        upload(video)
    except Exception as error:  # no internet, no AWS login, no bucket...
        print(f"Upload failed: {error}")
        print(f"The recording is still on this Mac. Try again with: python run_upload.py {video}")


def local_network_address():
    """The Mac's address on the Wi-Fi, for the phone. No packet is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
        except OSError:
            return ""


def game_service_args(detector_args):
    """A --video replay starts without a coin toss."""
    return ["--replay"] if is_replay(detector_args) else []


def docker_compose(*args, **kwargs):
    return subprocess.run(["docker", "compose", *args], cwd=FOLDER, **kwargs)


def start(script, *args):
    return subprocess.Popen([PYTHON, str(FOLDER / script), *args], cwd=FOLDER)


def stop(process, wait_seconds=STOP_SECONDS):
    """Wait for a service to stop by itself, then ask it to."""
    if process.poll() is not None:
        return
    try:
        process.wait(timeout=wait_seconds)
    except subprocess.TimeoutExpired:
        process.terminate()
        process.wait()


def run_services(detector_args):
    """Returns the detector's exit code: 0 after Esc, None after Ctrl+C."""
    interrupted = False
    game_args = game_service_args(detector_args)
    game = start("run_game_service.py", *game_args)
    game_started = time.monotonic()
    detector = start("run_detector.py", *detector_args)
    try:
        while detector.poll() is None:
            if game.poll() is not None:
                if game.returncode == 0:
                    break  # Esc in the scoreboard: the detector stops too
                if time.monotonic() - game_started < SHORTEST_RUN_SECONDS:
                    print("The game service stopped straight after starting, so everything stops.")
                    break
                print("The game service stopped. Starting it again: it picks up the score from Redis.")
                game = start("run_game_service.py", *game_args)
                game_started = time.monotonic()
            time.sleep(0.2)
    except KeyboardInterrupt:
        interrupted = True  # Ctrl+C reaches the services too, and they stop
    finally:
        stop(detector)
        # After Esc it stops by itself. After an error, ask it straight away.
        stop(game, STOP_SECONDS if detector.returncode == 0 else 0)
    return None if interrupted else detector.returncode


def main():
    detector_args, upload = launcher_args(sys.argv[1:])
    started = time.time()
    environment = dict(os.environ, HOST_IP=local_network_address())
    print("Starting Redis, the phone scoreboard and the dashboard in Docker...")
    if docker_compose("up", "-d", "--build", "--wait", env=environment).returncode != 0:
        sys.exit("Docker didn't start. Open Docker Desktop, wait for it to say it's running, and try again.")
    # The Go server prints the address to open on the phone.
    server_log = subprocess.Popen(["docker", "compose", "logs", "--follow", "--no-log-prefix", "scoreboard"],
                                  cwd=FOLDER)
    print(dashboard_message())
    detector_returncode = None
    try:
        detector_returncode = run_services(detector_args)
    finally:
        server_log.terminate()
        print("Stopping Redis, the phone scoreboard and the dashboard...")
        docker_compose("down", "--volumes")
        print("Stopped.")
    if should_upload(upload, detector_args, detector_returncode):
        upload_after_game(started)


if __name__ == "__main__":
    main()
