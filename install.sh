#!/usr/bin/env bash
# install.sh               add Dear Santa to an OpenShell v0.1.12 you already have (Linux)
# install.sh --tools-only  the letter and the prover check, without the lock
# install.sh --uninstall   take it all out again
#
# Outside this folder it touches only: ~/.local/bin/dear-santa, ~/.config/openshell/gateway.toml (a copy is kept
# next to it), ~/.config/systemd/user/dear-santa-lock.service, and ~/.dear-santa, where your limits are saved.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"; ROOT=$PWD; WANT=0.1.12; HOW=${1:-}
BIN="$HOME/.local/bin/dear-santa"; TOML="$HOME/.config/openshell/gateway.toml"; UNIT="$HOME/.config/systemd/user/dear-santa-lock.service"; HOME_DIR="$HOME/.dear-santa"
say() { printf '\033[1m%s\033[0m\n' "$*"; }; stop() { printf 'Stopped: %s\n' "$*" >&2; exit 1; }
cut_block() { cp -p "$TOML" "$TOML.before-dear-santa"; sed -i '/^# >>> dear-santa$/,/^# <<< dear-santa$/d' "$TOML"; }

if [ "$HOW" = --uninstall ]; then
  [ ! -f "$UNIT" ] || { systemctl --user disable --now dear-santa-lock 2>/dev/null || true; rm -f "$UNIT"; }
  [ ! -f "$TOML" ] || cut_block; rm -f "$BIN"; rm -rf out/venv pb
  say "Dear Santa is out. Restart your OpenShell gateway to finish: systemctl --user restart openshell-gateway"; echo "Your limits are still in $HOME_DIR. Delete that folder if you don't need them."; exit 0
fi
[ -z "$HOW" ] || [ "$HOW" = --tools-only ] || stop "I don't know '$HOW'. Use no option, --tools-only or --uninstall."

say "1/3  Checking OpenShell"
for c in openshell openshell-prover python3 curl; do command -v "$c" >/dev/null || stop "$c is missing."; done
openshell --version | grep -qF "$WANT" || stop "this needs OpenShell v$WANT. You have: $(openshell --version)"

say "2/3  Installing Dear Santa in this folder"
mkdir -p out pb "$HOME/.local/bin" "$HOME_DIR"; chmod 700 "$HOME_DIR"
[ -x out/venv/bin/pip ] || python3 -m venv out/venv || stop "Python can't make a virtual environment. On Ubuntu: sudo apt-get install python3-venv"
out/venv/bin/pip -q install 'grpcio==1.*' 'grpcio-tools==1.*' protobuf pyyaml
P=(openshell sandbox datamodel options gateway_interceptor extension)
for p in "${P[@]}"; do curl -fsSL "https://raw.githubusercontent.com/ai-openshell/openshell/v$WANT/proto/$p.proto" -o "pb/$p.proto"; done
out/venv/bin/python -m grpc_tools.protoc -Ipb --python_out=pb --grpc_python_out=pb "${P[@]/%/.proto}"
cat > "$BIN" <<SH
#!/usr/bin/env bash
export PB_DIR='$ROOT/pb' PYTHONUNBUFFERED=1
if [ "\${1:-}" = lock ]; then exec '$ROOT/out/venv/bin/python' '$ROOT/santa/lock.py' 'unix://$HOME_DIR/lock.sock'; fi
exec '$ROOT/out/venv/bin/python' '$ROOT/santa/santa.py' "\$@"
SH
chmod 755 "$BIN"
[ "$HOW" != --tools-only ] || { say "Done, without the lock."; exit 0; }

say "3/3  Adding the lock to your gateway's settings"
mkdir -p "$(dirname "$TOML")"; [ -f "$TOML" ] || { printf '[openshell]\nversion = 2\n' > "$TOML"; chmod 600 "$TOML"; }
cut_block
{ printf '# >>> dear-santa\n[[openshell.gateway.interceptors]]\nname = "dear-santa"\ngrpc_endpoint = "unix://%s"\nfailure_policy = "fail_closed"\nbinding_policy = "exact"\ntimeout = "15s"\n' "$HOME_DIR/lock.sock"
  for r in ApproveDraftChunk ApproveAllDraftChunks UpdateConfig AttachSandboxProvider UpdateProvider UpdateProviderProfiles; do printf '\n[[openshell.gateway.interceptors.bindings]]\nrpc = "openshell.v1.OpenShell/%s"\nphases = ["validate"]\n' "$r"; done; printf '# <<< dear-santa\n'; } >> "$TOML"
mkdir -p "$(dirname "$UNIT")"; printf '[Unit]\nDescription=Dear Santa: the lock on OpenShell approvals\n\n[Service]\nExecStart=%s lock\nRestart=always\n\n[Install]\nWantedBy=default.target\n' "$BIN" > "$UNIT"

say "Installed. Two steps are left:"
cat <<T
  1. Start the lock, then restart your OpenShell gateway:
       systemctl --user daemon-reload && systemctl --user enable --now dear-santa-lock
       systemctl --user restart openshell-gateway
     (No systemd? Keep "dear-santa lock" running in its own terminal.)
  2. Switch it on. This also tries the lock, and tells you if it isn't working:
       dear-santa on
T
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo '  "dear-santa" not found? Run: export PATH="$HOME/.local/bin:$PATH"';; esac
