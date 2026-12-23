"""The lock: plugs into OpenShell's own approval step (a gateway interceptor), so the limits hold even if
someone skips the letter and types `openshell rule approve`. If the lock is down, OpenShell refuses approvals."""
import os, sys, time
from concurrent import futures
import grpc
from google.protobuf.json_format import MessageToDict
sys.path.insert(0, os.environ.get("PB_DIR", "pb"))
import gateway_interceptor_pb2 as gi, gateway_interceptor_pb2_grpc as gig, extension_pb2 as ext
import limits
from osapi import Gateway

RPCS = ["ApproveDraftChunk", "ApproveAllDraftChunks", "UpdateConfig", "AttachSandboxProvider", "UpdateProvider", "UpdateProviderProfiles"]      # same list as in gateway.toml

def verdict(method, op, who):
    """None lets the call through. A string refuses it and is shown to whoever tried."""
    if method == "ApproveDraftChunk":
        box, token = op.get("sandbox", ""), op.get("reviewToken")
        chunk = next((c for c in Gateway().drafts(box) if c.id == op.get("chunkId")), None)
        if not chunk or not token: return "unknown request, or no review token"
        if chunk.review_token != token: return "the request changed since it was read. Read it again"      # OpenShell checks the same token again when it approves
        if len({b.path for b in chunk.proposed_rule.binaries}) != 1: return "a request must name exactly one program"      # OpenShell takes back only one
        ok, why = limits.check(box, chunk.candidate_effective_policy)
        return None if ok else why
    if method == "ApproveAllDraftChunks": return "approving everything at once is switched off. Answer one request at a time"
    if method == "UpdateConfig":
        if who.get("kind") == "sandbox": return None                                       # OpenShell's own start-up sync
        if op.get("policy") or op.get("mergeOperations"): return "direct policy changes are switched off. Change limits.yaml instead"
        key = op.get("settingKey", "").strip()                                             # OpenShell trims it too
        if key == "policy": return "direct policy changes are switched off. Change limits.yaml instead"
        if key == "proposal_approval_mode" and (op.get("deleteSetting") or op.get("settingValue", {}).get("stringValue") != "manual"):
            return "automatic approval is switched off"
        return None
    if (limits.HOME / "sealed").exists(): return "logins can't be added or widened while Dear Santa is guarding this gateway"
    return None

class Lock(gig.GatewayInterceptorServicer):
    def Describe(self, req, ctx):
        return gi.InterceptorManifest(name="dear-santa", failure_policy="fail_closed",
            extension=ext.PeerMetadata(protocol_version=ext.ProtocolVersion(major=1, minor=0), implementation_name="dear-santa/lock",
                implementation_version="1.0", supported_capabilities=["openshell.gateway-interceptor.contract"]),
            bindings=[gi.InterceptorBinding(id=m, selector=gi.InterceptorSelector(rpc="openshell.v1.OpenShell/" + m),
                phases=[gi.GATEWAY_INTERCEPTOR_PHASE_VALIDATE]) for m in RPCS])
    def Evaluate(self, ev, ctx):
        method = ev.method.rsplit("/", 1)[-1]; who = dict(ev.principal)
        try: why = verdict(method, MessageToDict(ev.validate.proposed_operation), who)
        except Exception as e: why = f"the lock could not check this ({type(e).__name__})"
        print(time.strftime("%H:%M:%S"), method, who.get("kind"), "REFUSED: " + why if why else "ok", flush=True)
        return gi.InterceptorResult(allowed=not why, reason=f"Dear Santa's lock: {why}" if why else "", status_code="PERMISSION_DENIED" if why else "")

if __name__ == "__main__":
    server = grpc.server(futures.ThreadPoolExecutor(8)); gig.add_GatewayInterceptorServicer_to_server(Lock(), server)
    assert server.add_insecure_port(sys.argv[1]); server.start(); print("lock ready", flush=True); server.wait_for_termination()
