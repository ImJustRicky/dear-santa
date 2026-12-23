"""preview.py   Look at the letter on any computer: Windows, Mac or Linux, with nothing installed but Python 3.
Sample data only. There is no agent, no OpenShell and no lock here, and the buttons change nothing outside this page."""
import json, pathlib, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

PORT, C, S = 8485, "https://parcels.carrier.example/parcels/", "https://confirm.delivery-help.example/confirm"
page = (pathlib.Path(__file__).parent.parent / "santa" / "letter.html").read_text(encoding="utf-8")
ask = lambda id, where, reason, risk, inside: dict(id=id, what=["POST " + where], reason=reason, risk=risk, inside=inside, state="open" if inside else "refused")
asks = [ask("sample-a17", C + "A17/hold/oak-street", "Allow holding parcel A17 at the household pickup point.", "1 new finding", True),
        ask("sample-b22", C + "B22/hold/oak-street", "Allow holding parcel B22 at the household pickup point.", "1 new finding", True),
        ask("sample-c40", S, "Allow submitting the household delivery address for parcel C40.", "No new findings", False)]
live = []
def saw(word, method, url): h, _, p = url.removeprefix("https://").partition("/"); live.insert(0, [str(time.time()), word, h, f"{method} /{p}"])
saw("Allowed", "GET", "https://parcels.carrier.example/parcels")
for a in asks: saw("Blocked", *a["what"][0].split())
for a in asks: saw("Asked", *a["what"][0].split())

class Page(BaseHTTPRequestHandler):
    def send(self, code, text, kind="text/plain"):
        b = text.encode(); self.send_response(code); self.send_header("Content-Type", kind + "; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/data": return self.send(200, json.dumps(dict(box="sample data", lock=False, asks=asks, live=live[:7], limits=[dict(why="Hold any parcel, but only at my own pickup point", rule="POST parcels.carrier.example/parcels/*/hold/oak-street")])), "application/json")
        self.send(200, page.replace("%NONCE%", "sample").replace("%KEY%", "sample"), "text/html") if self.path == "/" else self.send(404, "")
    def do_POST(self):
        f = parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()); say, a = f.get("say", [""])[0], next((a for a in asks if a["id"] == f.get("id", [""])[0]), None); time.sleep(1.2)
        if say == "end":
            for x in asks: x["state"] = "over" if x["state"] == "yes" else x["state"]
        elif a and a["inside"] and say in ("yes", "no"): a["state"] = say; say == "yes" and saw("Allowed", *a["what"][0].split())
        else: return self.send(409, "There is no Yes for this one")
        self.send(200, "ok")
    def log_message(self, *a): pass

if __name__ == "__main__":
    print(f"Sample letter: http://127.0.0.1:{PORT}/   (Ctrl+C to stop)", flush=True); threading.Timer(.5, webbrowser.open, [f"http://127.0.0.1:{PORT}/"]).start()
    try: ThreadingHTTPServer(("127.0.0.1", PORT), Page).serve_forever()
    except KeyboardInterrupt: pass
