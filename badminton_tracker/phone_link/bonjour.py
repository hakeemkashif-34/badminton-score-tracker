"""Publishes badminton.local on the Wi-Fi with Bonjour (mDNS), so iPhones can
open http://badminton.local instead of the Mac's IP address.

It answers for the name only while run_game is running. If Bonjour can't
start (no network, or the name is taken), advertise() gives None and the
IP address link is used instead.
"""

NAME = "badminton.local"
SERVICE_TYPE = "_http._tcp.local."
SERVICE_NAME = f"Badminton Score.{SERVICE_TYPE}"


class Advertisement:
    def __init__(self, zeroconf, info):
        self.zeroconf = zeroconf
        self.info = info

    def close(self):
        try:
            self.zeroconf.unregister_service(self.info)
        finally:
            self.zeroconf.close()


def _zeroconf():
    from zeroconf import IPVersion, Zeroconf

    return Zeroconf(ip_version=IPVersion.V4Only)


def advertise(host_ip, port, make=_zeroconf):
    """Publishes badminton.local at host_ip. An Advertisement to close later, or None."""
    if not host_ip:
        return None
    try:
        from zeroconf import ServiceInfo

        info = ServiceInfo(SERVICE_TYPE, SERVICE_NAME, port=port, server=f"{NAME}.",
                           parsed_addresses=[host_ip], properties={"path": "/"})
        zeroconf = make()
    except Exception as error:  # zeroconf missing, or no network
        print(f"Bonjour didn't start ({error}), so the phone link is the IP address.")
        return None
    try:
        zeroconf.register_service(info)
    except Exception as error:  # the name is taken, or multicast is blocked
        print(f"Bonjour didn't start ({error}), so the phone link is the IP address.")
        zeroconf.close()
        return None
    return Advertisement(zeroconf, info)
