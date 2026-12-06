#!/usr/bin/env bash
# Run as deploy on demo-server. Reuse the pinned host key and the live SSH master.
set -euo pipefail
umask 077
state="$HOME/.local/state/ccleccle/department-tunnel"
shared="$state/web"
socket="$shared/ai.sock"
destination="${COURSEWORK_SSH_DESTINATION:?Set COURSEWORK_SSH_DESTINATION to user@host}"
[[ "$destination" != -* && "$destination" != *[[:space:]]* ]] || exit 2
test -s "$state/known_hosts"
install -d -m 700 "$shared"
# UID 10001 runs the web image. Expose only this directory to Compose.
setfacl -m u:10001:rx "$shared"
# An interrupted SSH master can leave its socket name on disk. Check whether
# it still accepts local connections before asking a live master to forward it.
python3 - "$socket" <<'PY'
from pathlib import Path
import socket
import sys

path = Path(sys.argv[1])
if path.is_socket() and not path.is_symlink():
    with socket.socket(socket.AF_UNIX) as probe:
        probe.settimeout(2)
        try:
            probe.connect(str(path))
        except ConnectionRefusedError:
            path.unlink()
PY
control=(-S "$state/master")
forward=(-L "$socket:127.0.0.1:18080")
if ssh "${control[@]}" -O check "$destination" 2>/dev/null; then
    if ! test -S "$socket"; then
        ssh "${control[@]}" -O forward "${forward[@]}" "$destination"
    fi
else
    ssh -fNM "${control[@]}" "${forward[@]}" -L 127.0.0.1:28080:127.0.0.1:18080 \
        -o StreamLocalBindUnlink=yes -o ExitOnForwardFailure=yes \
        -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$state/known_hosts" \
        -o HostKeyAlgorithms=ssh-ed25519 -o ConnectTimeout=8 \
        -o ServerAliveInterval=30 -o ServerAliveCountMax=3 "$destination"
fi
setfacl -m u:10001:rw "$socket"
ssh "${control[@]}" -O check "$destination"
