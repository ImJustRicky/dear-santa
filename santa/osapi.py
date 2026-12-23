"""Thin client for the OpenShell v0.1.12 gateway API, plus the policy converter the prover needs."""
import os, pathlib, sys
import grpc
from google.protobuf.json_format import MessageToDict
sys.path.insert(0, os.environ.get("PB_DIR", "pb"))
import openshell_pb2 as pb, openshell_pb2_grpc as rpc, datamodel_pb2 as dm

WS = dm.WorkspaceSelector(workspace="default")

class Gateway:
    def __init__(self, target="127.0.0.1:17670"):
        d = pathlib.Path.home() / ".config/openshell/gateways/openshell/mtls"
        cred = grpc.ssl_channel_credentials((d / "ca.crt").read_bytes(), (d / "tls.key").read_bytes(), (d / "tls.crt").read_bytes())
        self.stub = rpc.OpenShellStub(grpc.secure_channel(target, cred))
    def drafts(self, box):
        return list(self.stub.GetDraftPolicy(pb.GetDraftPolicyRequest(sandbox=box, workspace_scope=WS), timeout=20).chunks)
    def applied(self, box):
        """True once the sandbox itself reports it is running the newest policy."""
        s = self.stub.GetSandboxPolicyStatus(pb.GetSandboxPolicyStatusRequest(sandbox=box, workspace_scope=WS), timeout=20)
        return s.active_version >= s.revision.version
    def approve(self, box, chunk):
        return self.stub.ApproveDraftChunk(pb.ApproveDraftChunkRequest(sandbox=box, workspace_scope=WS, chunk_id=chunk.id, review_token=chunk.review_token), timeout=30)
    def approve_all(self, box):
        return self.stub.ApproveAllDraftChunks(pb.ApproveAllDraftChunksRequest(sandbox=box, workspace_scope=WS), timeout=30)
    def reject(self, box, chunk_id, reason):
        return self.stub.RejectDraftChunk(pb.RejectDraftChunkRequest(sandbox=box, workspace_scope=WS, chunk_id=chunk_id, reason=reason), timeout=30)

INTERNAL = {"advisor_proposed", "provider_credentialed", "token_grant_owner"}     # gateway markers OpenShell's own YAML leaves out
ENUMS = {"enforcement": "NETWORK_ENFORCEMENT_MODE_", "access": "NETWORK_ACCESS_PRESET_"}

def _endpoint(e):
    out = {}
    for k, v in e.items():
        if k in INTERNAL: continue
        if k in ENUMS: v = v.removeprefix(ENUMS[k]).lower().replace("_", "-")
        elif k == "rules":
            for r in v:
                if set(r) != {"allow"} or set(r["allow"]) - {"method", "path"}: raise ValueError(f"rule not understood: {r}")
        elif k not in {"host", "port", "ports", "protocol", "path", "allowed_ips"}: raise ValueError(f"endpoint field not understood: {k}")
        out[k] = v
    if "ports" in out:                                              # the prover refuses both forms at once
        out.pop("port", None)
        if len(out["ports"]) == 1: out["port"] = out.pop("ports")[0]
    return out

def to_yaml_shape(policy):
    """SandboxPolicy message -> the YAML schema. Anything unfamiliar raises, so it can never be silently dropped."""
    d = MessageToDict(policy, preserving_proto_field_name=True)
    out = {"version": d.pop("version", 1)}
    if "filesystem" in d: out["filesystem_policy"] = {"include_workdir": False, **d.pop("filesystem")}
    for k in ("landlock", "process"):
        if d.get(k): out[k] = d[k]
        d.pop(k, None)
    out["network_policies"] = {n: {**r, "endpoints": [_endpoint(e) for e in r.get("endpoints", [])]} for n, r in d.pop("network_policies", {}).items()}
    if d: raise ValueError(f"policy sections not understood: {sorted(d)}")
    return out

def normal(shape):
    """Order- and default-insensitive form, for comparing our conversion with OpenShell's own YAML."""
    s = {k: v for k, v in shape.items() if v}
    fs = dict(s.get("filesystem_policy") or {})
    s["filesystem_policy"] = {"include_workdir": bool(fs.get("include_workdir")), "read_only": sorted(fs.get("read_only") or []), "read_write": sorted(fs.get("read_write") or [])}
    s["network_policies"] = {n: {**r, "endpoints": [_endpoint(dict(e)) for e in r.get("endpoints", [])]} for n, r in (s.get("network_policies") or {}).items()}
    return s
