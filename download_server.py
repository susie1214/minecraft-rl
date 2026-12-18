"""Download the official vanilla server jar from Mojang's version manifest and check its SHA-1."""
import hashlib
import json
import os
import sys
import urllib.request

MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"


def main(version="26.1.2", folder="server"):
    manifest = json.load(urllib.request.urlopen(MANIFEST))
    entry = next(v for v in manifest["versions"] if v["id"] == version)
    meta = json.load(urllib.request.urlopen(entry["url"]))
    server = meta["downloads"]["server"]
    data = urllib.request.urlopen(server["url"]).read()
    if hashlib.sha1(data).hexdigest() != server["sha1"]:
        sys.exit("SHA-1 mismatch, download aborted")
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), folder, "server.jar")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    print(f"saved {out} ({len(data) / 1e6:.1f} MB), needs Java {meta['javaVersion']['majorVersion']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
