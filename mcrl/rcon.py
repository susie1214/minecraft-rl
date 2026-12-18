"""Minimal Source RCON client (the protocol the vanilla server speaks)."""
import os
import socket
import struct


def find_password(folders=("server_pixel", "server")):
    """RCON password from MCRL_RCON_PASSWORD, else from a local server.properties (never stored in code)."""
    if os.environ.get("MCRL_RCON_PASSWORD"):
        return os.environ["MCRL_RCON_PASSWORD"]
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for folder in folders:
        path = os.path.join(here, folder, "server.properties")
        if os.path.exists(path):
            for line in open(path, encoding="utf8"):
                if line.startswith("rcon.password="):
                    return line.split("=", 1)[1].strip()
    raise RuntimeError("set MCRL_RCON_PASSWORD or rcon.password in server/server.properties")


class Rcon:
    def __init__(self, host="127.0.0.1", port=None, password=None, timeout=10.0):
        port = port or int(os.environ.get("MCRL_RCON_PORT", 25575))
        password = password or find_password()
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self._id = 0
        if self._request(3, password)[0] == -1:
            raise PermissionError("RCON authentication failed")

    def _request(self, kind, body):
        self._id += 1
        data = struct.pack("<ii", self._id, kind) + body.encode("utf8") + b"\x00\x00"
        self.sock.sendall(struct.pack("<i", len(data)) + data)
        size = struct.unpack("<i", self._recv(4))[0]
        payload = self._recv(size)
        rid, _ = struct.unpack("<ii", payload[:8])
        return rid, payload[8:-2].decode("utf8", "replace")

    def _recv(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("RCON connection closed")
            buf += chunk
        return buf

    def cmd(self, command):
        return self._request(2, command)[1]

    def close(self):
        self.sock.close()
