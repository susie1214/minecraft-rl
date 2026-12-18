#!/usr/bin/env bash
# Restore the B pre-fight master save into server_endtest, start that server on 25565 and rejoin the client.
# usage: bash restart_endtest.sh [noreset]
set -u
ROOT=/c/Reinforce_Agent/minecraft-rl
MASTER=/c/Reinforce_Agent/backups/world_endB_prefight_master
PY=/c/Reinforce_Agent/.venv/Scripts/python.exe
cd "$ROOT"
"$PY" -c "
from mcrl import rcon as R
try:
    c=R.Rcon(password=R.find_password(('server_endtest',)), timeout=3); c.cmd('stop'); print('stopped running server')
except Exception as e: print('no server running')" 2>&1 | grep -iv "password ="
for i in $(seq 1 40); do tasklist | grep -q "^java.exe" || break; sleep 2; done
if [ "${1:-}" != "noreset" ]; then
  rm -rf server_endtest/world && cp -r "$MASTER" server_endtest/world && echo "restored master save"
fi
powershell -NoProfile -Command "\$j='C:\Users\ONYU\AppData\Local\Packages\Microsoft.4297127D64EC6_8wekyb3d8bbwe\LocalCache\Local\runtime\java-runtime-epsilon\windows-x64\java-runtime-epsilon\bin\java.exe'; \$p=Start-Process -FilePath \$j -ArgumentList '-Xms1G','-Xmx3G','-jar','server.jar','--nogui' -WorkingDirectory 'C:\Reinforce_Agent\minecraft-rl\server_endtest' -RedirectStandardOutput 'C:\Reinforce_Agent\minecraft-rl\server_endtest\console_detached.log' -RedirectStandardError 'C:\Reinforce_Agent\minecraft-rl\server_endtest\console_detached.err' -WindowStyle Hidden -PassThru; \$p.Id" </dev/null >/dev/null 2>&1
for i in $(seq 1 60); do grep -q "Done (" server_endtest/console_detached.log 2>/dev/null && break; sleep 2; done
grep -o "Done ([0-9.]*s)" server_endtest/console_detached.log
timeout 300 "$PY" -u relaunch_game.py 2>&1 | tail -2
