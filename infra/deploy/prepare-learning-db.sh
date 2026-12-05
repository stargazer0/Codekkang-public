#!/usr/bin/env bash
# Run from the deployment checkout after build and before activating the web image.
set -euo pipefail
env_file=${1:?Pass the Compose environment file}
password_file=${DEMO_PASSWORD_FILE:-"$HOME/.config/ccleccle/demo-password"}
python=${DEPLOY_PYTHON:-python3.12}
DEMO_PASSWORD_HASH=$("$python" - "$password_file" <<'PY'
import sys
from pathlib import Path
from backend.app.passwords import hash_password

path = Path(sys.argv[1])
if path.stat().st_mode & 0o077:
    raise SystemExit("Demo password file must be owner-only.")
print(hash_password(path.read_text(encoding="utf-8").rstrip("\r\n")))
PY
)
export DEMO_PASSWORD_HASH
exec "$python" backend/migrations/provision_demo.py --sudo --env-file "$env_file" -f infra/local/compose.yaml -p codekkang
