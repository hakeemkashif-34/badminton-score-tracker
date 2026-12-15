"""Which link the phone should open, and the start-up window's QR code.

    shown     the link to type: http://badminton.local when Bonjour works
    fallback  the IP address link, in case the name doesn't open
    qr        the QR code always opens the IP address link, which works on
              any Wi-Fi the phone and the Mac share
"""

import socket
from dataclasses import dataclass

import segno

from badminton_tracker.phone_link.bonjour import NAME

SCOREBOARD_PORT = 8080
WINDOW_LINES = ["Follow the game live on your phone 📱", "Scan the QR code below"]
QR_BORDER = 4  # white squares round the code, so phone cameras can find it
QR_PIXELS = 380  # the most room the QR code takes in the window


@dataclass(frozen=True)
class PhoneLinks:
    shown: str
    qr: str
    fallback: str = ""


def phone_links(host_ip, bonjour, port_80):
    """bonjour: badminton.local is published. port_80: the scoreboard is on port 80 too."""
    ip_link = f"http://{host_ip or 'localhost'}:{SCOREBOARD_PORT}"
    if not host_ip or not bonjour:
        return PhoneLinks(shown=ip_link, qr=ip_link)
    name_link = f"http://{NAME}" if port_80 else f"http://{NAME}:{SCOREBOARD_PORT}"
    return PhoneLinks(shown=name_link, qr=ip_link, fallback=ip_link)


def port_is_free(port):
    """True if nothing on this Mac is using the port. On macOS anyone may use port 80."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(("0.0.0.0", port))
        except OSError:
            return False
    return True


def qr_matrix(link):
    """Rows of 1 (black) and 0 (white), with a white border."""
    code = [list(row) for row in segno.make(link, error="m").matrix]
    width = len(code[0]) + 2 * QR_BORDER
    blank = [[0] * width for _ in range(QR_BORDER)]
    return blank + [[0] * QR_BORDER + row + [0] * QR_BORDER for row in code] + [list(row) for row in blank]


def qr_square(matrix):
    """Pixels per QR square: as big as fits in QR_PIXELS, in whole pixels so it stays sharp."""
    return QR_PIXELS // len(matrix)


def window_text():
    """The 2 lines of the start-up window, above the QR code. Nothing else."""
    return list(WINDOW_LINES)
