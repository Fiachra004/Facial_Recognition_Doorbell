import socket
import ssl
import subprocess
import time
import urllib
from urllib.error import URLError

from logger import Logger


class NetworkManager:
    def __init__(self, port, domain, token, ddns_update_interval=300):
        self.domain = domain
        self.token = token
        self.ddns_update_interval = ddns_update_interval

        self.open_port(port)
        self.time_at_last_update = time.time()
        self.update_ddns(force_update=True)

    def open_port(self, port):
        # Attempt to connect to a random local ip address to get its own local ip address
        # Required for automatic port forwarding to access outside local network
        temp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        temp_socket.settimeout(0)

        try:
            temp_socket.connect(("10.254.254.254", 1))
            local_ip = temp_socket.getsockname()[0]
        except Exception:
            local_ip = None
        finally:
            temp_socket.close()

        if local_ip is None:
            Logger.critical("Failed to get local ip address")
            return

        try:
            subprocess.run(["upnpc", "-a", local_ip, str(port), str(port), "tcp"])
        except subprocess.CalledProcessError:
            Logger.critical("miniupnpc failed to run")
        except FileNotFoundError:
            Logger.critical("miniupnpc is not installed or not detected")

    def update_ddns(self, force_update=False):
        # Only update DDNS preiodically
        time_since_last_update = time.time() - self.time_at_last_update

        if time_since_last_update < self.ddns_update_interval and not force_update:
            return

        # Sends a web request to following url to update the dns with our public ip
        payload = urllib.parse.urlencode({"domains": self.domain, "token": self.token})
        url = "https://www.duckdns.org/update?{}".format(payload)

        try:
            context = ssl._create_unverified_context()
            with urllib.request.urlopen(url, context=context) as response:
                ddns_response = response.read().decode()

                if ddns_response == "OK":
                    Logger.info("DDNS successfully updated ip address")
                else:
                    Logger.critical("DDNS response bad. Failed to update ip address")
        except URLError:
            Logger.critical("DDNS failed to update ip address")

        self.time_at_last_update = time.time()
