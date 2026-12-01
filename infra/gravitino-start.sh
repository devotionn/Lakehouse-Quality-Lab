#!/bin/bash
set -eu
cd /opt/gravitino
test -n "$GRAVITINO_INITIAL_ADMIN_PASSWORD"
python docker/rewrite_gravitino_server_config.py
python - <<'PY'
from pathlib import Path
path = Path("conf/gravitino.conf")
overrides = {
    "gravitino.authenticators":"basic",
    "gravitino.server.rest.extensionPackages":"org.apache.gravitino.idp.web.rest.feature",
    "gravitino.authorization.enable":"true",
    "gravitino.authorization.serviceAdmins":"admin",
    "gravitino.auxService.names":"",
}
lines = [line for line in path.read_text().splitlines()
         if line.split("=",1)[0].strip() not in overrides]
path.write_text("\n".join(lines + [f"{key} = {value}" for key,value in overrides.items()])+"\n")
PY
export SKIP_CONFIG_REWRITE=true
exec bash docker/docker-entrypoint.sh
