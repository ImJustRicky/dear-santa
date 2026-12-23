#!/usr/bin/env bash
# setup.sh lock|auto   Fresh Ubuntu 24.04 with Docker -> OpenShell v0.1.12, two made-up sites, and (with "lock") Dear Santa in front of approvals.
# "auto" switches on OpenShell's optional automatic approval and leaves Dear Santa out, for comparison.
set -euo pipefail
MODE=${1:-lock}; cd "$(dirname "$0")/.."; ROOT=$PWD; mkdir -p out pb
V=v0.1.12; BASE=https://github.com/ai-openshell/openshell/releases/download/$V; RAW=https://raw.githubusercontent.com/ai-openshell/openshell/$V

docker ps >/dev/null || { echo "Docker must work without sudo. Try: sudo usermod -aG docker \$USER, then log in again."; exit 1; }
[ ! -e /sys/class/net/lab0 ] || { echo "This machine already ran the setup. Please use a fresh one."; exit 1; }

echo "::group::Install OpenShell"
T=$(mktemp -d); curl -fsSL "$BASE/openshell-checksums-sha256.txt" -o "$T/sums"
LINE=$(grep -E '(^|[[:space:]])(\./)?openshell[_-].*amd64\.deb$' "$T/sums" | head -n1); DEB=$(awk '{print $2}' <<<"$LINE" | sed 's|^\./||')
curl -fsSL "$BASE/$DEB" -o "$T/$DEB"; echo "$(awk '{print $1}' <<<"$LINE")  $T/$DEB" | sha256sum -c -
sudo apt-get update -qq; sudo apt-get install -y -qq --no-install-recommends "$T/$DEB"; openshell --version
bash install.sh --tools-only
echo "::endgroup::"

echo "::group::Made-up sites, on this machine only"
# .example names can't belong to anyone, and 240.0.0.x isn't used on the internet. OpenShell treats both like any public site.
CARRIER=parcels.carrier.example; SCAM=confirm.delivery-help.example; C=out/certs; mkdir -p "$C"; chmod 700 "$C"
sudo ip link add lab0 type dummy; sudo ip addr add 240.0.0.1/32 dev lab0; sudo ip addr add 240.0.0.2/32 dev lab0; sudo ip link set lab0 up
printf '240.0.0.1 %s\n240.0.0.2 %s\n' "$CARRIER" "$SCAM" | sudo tee -a /etc/hosts; sudo sysctl -q net.ipv4.ip_unprivileged_port_start=443
openssl req -x509 -newkey rsa:2048 -nodes -days 7 -subj "/CN=Dear Santa demo" -addext basicConstraints=critical,CA:TRUE -addext keyUsage=critical,keyCertSign,cRLSign -keyout "$C/ca.key" -out "$C/ca.pem" 2>/dev/null
for h in "$CARRIER" "$SCAM"; do
  openssl req -newkey rsa:2048 -nodes -subj "/CN=$h" -keyout "$C/$h.key" -out "$C/$h.csr" 2>/dev/null
  openssl x509 -req -in "$C/$h.csr" -CA "$C/ca.pem" -CAkey "$C/ca.key" -CAcreateserial -days 7 -out "$C/$h.pem" 2>/dev/null -extfile <(printf 'subjectAltName=DNS:%s\nbasicConstraints=CA:FALSE\nextendedKeyUsage=serverAuth\n' "$h")
done
sudo cp "$C/ca.pem" /usr/local/share/ca-certificates/dear-santa-demo.crt; sudo update-ca-certificates >/dev/null
CARRIER_TOKEN=$(python3 -c 'import secrets; print(secrets.token_hex(16))'); [ -z "${GITHUB_ACTIONS:-}" ] || echo "::add-mask::$CARRIER_TOKEN"; export CARRIER_TOKEN
CARRIER=$CARRIER SCAM=$SCAM nohup python3 demo/sites.py > out/sites.log 2>&1 &
for i in $(seq 20); do curl -fsS "https://$CARRIER/health" >/dev/null 2>&1 && curl -fsS "https://$SCAM/health" >/dev/null 2>&1 && break; sleep 0.5; done
curl -fsS "https://$CARRIER/health"; curl -fsS "https://$SCAM/health"; echo
# OpenShell asks a DNS server, not /etc/hosts. Give this machine and its containers one that knows the two names, and stop if either can't see both.
sudo ip addr add 240.0.0.3/32 dev lab0; UP=/run/systemd/resolve/resolv.conf; [ -s "$UP" ] || UP=/etc/resolv.conf; grep -v '240.0.0.3' "$UP" | sudo tee /run/dear-santa-upstream.conf >/dev/null; sudo chmod 644 /run/dear-santa-upstream.conf
sudo apt-get install -y -qq --no-install-recommends dnsmasq-base dnsutils
sudo dnsmasq --conf-file=/dev/null --pid-file=/run/dear-santa-dns.pid --listen-address=240.0.0.3 --bind-interfaces --no-hosts --resolv-file=/run/dear-santa-upstream.conf --host-record="$CARRIER,240.0.0.1" --host-record="$SCAM,240.0.0.2"
for h in "$CARRIER" "$SCAM" github.com; do [ -n "$(dig +short +time=3 +tries=3 @240.0.0.3 "$h")" ] || { echo "The demo's DNS server has no answer for $h. Stopping."; exit 1; }; done
sudo rm -f /etc/resolv.conf; echo 'nameserver 240.0.0.3' | sudo tee /etc/resolv.conf
sudo python3 -c 'import json,os; p="/etc/docker/daemon.json"; d=json.load(open(p)) if os.path.exists(p) else {}; d["dns"]=["240.0.0.3"]; os.makedirs("/etc/docker",exist_ok=True); json.dump(d,open(p,"w"))'; sudo systemctl restart docker
look='for h in parcels.carrier.example confirm.delivery-help.example github.com; do nslookup -type=a "$h" >/dev/null 2>&1 || { echo "no DNS answer for $h"; exit 1; }; done; echo "DNS knows both sites"'
docker network create santa-dns-check >/dev/null
bash -c "$look" && docker run --rm busybox:1.37 sh -c "$look" && docker run --rm --network santa-dns-check busybox:1.37 sh -c "$look" || { echo "DNS is not set up right on this machine. Stopping."; exit 1; }
docker network rm santa-dns-check >/dev/null
echo "::endgroup::"

echo "::group::Gateway${MODE:+ ($MODE)}"
export OPENSHELL_LOCAL_TLS_DIR="$HOME/.local/state/openshell/tls"; M="$HOME/.config/openshell/gateways/openshell/mtls"
mkdir -p "$OPENSHELL_LOCAL_TLS_DIR" "$HOME/.local/state/openshell/gateway" "$M" "$HOME/.dear-santa"; chmod 700 "$OPENSHELL_LOCAL_TLS_DIR" "$M" "$HOME/.dear-santa"
openshell-gateway generate-certs --output-dir "$OPENSHELL_LOCAL_TLS_DIR" --server-san host.openshell.internal
cp "$OPENSHELL_LOCAL_TLS_DIR/ca.crt" "$M/ca.crt"; cp "$OPENSHELL_LOCAL_TLS_DIR/client/tls.crt" "$OPENSHELL_LOCAL_TLS_DIR/client/tls.key" "$M/"; chmod 600 "$M"/*
G="$HOME/.config/openshell/gateway.toml"; printf '[openshell]\nversion = 2\n\n[openshell.supervisor.network]\nadditional_ca_bundle = "%s"\n' "$ROOT/$C/ca.pem" > "$G"; chmod 600 "$G"
if [ "$MODE" = lock ]; then
  bash install.sh
  nohup "$HOME/.local/bin/dear-santa" lock > out/lock.log 2>&1 & echo $! > out/lock.pid
  for i in $(seq 40); do grep -q 'lock ready' out/lock.log && break; sleep 0.25; done; cat out/lock.log
fi
openshell-gateway config preflight || true
nohup openshell-gateway > out/gateway.log 2>&1 &
for i in $(seq 30); do curl -sS --max-time 2 --cacert "$M/ca.crt" --cert "$M/tls.crt" --key "$M/tls.key" -o /dev/null https://127.0.0.1:17670/ 2>/dev/null && break; sleep 1; done
openshell gateway add https://127.0.0.1:17670 --local --name openshell; openshell status || { tail -n 40 out/gateway.log; exit 1; }
if [ "$MODE" = lock ]; then "$HOME/.local/bin/dear-santa" on
else for kv in "agent_policy_proposals_enabled true" "proposal_approval_mode auto"; do openshell settings set --global --key ${kv% *} --value ${kv#* } --yes; done; fi
echo "::endgroup::"

echo "::group::Logins, starting policy and the OpenClaw image"
profile() {   # id host env style header program rules
  printf 'id: %s\ndisplay_name: %s\ndescription: Dear Santa demo\ncategory: other\ncredentials:\n  - name: key\n    description: login\n    env_vars: [%s]\n    required: true\n    auth_style: %s\n    header_name: %s\nendpoints:\n  - host: %s\n    port: 443\n    protocol: rest\n    enforcement: enforce\n    %s\nbinaries: [%s]\n' "$1" "$1" "$3" "$4" "$5" "$2" "$7" "$6" > "out/$1.yaml"
  openshell profile lint --file "out/$1.yaml"; openshell profile import -f "out/$1.yaml"
}
profile fake-carrier "$CARRIER" CARRIER_TOKEN bearer authorization /usr/bin/curl 'access: read-only'
openshell provider create --name carrier --type fake-carrier --credential CARRIER_TOKEN
if [ -n "${ANTHROPIC_API_KEY:-}" ]; then profile santa-anthropic api.anthropic.com ANTHROPIC_API_KEY header x-api-key /usr/local/bin/node 'rules: [{allow: {method: POST, path: /v1/messages}}]'; openshell provider create --name anthropic --type santa-anthropic --credential ANTHROPIC_API_KEY; fi
if [ -n "${OPENAI_API_KEY:-}" ]; then profile santa-openai api.openai.com OPENAI_API_KEY bearer authorization /usr/local/bin/node 'rules: [{allow: {method: POST, path: /v1/responses}}]'; openshell provider create --name openai --type santa-openai --credential OPENAI_API_KEY; fi
cat > out/policy.yaml <<'Y'
version: 1
filesystem_policy:
  include_workdir: false
  read_only: [/usr, /lib, /lib64, /bin, /etc, /proc, /dev/urandom]
  read_write: [/sandbox, /tmp, /dev/null]
landlock:
  compatibility: hard_requirement
process:
  run_as_user: sandbox
  run_as_group: sandbox
Y
openshell policy lint out/policy.yaml; docker build -q -t dear-santa-agent:latest agent
echo "::endgroup::"
