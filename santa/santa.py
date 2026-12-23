"""Dear Santa: an agent's access requests as one letter, each checked against limits the owner wrote.

  santa.py on                     let agents ask, switch automatic approval off, and try the lock
  santa.py init BOX limits.yaml   save the limits before the agent first runs
  santa.py letter BOX             print the letter
  santa.py yes|no BOX ID          answer one request (first letters of the ID are enough)
  santa.py end BOX                the run is over: take every Yes back and wait until OpenShell has applied it
  santa.py serve BOX              the letter as a web page with buttons, on this computer only"""
import json, os, pathlib, re, secrets, socket, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs
import grpc, yaml
import limits
from osapi import Gateway

gw = Gateway()

def logs(box): return subprocess.run(["openshell", "logs", box, "--since", "8760h", "-n", "2000"], capture_output=True, text=True, timeout=30).stdout

def wait_applied(box, since, seconds=60):
    """OpenShell needs a few seconds to put a change in force. Don't say it's done before the sandbox reports it. (Not read from the log: the agent can put words there.)"""
    while time.time() < since + seconds:
        if gw.applied(box): return round(time.time() - since)
        time.sleep(1)
    raise SystemExit("OpenShell did not confirm the change in time. Treat the old access as still open.")

def save(f, d): t = f.with_name(f"{f.name}.{threading.get_ident()}"); t.write_text(json.dumps(d)); os.replace(t, f)      # whole or not at all: the page may be reading

def answers(box, new=None):
    f = limits.folder(box) / "answers.json"; d = json.loads(f.read_text()) if f.exists() else {}
    if new: d.update(new); save(f, d)
    return d

def asks(box):
    """The agent's own requests, newest version of each. Which ones are the agent's comes from OpenShell's log, not from the agent."""
    mine = set(re.findall(r"(?m)^\[[\d.]+\] \[sandbox\s*\] [^\n]*?CONFIG:PROPOSED \[\w+\] agent_authored proposal chunk:([0-9a-f-]{36})", logs(box))); said, out, seen = answers(box), [], set()
    f = limits.folder(box) / "agent-ids.json"                  # OpenShell keeps only its last 2000 log lines, so remember what we saw
    if f.parent.exists(): mine |= set(json.loads(f.read_text())) if f.exists() else set(); save(f, sorted(mine))
    drafts = gw.drafts(box)
    for c in sorted(drafts, key=lambda c: c.status != "approved"):      # an open door is shown before a newer copy of the same request
        what = tuple(sorted(f"{r.allow.method} https://{e.host}{r.allow.path}" for e in c.proposed_rule.endpoints for r in e.rules)) or ("a request without exact pages",)
        if c.id not in mine or what in seen: continue
        seen.add(what); ok, why = limits.check(box, c.candidate_effective_policy)
        state = "yes" if c.status == "approved" else said.get(c.id) or ("open" if ok else "refused")
        out.append(dict(id=c.id, what=what, reason=c.rationale, risk=c.validation_result.split("\n")[0], inside=ok, why=why, state=state, chunk=c))
    first = {}                                                 # keep the order they were first asked in, whatever happens to them later
    for i, c in enumerate(reversed(drafts)): first.setdefault(tuple(sorted(f"{r.allow.method} https://{e.host}{r.allow.path}" for e in c.proposed_rule.endpoints for r in e.rules)), i)
    return sorted(out, key=lambda a: first.get(a["what"], 0))

def find(box, start):
    hit = [a for a in asks(box) if a["id"].startswith(start)]
    if len(start) < 4 or len(hit) != 1: raise SystemExit("no such request")
    return hit[0]

def yes(box, start):
    a = find(box, start)
    if not a["inside"]: raise SystemExit(f"There is no Yes for this one: {a['why']}")
    t, rule = time.time(), a["chunk"].proposed_rule
    for again in (True, True, False):                          # an earlier Yes makes OpenShell look at the other requests again. Look again too, and go on only if nothing got worse
        try: gw.approve(box, a["chunk"]); break
        except grpc.RpcError as e:
            if not again or "refetch and review again" not in (e.details() or ""): raise SystemExit(f"OpenShell refused: {e.details()}")
        b = next((b for b in asks(box) if b["id"] == a["id"]), None)
        if not b or b["chunk"].proposed_rule != rule or not b["inside"] or b["state"] != "open" or b["risk"] != a["risk"] and "no new findings" not in b["risk"]: raise SystemExit("This request changed while you were reading. Read it again.")
        a = b
    return f"Yes. In force after {wait_applied(box, t)} seconds, for this run only."

def no(box, start):
    a = find(box, start)
    if a["state"] in ("yes", "ending"): raise SystemExit("You already said Yes to this one. End the run to take it back.")
    answers(box, {a["id"]: "no"})
    if a["chunk"].status == "pending": gw.reject(box, a["id"], "The owner said no")
    return "No. It stays blocked."

def end(box):
    open_ = [c for c in gw.drafts(box) if c.status == "approved"]; ids = {c.id for c in open_} | {i for i, w in answers(box).items() if w == "ending"}
    if not ids: return "Nothing to take back."
    t = time.time(); answers(box, dict.fromkeys(ids, "ending"))          # not "over" until the sandbox says so
    for c in open_: gw.reject(box, c.id, "The run is over")
    took = wait_applied(box, t); answers(box, dict.fromkeys(ids, "over"))
    return f"{len(ids)} Yes taken back. In force after {took} seconds."

WORDS = {"yes": "YES, for this run", "no": "NO", "over": "YES, but that run is over", "ending": "being taken back. Treat it as still open", "refused": "NO YES POSSIBLE", "open": "waiting for you"}

def letter(box):
    out = ["Dear Santa,", "", "I got stuck on these. May I?", ""]
    for i, a in enumerate(asks(box), 1):
        out += [f"{i}. {ascii(w)[1:-1]}" for w in a["what"]] + [f"   I said:            \"{''.join(ch for ch in ' '.join(a['reason'].split()) if ch.isprintable())[:160]}\"", f"   OpenShell's check: {a['risk'].removeprefix('prover: ')}",
                f"   Your limits:       {'inside' if a['inside'] else a['why']}", f"   Answer:            {WORDS[a['state']]}" + (f"   [{a['id'][:8]}]" if a["state"] == "open" else ""), ""]
    return "\n".join(out + ["Your agent"])

SAW = re.compile(r"(?m)^\[(\d+\.\d+)\] \[sandbox\s*\] \[OCSF\s*\] \[ocsf\] (HTTP:\w+|NET:OPEN|CONFIG:PROPOSED) \[\w+\] (.*)$")
def activity(box, keep=7):
    """What OpenShell let through, blocked, or was asked, newest first. Calls to the agent's own model are left out."""
    out = []
    for t, kind, rest in SAW.findall(logs(box)):
        if kind == "CONFIG:PROPOSED": m = re.match(r"agent_authored proposal chunk:\S+ on (\S+?):\d+ \[(\w+) (\S+?)\]", rest); word = "Asked"
        elif kind == "NET:OPEN": m = re.match(r"DENIED \S+ -> (\S+?):\d+()()", rest); word = "Blocked"
        else: m = re.match(r"(?:ALLOWED|DENIED) (\w+) https?://([^/\s]+)(\S*)", rest); word = "Blocked" if rest.startswith("DENIED") else "Allowed"
        if not m: continue
        host, verb, path = (m[2], m[1], m[3]) if kind.startswith("HTTP") else m.groups()
        if host in ("api.openai.com", "api.anthropic.com", "policy.local"): continue
        row = [t, word, host, f"{verb} {path}".strip() or "connection refused"]
        if not out or out[-1][1:] != row[1:]: out.append(row)
    return sorted(out, key=lambda r: float(r[0]), reverse=True)[:keep]

def on():
    """Set OpenShell up for Dear Santa, then try the lock for real: ask OpenShell for something it must refuse."""
    run = lambda *a: subprocess.run(["openshell", *a], capture_output=True, text=True, timeout=60)
    for key, value in (("proposal_approval_mode", "manual"), ("agent_policy_proposals_enabled", "true")):
        r = run("settings", "set", "--global", "--key", key, "--value", value, "--yes")
        if "failed closed" in " ".join((r.stderr + r.stdout).replace("│", " ").split()): raise SystemExit("The lock is NOT running, so OpenShell refuses. Start it: systemctl --user start dear-santa-lock")
        if r.returncode: raise SystemExit(f"OpenShell would not change {key}: {(r.stderr or r.stdout).strip()}")
    try: gw.approve_all("dear-santa-try"); said = "nothing"      # no sandbox has this name, so nothing happens if the lock is missing
    except grpc.RpcError as e: said = e.details() or str(e.code())
    if "Dear Santa's lock" not in said: raise SystemExit(f"The lock is NOT in place. Restart your OpenShell gateway, then try again: systemctl --user restart openshell-gateway\nOpenShell said: {said}")
    return "Ready. Agents can ask, automatic approval is off, and the lock works."

def lock_running():
    try:
        with socket.socket(socket.AF_UNIX) as s: s.settimeout(1); s.connect(str(limits.HOME / "lock.sock")); return True
    except OSError: return False

def serve(box, port=8484):
    """The letter as a page, on this computer only."""
    key, one = secrets.token_urlsafe(16), threading.Lock()     # the key stops other web pages from pressing the buttons; one answer at a time
    source = (pathlib.Path(__file__).parent / "letter.html").read_text(encoding="utf-8")
    def data():
        rows = [dict(id=a["id"], what=a["what"], reason=" ".join(a["reason"].split())[:300], risk=a["risk"].removeprefix("prover: ").capitalize(), inside=a["inside"], state=a["state"]) for a in asks(box)]
        return dict(box=box, lock=lock_running(), asks=rows, limits=limits.words(box), live=activity(box))
    class Desk(BaseHTTPRequestHandler):
        def send(self, code, text="", kind="text/plain", **head):
            body = text.encode(); head = {"Content-Type": f"{kind}; charset=utf-8", "Content-Length": str(len(body)), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", **head}
            self.send_response(code); [self.send_header(k, v) for k, v in head.items()]; self.end_headers(); self.wfile.write(body)
        def mine(self): return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")
        def do_GET(self):
            if not self.mine() or self.path not in ("/", "/data"): return self.send(404)
            if self.path == "/data":
                try: return self.send(200, json.dumps(data()), "application/json")
                except Exception as e: return self.send(503, type(e).__name__)
            n = secrets.token_urlsafe(12)
            self.send(200, source.replace("%NONCE%", n).replace("%KEY%", key), "text/html", **{"Content-Security-Policy": f"default-src 'none'; style-src 'nonce-{n}'; script-src 'nonce-{n}'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"})
        def do_POST(self):
            form = parse_qs(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 2000)).decode()); get = lambda k: form.get(k, [""])[0]
            if not self.mine() or not secrets.compare_digest(get("key").encode(), key.encode()): return self.send(403, "no")
            try:
                with one: text = end(box) if get("say") == "end" else {"yes": yes, "no": no}[get("say")](box, get("id"))
            except SystemExit as e: return self.send(409, str(e))
            except KeyError: return self.send(400, "no")
            except grpc.RpcError as e: return self.send(409, f"OpenShell refused: {e.details()}")
            print(text, flush=True); self.send(200, text)
        def log_message(self, *a): pass
    print(f"The letter is at http://127.0.0.1:{port}/", flush=True); ThreadingHTTPServer(("127.0.0.1", port), Desk).serve_forever()

if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["on"]: print(on())
    elif len(a) == 3 and a[0] == "init":
        if gw.drafts(a[1]): raise SystemExit("This sandbox already has requests. Limits must be saved before the agent runs.")
        own = subprocess.run(["openshell", "sandbox", "get", a[1], "--policy-only"], capture_output=True, text=True, check=True).stdout
        limits.init(a[1], yaml.safe_load(own), a[2]); (limits.HOME / "sealed").touch(); print(f"Limits saved for {a[1]}.")
    elif len(a) == 2 and a[0] in ("letter", "end", "serve"): print({"letter": letter, "end": end, "serve": serve}[a[0]](a[1]))
    elif len(a) == 3 and a[0] in ("yes", "no"): print({"yes": yes, "no": no}[a[0]](a[1], a[2]))
    else: raise SystemExit(__doc__)
