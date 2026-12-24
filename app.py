#!/usr/bin/env python3
"""SignBridge Counter: two-way accessible service counter.
Live mode uses Sign-Speak /v1 API when SIGN_SPEAK_API_KEY is set.
Demo mode is clearly labelled and never pretends to be live recognition.
"""
import json, os, threading, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
API_BASE = os.environ.get("SIGN_SPEAK_API_BASE", "https://api.sign-speak.com/v1")
API_KEY = os.environ.get("SIGN_SPEAK_API_KEY", "")

def api_call(path, payload=None, method="POST"):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(API_BASE + path, data=data,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            try: out = json.loads(body or b"{}")
            except Exception: out = {"raw_bytes": len(body)}
            loc = r.headers.get("Location")
            if loc: out["_location"] = loc
            return out
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        raise RuntimeError(f"Sign-Speak {method} {path} HTTP {e.code}: {detail}") from None

def poll_job(path, timeout_s=180):
    """Poll a queued job until completed/failed. Path may be absolute URL from Location."""
    deadline = time.time() + timeout_s
    while True:
        job = api_call(path.replace(API_BASE, ""), None, "GET") if path.startswith(API_BASE) else api_call(path, None, "GET")
        status = str(job.get("status", "")).lower()
        if status in ("completed", "ready", "succeeded", "done"): return job
        if status in ("failed", "rejected", "error", "cancelled"):
            raise RuntimeError(f"Sign-Speak job {status}: {job.get('error') or job}")
        if time.time() > deadline: return job  # queued result is still honest output
        time.sleep(3)

def list_models():
    return api_call("/models", None, "GET")

def translate_sign(payload):
    """payload: {video_url} or {text} for demo phrases."""
    if API_KEY and payload.get("video_url"):
        job = api_call("/sign/translations", {"input": {"url": payload["video_url"]}, "model": os.environ.get("SIGN_SPEAK_MODEL", "iris.5.glance")})
        if job.get("_location"): job = poll_job(job["_location"])
        elif job.get("id") and str(job.get("status","")).lower() in ("queued","processing"):
            job = poll_job(f"/sign/translations/{job['id']}")
        return {"mode": "live", "endpoint": "POST /sign/translations", "model": os.environ.get("SIGN_SPEAK_MODEL", "iris.5.glance"), "result": job}
    text = (payload.get("text") or "I need help renewing my ID card").strip()
    return {"mode": "demo", "endpoint": "POST /sign/translations", "model": "iris.5.glance",
            "result": {"text": text, "segments": [{"start": 0.0, "end": 2.4, "text": text}], "note": "Demo mode: set SIGN_SPEAK_API_KEY for live IRIS 5."}}

def generate_sign(payload):
    text = (payload.get("text") or "").strip()
    if not text:
        raise ValueError("text required")
    if API_KEY:
        job = api_call("/sign/generations", {"input": {"text": text}, "model": os.environ.get("SIGN_SPEAK_GENERATE_MODEL", "slg.3.xs")})
        if job.get("_location"): job = poll_job(job["_location"])
        elif job.get("id") and str(job.get("status","")).lower() in ("queued","processing"):
            job = poll_job(f"/sign/generations/{job['id']}")
        return {"mode": "live", "endpoint": "POST /sign/generations", "result": job}
    return {"mode": "demo", "endpoint": "POST /sign/generations",
            "result": {"text": text, "avatar": "queued in live mode", "note": "Demo mode: set SIGN_SPEAK_API_KEY for live avatar video."}}

def speech(payload):
    text = (payload.get("text") or "").strip()
    if not text:
        raise ValueError("text required")
    if API_KEY:
        return {"mode": "live", "endpoint": "POST /audio/speech", "result": api_call("/audio/speech", {"input": text[:4096], "model": os.environ.get("SIGN_SPEAK_SPEECH_MODEL", "tts.1")})}
    return {"mode": "demo", "endpoint": "POST /audio/speech", "result": {"text": text, "note": "Browser speechSynthesis used in demo."}}

QUEUE_SERVICES = {"general": "S", "pharmacy": "P", "appointment": "A", "documents": "D"}
_queue_lock = threading.Lock()
_queue_counts = {name: 0 for name in QUEUE_SERVICES}
_queue_serving = {name: 0 for name in QUEUE_SERVICES}

def _service(payload):
    service = (payload.get("service") or "general").strip().lower()
    if service not in QUEUE_SERVICES:
        raise ValueError(f"unknown service: {service}")
    return service

def queue_ticket(payload):
    """Issue the next real queue ticket for a service counter."""
    service = _service(payload)
    with _queue_lock:
        _queue_counts[service] += 1
        number = _queue_counts[service]
        serving = _queue_serving[service]
    return {"ticket": f"{QUEUE_SERVICES[service]}-{number:03d}", "service": service,
            "number": number, "waiting_ahead": number - serving - 1,
            "now_serving": f"{QUEUE_SERVICES[service]}-{serving:03d}" if serving else None}

def queue_next(payload):
    """Staff calls the next waiting ticket; refuses when nobody waits."""
    service = _service(payload)
    with _queue_lock:
        if _queue_serving[service] >= _queue_counts[service]:
            raise ValueError(f"no one waiting for {service}")
        _queue_serving[service] += 1
        serving = _queue_serving[service]
        waiting = _queue_counts[service] - serving
    return {"now_serving": f"{QUEUE_SERVICES[service]}-{serving:03d}", "service": service,
            "number": serving, "still_waiting": waiting}

def queue_status(payload):
    """Read-only board: issued, now serving and waiting per service."""
    service = _service(payload)
    with _queue_lock:
        issued, serving = _queue_counts[service], _queue_serving[service]
    prefix = QUEUE_SERVICES[service]
    return {"service": service, "issued": issued,
            "now_serving": f"{prefix}-{serving:03d}" if serving else None,
            "next_ticket": f"{prefix}-{issued + 1:03d}",
            "waiting": issued - serving}

class H(BaseHTTPRequestHandler):
    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = (ROOT / "index.html").read_bytes()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        elif self.path == "/health":
            self.send_json({"ok": True, "live": bool(API_KEY), "service": "signbridge-counter"})
        else:
            self.send_json({"error": "not found"}, 404)
    def do_POST(self):
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            routes = {"/api/translate-sign": translate_sign, "/api/generate-sign": generate_sign, "/api/speech": speech, "/api/queue-ticket": queue_ticket, "/api/queue-next": queue_next, "/api/queue-status": queue_status}
            if self.path not in routes: return self.send_json({"error": "not found"}, 404)
            self.send_json(routes[self.path](payload))
        except Exception as e:
            self.send_json({"error": str(e)}, 400)
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print(f"SignBridge Counter on port {port} live={bool(API_KEY)}")
    HTTPServer((os.environ.get("HOST", "0.0.0.0"), port), H).serve_forever()
