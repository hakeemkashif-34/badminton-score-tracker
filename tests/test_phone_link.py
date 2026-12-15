"""The start-up window on the Mac: the link to open on the phone, a QR code,
and what the phone can do.

The link is http://badminton.local, published with Bonjour (mDNS) so
iPhones can open it, on port 80. If Bonjour doesn't work, the link is the
Mac's IP address. The QR code always opens the IP address link, which
works on any Wi-Fi the phone and Mac share.
"""

import socket
import sys

import segno
import yaml

from badminton_tracker.phone_link.bonjour import NAME, advertise
from badminton_tracker.phone_link.links import (
    HEADLINE,
    WHAT_YOU_CAN_DO,
    phone_links,
    port_is_free,
    qr_matrix,
    window_text,
)
from run_game import FOLDER, compose_files, link_window_command, report_message, start_link_window


def test_with_bonjour_and_port_80_the_link_is_badminton_local():
    links = phone_links("192.168.1.23", bonjour=True, port_80=True)

    assert links.shown == "http://badminton.local"
    assert links.fallback == "http://192.168.1.23:8080"
    assert links.qr == "http://192.168.1.23:8080"


def test_without_port_80_the_name_keeps_the_port():
    links = phone_links("192.168.1.23", bonjour=True, port_80=False)

    assert links.shown == "http://badminton.local:8080"
    assert links.fallback == "http://192.168.1.23:8080"


def test_without_bonjour_the_link_is_the_ip_address():
    links = phone_links("192.168.1.23", bonjour=False, port_80=True)

    assert links.shown == "http://192.168.1.23:8080"
    assert links.fallback == ""
    assert links.qr == "http://192.168.1.23:8080"


def test_without_a_network_the_link_is_localhost():
    links = phone_links("", bonjour=False, port_80=False)

    assert links.shown == "http://localhost:8080"
    assert links.qr == "http://localhost:8080"


def test_the_window_says_what_to_do():
    text = window_text(phone_links("192.168.1.23", bonjour=True, port_80=True))

    assert text[0] == "Open this on your phone to watch the score live" == HEADLINE
    assert "http://badminton.local" in text
    assert "If that doesn't open, use http://192.168.1.23:8080" in text
    assert "What you can do on the phone:" in text
    assert text[-3:] == ["1. Watch the score live", "2. Ask any rules question mid-game",
                         "3. Get a match report after the game"]
    assert len(WHAT_YOU_CAN_DO) == 3


def test_no_fallback_line_when_the_link_is_the_ip_address():
    text = window_text(phone_links("192.168.1.23", bonjour=False, port_80=True))

    assert not any("doesn't open" in line for line in text)


def test_qr_code_has_a_white_border_round_it():
    matrix = qr_matrix("http://192.168.1.23:8080")
    plain = [list(row) for row in segno.make("http://192.168.1.23:8080", error="m").matrix]

    assert len(matrix) == len(plain) + 8  # 4 white squares on each side
    assert all(value == 0 for value in matrix[0] + matrix[-1])
    assert [row[4:-4] for row in matrix[4:-4]] == plain


class FakeZeroconf:
    def __init__(self, error=None):
        self.error = error
        self.registered = []
        self.unregistered = []
        self.closed = False

    def register_service(self, info):
        if self.error:
            raise self.error
        self.registered.append(info)

    def unregister_service(self, info):
        self.unregistered.append(info)

    def close(self):
        self.closed = True


def test_bonjour_publishes_badminton_local_at_the_macs_address():
    zeroconf = FakeZeroconf()

    advert = advertise("192.168.1.23", 80, make=lambda: zeroconf)

    info = zeroconf.registered[0]
    assert NAME == "badminton.local"
    assert info.server == "badminton.local."
    assert info.parsed_addresses() == ["192.168.1.23"]
    assert info.port == 80
    advert.close()
    assert zeroconf.unregistered == [info]
    assert zeroconf.closed


def test_bonjour_that_fails_gives_none():
    zeroconf = FakeZeroconf(error=OSError("no multicast"))

    assert advertise("192.168.1.23", 80, make=lambda: zeroconf) is None
    assert zeroconf.closed


def test_no_bonjour_without_a_network():
    assert advertise("", 80, make=FakeZeroconf) is None


def test_a_port_in_use_is_not_free():
    with socket.socket() as busy:
        busy.bind(("0.0.0.0", 0))
        busy.listen()
        port = busy.getsockname()[1]

        assert port_is_free(port) is False


def test_a_port_nobody_uses_is_free():
    with socket.socket() as probe:
        probe.bind(("0.0.0.0", 0))
        port = probe.getsockname()[1]

    assert port_is_free(port) is True


def test_compose_adds_port_80_only_when_it_is_free():
    assert compose_files(port_80=False) == ["-f", "compose.yaml"]
    assert compose_files(port_80=True) == ["-f", "compose.yaml", "-f", "compose.port80.yaml"]
    extra = yaml.safe_load((FOLDER / "compose.port80.yaml").read_text())
    assert extra["services"]["scoreboard"]["ports"] == ["80:8080"]


def test_the_window_is_its_own_program_so_closing_it_doesnt_stop_the_game():
    links = phone_links("192.168.1.23", bonjour=True, port_80=True)

    command = link_window_command(links)

    assert command[:3] == [sys.executable, "-m", "badminton_tracker.phone_link.window"]
    assert "http://badminton.local" in command
    assert "http://192.168.1.23:8080" in command


def test_the_window_is_started_without_waiting_for_it():
    started = []

    class Process:
        def wait(self):
            raise AssertionError("the game doesn't wait for the window")

    process = start_link_window(phone_links("192.168.1.23", True, True),
                                popen=lambda command, **kwargs: started.append(command) or Process())

    assert isinstance(process, Process)
    assert started


def test_no_window_is_fine():
    def broken(command, **kwargs):
        raise OSError("no display")

    assert start_link_window(phone_links("192.168.1.23", True, True), popen=broken) is None


def test_report_message_gives_the_phone_link():
    message = report_message("http://badminton.local")

    assert "http://badminton.local" in message
    assert "View Report" in message


def test_bonjour_and_qr_libraries_are_in_the_requirements():
    requirements = (FOLDER / "requirements.txt").read_text()

    assert "zeroconf" in requirements
    assert "segno" in requirements
