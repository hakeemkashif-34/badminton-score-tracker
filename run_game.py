"""Start everything for a game, with one command:

    python run_game.py [--camera N | --video PATH] [--imgsz 960] [--conf 0.5] [--max-out 4] [--slide-radius 5] [--recalibrate] [--upload] [--k8s] [--no-dashboard]

1. Redis, the phone scoreboard server, the match history service, the
   rules service, and the Prometheus and Grafana monitoring dashboard, in
   Docker Compose (or a local kind cluster with --k8s)
2. The game service: scoreboard, voice, coin toss and keys
3. The detector service: camera, calibration and landing rules, with
   the options above

With --upload, a live game that ends with Esc uploads its recording,
calibration file and call pictures to S3 (see run_upload.py), and adds
the recording's S3 path to the saved match. Off by default.
With --k8s, the services in Docker run in Kubernetes (kind) instead.
With --no-dashboard, Prometheus and Grafana aren't started.

A small window shows the link to open on the phone, http://badminton.local
(published with Bonjour, with the IP address link as a fallback), and a
QR code. Closing it doesn't stop the game.

Esc (End game) in either window ends the game, and so does the end of a
--video replay: the match is saved to the match history, and the phone
shows a View Report button until you press Enter here, which stops
everything. Keys pressed before that message are ignored, so an early
Enter can't skip the report.
A replay starts by itself with Player A serving: no coin toss.
If the game service stops on its own, it is started again and picks up
the same score from Redis.
Needs Docker Desktop running.
"""

import os
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from badminton_tracker.claude_api import load_env_file
from badminton_tracker.cloud.storage import newest_recording_since
from badminton_tracker.phone_link.bonjour import advertise
from badminton_tracker.phone_link.links import phone_links, port_is_free
from badminton_tracker.services.output import print_line_by_line

print_line_by_line()

FOLDER = Path(__file__).resolve().parent
PYTHON = sys.executable
# Give a service this long to stop by itself after the other one did.
STOP_SECONDS = 5
# A game service that stops sooner than this after starting isn't started again.
SHORTEST_RUN_SECONDS = 5
DASHBOARD_URL = "http://localhost:3000"
PHONE_PORT = 8080
LAUNCHER_FLAGS = {"--upload", "--k8s", "--no-dashboard"}


@dataclass(frozen=True)
class Options:
    upload: bool = False
    k8s: bool = False
    dashboard: bool = True


def dashboard_message():
    return f"Dashboard: open {DASHBOARD_URL} on this Mac"


def launcher_options(argv):
    """(the detector's options, Options). --upload, --k8s and --no-dashboard
    are run_game.py's own and aren't passed on."""
    detector_args = [arg for arg in argv if arg not in LAUNCHER_FLAGS]
    return detector_args, Options(upload="--upload" in argv, k8s="--k8s" in argv,
                                  dashboard="--no-dashboard" not in argv)


def launcher_args(argv):
    """(the detector's options, whether to upload)."""
    detector_args, options = launcher_options(argv)
    return detector_args, options.upload


def compose_args(dashboard):
    """Prometheus and Grafana are in the dashboard profile."""
    return ["--profile", "dashboard"] if dashboard else []


def should_show_report(detector_returncode):
    """After Esc or the end of a replay. Not after a crash or Ctrl+C."""
    return detector_returncode == 0


END_GAME_MESSAGE = "Esc = End game, in either window: saves the match and shows the report on the phone."


def report_message(link):
    return ("End game: the match is saved.\n"
            f"Match report: tap View Report on the phone scoreboard, {link}\n"
            "Press Enter here when you're done to stop everything.")


def flush_typed_keys(fd=None):
    """Throws away keys typed into the terminal before now, such as an Enter
    pressed during the game. Does nothing if it isn't a terminal."""
    try:
        import termios
    except ImportError:
        return  # Windows
    try:
        termios.tcflush(sys.stdin.fileno() if fd is None else fd, termios.TCIFLUSH)
    except (OSError, ValueError, termios.error):
        pass  # no terminal: a pipe, or pytest


def wait_for_enter(prompt, read=input, flush=flush_typed_keys):
    """Waits for a new Enter. Ctrl+C or a closed terminal stop waiting too."""
    flush()
    try:
        read(prompt)
    except (KeyboardInterrupt, EOFError):
        print()
    return None


def recording_s3_path(bucket, keys):
    """The S3 path of the video among the uploaded keys."""
    video = next(key for key in keys if key.endswith(".mp4"))
    return f"s3://{bucket}/{video}"


def is_replay(detector_args):
    return any(arg == "--video" or arg.startswith("--video=") for arg in detector_args)


def should_upload(upload, detector_args, detector_returncode):
    """Only a live game that ended with Esc, and only with --upload."""
    return upload and not is_replay(detector_args) and detector_returncode == 0


def upload_to_s3(video):
    """Returns the recording's S3 path."""
    from badminton_tracker.cloud.storage import bucket_name, s3_client, upload_recording

    bucket = bucket_name()
    return recording_s3_path(bucket, upload_recording(video, s3_client(), bucket))


def upload_after_game(started, find=newest_recording_since, upload=upload_to_s3):
    """Upload the recording made since started. Returns what upload returns
    (the S3 path), or None. A failed upload keeps it on the Mac."""
    video = find(started)
    if video is None:
        print("No new recording to upload.")
        return None
    try:
        return upload(video)
    except Exception as error:  # no internet, no AWS login, no bucket...
        print(f"Upload failed: {error}")
        print(f"The recording is still on this Mac. Try again with: python run_upload.py {video}")
        return None


def attach_recording_to_match(s3_path):
    """Adds the recording's S3 path to the match the game service just saved."""
    import grpc
    import redis

    from badminton_tracker.history.client import MatchHistoryClient
    from badminton_tracker.services.bus import REDIS_URL
    from badminton_tracker.services.events import LAST_MATCH_KEY

    try:
        match_id = redis.Redis.from_url(REDIS_URL, decode_responses=True).get(LAST_MATCH_KEY)
    except redis.ConnectionError:
        match_id = None
    if not match_id:
        print("No saved match to add the recording to.")
        return
    client = MatchHistoryClient()
    try:
        client.attach_recording(match_id.strip('"'), s3_path)
        print(f"Added the recording to the saved match: {s3_path}")
    except grpc.RpcError as error:
        print(f"Couldn't add the recording to the saved match: {error.details()}")
    finally:
        client.close()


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


def compose_files(port_80):
    """compose.port80.yaml adds port 80, so the phone link needs no port."""
    files = ["-f", "compose.yaml"]
    return files + ["-f", "compose.port80.yaml"] if port_80 else files


def link_window_command(links):
    command = [PYTHON, "-m", "badminton_tracker.phone_link.window", "--shown", links.shown, "--qr", links.qr]
    return command + ["--fallback", links.fallback] if links.fallback else command


def start_link_window(links, popen=subprocess.Popen):
    """The start-up window with the phone link and QR code. It is its own
    program, so closing it doesn't stop the game. None if it can't open."""
    try:
        return popen(link_window_command(links), cwd=FOLDER)
    except OSError as error:
        print(f"Couldn't open the phone link window: {error}")
        return None


def print_phone_links(links):
    print(f"Phone scoreboard: open {links.shown} on your phone (same Wi-Fi as this Mac)")
    if links.fallback:
        print(f"If that doesn't open, use {links.fallback}")


def docker_compose(*args, **kwargs):
    return subprocess.run(["docker", "compose", *args], cwd=FOLDER, **kwargs)


class ComposeServices:
    """Redis, the scoreboard, match history, rules service and dashboard in Docker Compose."""

    def __init__(self, dashboard, host_ip, port_80=False):
        self.profile = compose_args(dashboard)
        self.files = compose_files(port_80)
        self.environment = dict(os.environ, HOST_IP=host_ip)

    def start(self):
        return docker_compose(*self.files, *self.profile, "up", "-d", "--build", "--wait",
                              env=self.environment).returncode == 0

    def follow_scoreboard_log(self):
        # The Go server prints the address to open on the phone.
        return subprocess.Popen(["docker", "compose", "logs", "--follow", "--no-log-prefix", "scoreboard"],
                                cwd=FOLDER)

    def stop(self):
        # The profile is always given, so the dashboard stops too if it is running.
        docker_compose(*self.files, *compose_args(True), "down", "--volumes", env=self.environment)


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
    detector_args, options = launcher_options(sys.argv[1:])
    load_env_file()  # ANTHROPIC_API_KEY from .env, for the rules service
    started = time.time()
    host_ip = local_network_address()
    # Port 80 lets the phone link be http://badminton.local. kind keeps 8080.
    port_80 = not options.k8s and port_is_free(80)
    what = "the services" + ("" if options.dashboard else " (no dashboard)")
    if options.k8s:
        from badminton_tracker.cluster.kind import KindCluster

        services = KindCluster(dashboard=options.dashboard)
        print(f"Starting {what} in Kubernetes (kind)...")
    else:
        services = ComposeServices(options.dashboard, host_ip, port_80)
        print(f"Starting {what} in Docker...")
    if not services.start():
        services.stop()
        sys.exit("The services didn't start. Open Docker Desktop, wait for it to say it's running, and try again.")
    server_log = services.follow_scoreboard_log()
    bonjour = advertise(host_ip, 80 if port_80 else PHONE_PORT)
    links = phone_links(host_ip, bonjour is not None, port_80)
    print_phone_links(links)
    link_window = start_link_window(links)
    if options.dashboard:
        print(dashboard_message())
    print(END_GAME_MESSAGE)
    detector_returncode = None
    try:
        detector_returncode = run_services(detector_args)
        # While the services are still up: the match history adds the S3 path.
        if should_upload(options.upload, detector_args, detector_returncode):
            s3_path = upload_after_game(started)
            if s3_path:
                attach_recording_to_match(s3_path)
        if should_show_report(detector_returncode):
            wait_for_enter(report_message(links.shown) + "\n")
    finally:
        if link_window is not None and link_window.poll() is None:
            link_window.terminate()
        if bonjour is not None:
            bonjour.close()
        server_log.terminate()
        print("Stopping the services...")
        services.stop()
        print("Stopped.")


if __name__ == "__main__":
    main()
