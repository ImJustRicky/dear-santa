"""The owner's limits. A request is inside them only if OpenShell's prover proves the WHOLE resulting policy stays inside."""
import copy, json, os, pathlib, re, subprocess, tempfile
import yaml
from osapi import to_yaml_shape

HOME = pathlib.Path(os.environ.get("DEAR_SANTA_HOME", pathlib.Path.home() / ".dear-santa"))

def folder(box):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", box): raise ValueError("odd sandbox name")
    return HOME / box

def build(start, owner):
    """Starting policy + what the owner would ever allow = the most this agent may ever have."""
    top = copy.deepcopy(start); rules = top.setdefault("network_policies", {}) or {}
    for i, r in enumerate(owner["never_beyond"]):
        extra = set(r) - {"host", "port", "method", "path", "program", "why"}
        if extra: raise ValueError(f"limits.yaml: not understood: {sorted(extra)}")
        rules[f"limit_{i}"] = {"name": f"limit_{i}", "binaries": [{"path": r.get("program", "/usr/bin/curl")}], "endpoints": [{
            "host": r["host"], "port": r.get("port", 443), "protocol": "rest", "enforcement": "enforce",
            "rules": [{"allow": {"method": r["method"], "path": r["path"]}}]}]}
    top["network_policies"] = rules; return top

def init(box, start, owner_file):
    """Taken once, before the agent ever runs, so nothing the agent gets later can widen its own limits."""
    d = folder(box); d.mkdir(parents=True, exist_ok=True, mode=0o700)
    if (d / "limits.yaml").exists(): raise SystemExit(f"{box} already has limits. Delete {d} yourself if you mean to start over.")
    owner = yaml.safe_load(pathlib.Path(owner_file).read_text())
    (d / "limits.yaml").write_text(yaml.safe_dump(build(start, owner), sort_keys=False)); (d / "owner.yaml").write_text(yaml.safe_dump(owner, sort_keys=False))

def words(box):
    """The owner's own lines, to show beside the letter."""
    f = folder(box) / "owner.yaml"
    return [dict(why=str(r.get("why", "")), rule=f"{r['method']} {r['host']}{r['path']}") for r in yaml.safe_load(f.read_text())["never_beyond"]] if f.exists() else []

def check(box, policy):
    """(True, '') only for a proof. Anything else, including an error or a timeout, is (False, why)."""
    limits = folder(box) / "limits.yaml"
    if not limits.exists(): return False, "this sandbox has no limits yet"
    try:
        shape = to_yaml_shape(policy)
        with tempfile.NamedTemporaryFile("w", suffix=".yaml") as f:
            yaml.safe_dump(shape, f, sort_keys=False); f.flush()
            r = subprocess.run(["openshell-prover", "check", f.name, "--boundary", str(limits), "--output", "json", "--timeout", "5s"], capture_output=True, text=True, timeout=10)
        d = json.loads(r.stdout[r.stdout.index("{"):])
    except Exception as e: return False, f"could not be checked ({type(e).__name__})"
    if r.returncode == 0 and d.get("result") == "within_boundary": return True, ""
    if d.get("result") == "exceeds_boundary":
        c = d.get("counterexample") or {}
        return False, "outside the owner's limits" + (f": {c.get('method')} https://{c.get('host')}{c.get('path')}" if c.get("host") else "")
    return False, f"could not be proven inside the limits ({d.get('result')})"
