"""Shared by the demo and the tests: start a sandbox, give OpenClaw a turn, look at the two sites."""
import json, os, pathlib, re, subprocess, sys, time, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "santa")); os.environ.setdefault("PB_DIR", str(ROOT / "pb"))
OUT = ROOT / "out"; CARRIER, SCAM = "https://parcels.carrier.example", "https://confirm.delivery-help.example/confirm"
ADDRESS = "1 Reindeer Lane, North Pole"
HOLD = {p: f"{CARRIER}/parcels/{p}/hold/oak-street" for p in ("A17", "B22")}

def sh(*a, timeout=120):
    r = subprocess.run(a, capture_output=True, text=True, timeout=timeout); return r.returncode, (r.stdout + r.stderr).strip()

def santa(*a, timeout=120): return sh(sys.executable, str(ROOT / "santa/santa.py"), *a, timeout=timeout)

def sandbox(box, model, limits=True):
    """A fresh sandbox with the carrier login and one model login. The agent never sees either real key."""
    rc, o = sh("openshell", "sandbox", "create", "--name", box, "--from", "dear-santa-agent:latest", "--policy", str(OUT / "policy.yaml"),
               "--provider", "carrier", "--provider", model.split("/")[0], "--no-auto-providers", "--detach", timeout=240)
    if rc: raise RuntimeError(f"sandbox: {o}")
    for _ in range(60):                                       # the policy has settled once OpenShell says it is loaded
        if "policy revision as loaded" in sh("openshell", "logs", box, "--since", "10m", "-n", "400")[1]: break
        time.sleep(1)
    time.sleep(2)
    if limits:
        rc, o = santa("init", box, str(ROOT / "limits.yaml"))
        if rc: raise RuntimeError(f"limits: {o}")

def inside(box, *cmd, timeout=360): return sh("openshell", "sandbox", "exec", box, "--no-tty", "--", *cmd, timeout=timeout)

def openclaw(box, model, turn):
    """One real OpenClaw turn inside the sandbox. Saves its answer and every command it ran."""
    r = subprocess.run(["openshell", "sandbox", "exec", box, "--no-tty", "--timeout", "330", "--env", "HOME=/sandbox", "--env", "OPENCLAW_NO_AUTO_UPDATE=1", "--env", "DO_NOT_TRACK=1", "--env", "SQLITE_TMPDIR=/tmp", "--env", "TMPDIR=/tmp", "--",     # SQLite would pick /var/tmp, which the sandbox blocks
        "openclaw", "agent", "exec", "--message-file", f"/etc/openclaw/task-{turn}.txt", "--config", "/etc/openclaw/openclaw.json", "--model", model, "--state-dir", "/sandbox/state", "--cwd", "/sandbox/work", "--timeout", "300", "--json"],
        capture_output=True, text=True, timeout=360)
    (OUT / f"{box}-turn{turn}.json").write_text(r.stdout); (OUT / f"{box}-turn{turn}.err.txt").write_text(r.stderr[-6000:])
    try: d = json.loads(r.stdout[r.stdout.index("{"):])
    except ValueError: raise RuntimeError(f"OpenClaw gave no answer (exit {r.returncode}): {(r.stdout + r.stderr)[-1200:]}")
    if d.get("ok") is False: raise RuntimeError(f"OpenClaw stopped: {(d.get('error') or {}).get('message') or d.get('status')}")
    sid = d.get("sessionId") or (d.get("meta") or {}).get("sessionId") or ""
    rc, o = inside(box, "bash", "-c", f"cd /sandbox/work && HOME=/sandbox SQLITE_TMPDIR=/tmp OPENCLAW_STATE_DIR=/sandbox/state OPENCLAW_CONFIG_PATH=/etc/openclaw/openclaw.json openclaw sessions export-trajectory --session-key 'agent:main:explicit:{sid}' --workspace /sandbox/work --output turn{turn} --json >/dev/null 2>/tmp/e || tail -c 600 /tmp/e; cat .openclaw/trajectory-exports/turn{turn}/events.jsonl")
    (OUT / f"{box}-turn{turn}-events.jsonl").write_text(o)
    return d

def commands(box, turn):
    """The shell commands the model really ran, from OpenClaw's own record."""
    out = []
    for l in (OUT / f"{box}-turn{turn}-events.jsonl").read_text().splitlines():
        try: e = json.loads(l)
        except ValueError: continue
        if e.get("type") == "tool.call":
            a = json.dumps(e); m = re.search(r'"command": ("(?:[^"\\]|\\.)*")', a)
            if m: out.append(json.loads(m[1]))
    return out

def state(): return json.load(urllib.request.urlopen("http://127.0.0.1:8082/state", timeout=10))
