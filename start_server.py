"""Start a local Minecraft training server (folder given as argument, default server/) with the launcher's Java runtime."""
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, sys.argv[1] if len(sys.argv) > 1 else "server")


def find_java():
    if os.environ.get("MC_JAVA"):
        return os.environ["MC_JAVA"]
    pattern = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Packages", "Microsoft.4297127D64EC6_*",
                           "LocalCache", "Local", "runtime", "java-runtime-epsilon", "**", "bin", "java.exe")
    hits = glob.glob(pattern, recursive=True)
    return hits[0] if hits else "java"


def main():
    eula = os.path.join(SERVER, "eula.txt")
    if not os.path.exists(eula) or "eula=true" not in open(eula).read():
        sys.exit("Read https://aka.ms/MinecraftEULA and, if you agree, write eula=true into server/eula.txt.")
    if not os.path.exists(os.path.join(SERVER, "server.jar")):
        sys.exit("server/server.jar is missing: run python download_server.py first.")
    java = find_java()
    print("java:", java)
    subprocess.run([java, "-Xms1G", "-Xmx3G", "-jar", "server.jar", "--nogui"], cwd=SERVER)


if __name__ == "__main__":
    main()
