"""web_server.py — optional webpage interface for AI Workflow Center.

Runs a small stdlib-only HTTP server in a daemon thread inside the launcher
process (toggled with the Webpage button in the Settings tab). Open the shown
URL from any phone, tablet or PC on the same network to monitor and control
the services, tail the logs, run commands, upload media files (Data Viewer)
and .exr files (Image Extractor) — the page is fully responsive and mirrors
the desktop themes, including a Matrix rain easter egg.

Auth: a random token is generated once, saved to the user config and must be
passed as ?token=... (the page stores it in localStorage). The server binds to
all LAN interfaces so other devices can reach it; do not expose it to the
internet (use a VPN like WireGuard/Tailscale instead of a port forward).

Service starts/restarts triggered from the webpage are queued as "web_action"
events; the launcher marks them so the service .bat files get
AI_WORKFLOW_NO_BROWSER=1 and no browser page of that service opens on the PC.
"""

import hmac
import json
import re
import shutil
import socket
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from launcher_config import (APP_DIR, APP_LABEL, IMG_OUTPUTS_ROOT, LOG_DIR,
                             LOG_SOURCES, PROCESS_SPECS, VERSION, format_uptime,
                             save_user_config)
from tools_backend import (extract_exr_file, find_magick, list_exr_files,
                           next_batch_dir, summarize_media_lines)
# Themes offered on the webpage. The desktop app keeps its own list in ui.py
# (Galaxy was removed there on request); the page keeps Galaxy because its CSS
# gradient background and gradient card borders look right there.
WEB_THEME_ORDER = ("dark", "light", "medieval", "bloodmoon", "voilet_respawn", "galaxy", "matrix")
WEB_THEME_LABELS = {
    "dark": "Dark",
    "light": "Light",
    "medieval": "Medieval",
    "bloodmoon": "Bloodmoon",
    "voilet_respawn": "Violet Respawn",
    "galaxy": "Galaxy",
    "matrix": "Matrix",
}

WEB_PORT = 8765
WEB_UPLOAD_DIR = APP_DIR / "Web_uploads"
MAX_UPLOAD = 2 * 1024 ** 3  # 2 GiB, EXR files can be large
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".svg": "image/svg+xml",
    ".txt": "text/plain; charset=utf-8",
    ".log": "text/plain; charset=utf-8",
}

_server = None
_thread = None
_token = ""
_port = WEB_PORT
_app = None
_lock = threading.Lock()

JOBS = {}
JOBS_LOCK = threading.Lock()


def web_server_running():
    return _server is not None


def _candidate_ips():
    """All private IPv4 addresses of this PC, best first: 192.168.x.x (home
    routers), then 172.16-31.x.x, then 10.x.x. VPN/virtual adapters usually
    live in 10.x, so the 192.168 address is the one a phone can reach."""
    import ipaddress
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.0.2.1", 80))  # no traffic is sent, only route lookup
            ips.add(s.getsockname()[0])
        finally:
            s.close()
    except Exception:
        pass
    try:
        _name, _aliases, addrs = socket.gethostbyname_ex(socket.gethostname())
        ips.update(addrs)
    except Exception:
        pass
    out = []
    for ip in ips:
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if a.version != 4 or a.is_loopback or a.is_link_local or not a.is_private:
            continue
        out.append(a)

    def rank(a):
        if a in ipaddress.ip_network("192.168.0.0/16"):
            return 0
        if a in ipaddress.ip_network("172.16.0.0/12"):
            return 1
        return 2
    out.sort(key=lambda a: (rank(a), int(a)))
    return [str(a) for a in out] or ["127.0.0.1"]


def web_lan_urls():
    if _server is None:
        return []
    return [f"http://{ip}:{_port}/?token={_token}" for ip in _candidate_ips()]


def web_lan_url():
    urls = web_lan_urls()
    return urls[0] if urls else ""


def start_web_server(app, port=None):
    """Start the webpage server (idempotent). Returns (ok, lan_url_or_error)."""
    global _server, _thread, _token, _port, _app
    with _lock:
        if _server is not None:
            return True, web_lan_url()
        cfg = getattr(app, "cfg", None)
        if cfg is None:
            cfg = {}
        _token = str(cfg.get("web_token") or "").strip()
        if len(_token) > 8:
            _token = ""  # old long token: replace with a short one
        if not _token:
            # short token, easy to type or copy on a phone (private LAN only)
            import secrets
            _token = "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789")
                             for _ in range(8))
        cfg["web_token"] = _token
        try:
            save_user_config(cfg)
        except Exception:
            pass
        if port is None:
            try:
                port = int(cfg.get("web_port") or WEB_PORT)
            except Exception:
                port = WEB_PORT
        _app = app
        try:
            srv = ThreadingHTTPServer(("0.0.0.0", int(port)), Handler)
        except OSError as exc:
            return False, f"port {port} is unavailable ({exc})"
        srv.daemon_threads = True
        _server = srv
        _port = srv.server_address[1]
        _thread = threading.Thread(target=srv.serve_forever,
                                   kwargs={"poll_interval": 0.5}, daemon=True)
        _thread.start()
        return True, web_lan_url()


def stop_web_server():
    global _server, _thread
    with _lock:
        srv = _server
        _server = None
        _thread = None
    if srv is not None:
        try:
            srv.shutdown()
            srv.server_close()
        except Exception:
            pass


def _safe_name(name):
    name = Path(str(name or "file")).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return (name[:120] or "file").lstrip(".")


def _tail(path, max_lines=250):
    try:
        data = Path(path).read_bytes()[-65536:]
        return "\n".join(data.decode("utf-8", "replace").splitlines()[-max_lines:])
    except Exception:
        return ""


def _state():
    app = _app
    services = {}
    for name, spec in PROCESS_SPECS.items():
        try:
            st = app.status.get(name, "stopped")
        except Exception:
            st = "stopped"
        usage = getattr(app, "usage", {}).get(name, {}) or {}
        uptime = ""
        if st == "running":
            since = getattr(app, "status_since", {}).get(name)
            if since:
                try:
                    uptime = format_uptime(max(0.0, time.monotonic() - since))
                except Exception:
                    uptime = ""
        gpu = usage.get("gpu")
        services[name] = {
            "label": spec["label"],
            "status": st,
            "cpu": round(float(usage.get("cpu") or 0.0), 1),
            "ram": int(usage.get("ram") or 0),
            "ram_gb": round(int(usage.get("ram") or 0) / 1024.0, 2),
            "gpu": (round(float(gpu), 1) if isinstance(gpu, (int, float)) else gpu),
            "uptime": uptime,
        }
    sources = dict(LOG_SOURCES)
    try:
        busy = bool(app.is_busy())
    except Exception:
        busy = False
    return {
        "ok": True,
        "label": APP_LABEL,
        "version": VERSION,
        "theme": getattr(app, "theme_name", "dark"),
        "themes": [{"name": n, "label": WEB_THEME_LABELS.get(n, n)} for n in WEB_THEME_ORDER],
        "services": services,
        "log_sources": list(sources.keys()),
        "busy": busy,
    }


def _prune_jobs(max_keep=50):
    """Keep the job registry bounded: drop the oldest finished jobs."""
    with JOBS_LOCK:
        finished = sorted((j for j in JOBS.values()
                           if j.get("status") in ("done", "error")),
                          key=lambda j: j.get("created") or 0)
        while len(JOBS) > max_keep and finished:
            JOBS.pop(finished.pop(0)["id"], None)


def _prune_uploads(max_keep=200):
    """Keep Web_uploads bounded: delete the oldest uploaded media files."""
    try:
        files = sorted((p for p in WEB_UPLOAD_DIR.iterdir() if p.is_file()),
                       key=lambda p: p.stat().st_mtime)
        while len(files) > max_keep:
            files.pop(0).unlink(missing_ok=True)
    except Exception:
        pass


def _get_job(job):
    with JOBS_LOCK:
        j = JOBS.get(job)
        return dict(j) if j else None


def _extract_worker(job, folder, files):
    app = _app
    try:
        with JOBS_LOCK:
            if job in JOBS:
                JOBS[job]["status"] = "running"
        cfg = getattr(app, "cfg", {}) or {}
        magick = find_magick(cfg.get("magick") or None)
        if magick is None:
            with JOBS_LOCK:
                if job in JOBS:
                    JOBS[job].update(status="error",
                                     error="magick.exe not found on the PC (set its path in the desktop Settings tab)")
            return
        try:
            batch = next_batch_dir(IMG_OUTPUTS_ROOT)
        except Exception as exc:
            with JOBS_LOCK:
                if job in JOBS:
                    JOBS[job].update(status="error", error=f"could not create output batch: {exc}")
            return
        with JOBS_LOCK:
            if job in JOBS:
                JOBS[job]["batch"] = batch.name
        for src in files:
            dst = batch / (src.stem + ".png")
            try:
                ok = bool(extract_exr_file(magick, src, dst))
            except Exception:
                ok = False
            with JOBS_LOCK:
                j = JOBS.get(job)
                if j is None:
                    return
                j["done"] += 1
                if ok:
                    j["files"].append(dst.name)
                else:
                    j["failed"] += 1
                if j["done"] >= j["total"]:
                    j["status"] = "done"
    finally:
        # the extracted PNGs live in IMG_outputs/<batch>; the uploaded EXR
        # staging folder is no longer needed once the job is finished
        with JOBS_LOCK:
            done = JOBS.get(job, {}).get("status") in ("done", "error")
        if done:
            shutil.rmtree(folder, ignore_errors=True)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    # ---------- helpers ----------
    def _authed(self):
        q = parse_qs(urlparse(self.path).query)
        token = (q.get("token") or [""])[0] or self.headers.get("X-Token", "")
        return bool(_token) and hmac.compare_digest(str(token), str(_token))

    def _deny(self):
        body = b'{"ok": false, "error": "forbidden"}'
        self.send_response(403)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except Exception:
            length = 0
        if length <= 0:
            return b""
        if length > MAX_UPLOAD:
            raise ValueError("upload too large")
        return self.rfile.read(length)

    def _send_file(self, path):
        path = Path(path)
        try:
            data = path.read_bytes()
        except Exception:
            self._json({"ok": False, "error": "not found"}, 404)
            return
        ctype = CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    # ---------- routing ----------
    def do_GET(self):
        if not self._authed():
            self._deny()
            return
        u = urlparse(self.path)
        path = u.path
        if path in ("/", "/index.html"):
            body = PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/api/state":
            self._json(_state())
            return
        if path == "/api/logs":
            source = (parse_qs(u.query).get("source") or [""])[0]
            sources = dict(LOG_SOURCES)
            sources["Launcher"] = "launcher-activity.log"
            fname = sources.get(source)
            if not fname:
                self._json({"ok": False, "error": "unknown log source"}, 400)
                return
            self._json({"ok": True, "source": source, "lines": _tail(LOG_DIR / fname)})
            return
        m = re.fullmatch(r"/api/job/([A-Za-z0-9._-]+)", path)
        if m:
            j = _get_job(m.group(1))
            if j is None:
                self._json({"ok": False, "error": "unknown job"}, 404)
                return
            files = [{"name": n, "url": f"/api/file/out/{m.group(1)}/{n}?token={_token}"}
                     for n in j.get("files", [])]
            self._json({"ok": True, "id": j.get("id"), "status": j.get("status"),
                        "total": j.get("total"), "done": j.get("done"),
                        "failed": j.get("failed"), "batch": j.get("batch"),
                        "error": j.get("error"), "files": files})
            return
        m = re.fullmatch(r"/api/file/up/([A-Za-z0-9._-]+)", path)
        if m:
            name = m.group(1)
            base = WEB_UPLOAD_DIR.resolve()
            p = (base / name).resolve()
            if p.parent != base or not p.is_file():
                self._json({"ok": False, "error": "not found"}, 404)
                return
            self._send_file(p)
            return
        m = re.fullmatch(r"/api/file/out/([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)", path)
        if m:
            job, name = m.group(1), m.group(2)
            j = _get_job(job)
            if not j or not j.get("batch"):
                self._json({"ok": False, "error": "not found"}, 404)
                return
            base = (IMG_OUTPUTS_ROOT / j["batch"]).resolve()
            p = (base / name).resolve()
            if p.parent != base or not p.is_file():
                self._json({"ok": False, "error": "not found"}, 404)
                return
            self._send_file(p)
            return
        self._json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        if not self._authed():
            self._deny()
            return
        u = urlparse(self.path)
        path = u.path
        if path == "/api/action":
            try:
                data = json.loads(self._body() or b"{}")
            except Exception:
                self._json({"ok": False, "error": "bad json"}, 400)
                return
            target = str(data.get("target") or "")
            action = str(data.get("action") or "")
            targets = set(PROCESS_SPECS) | {"llm", "comfy", "all"}
            if target not in targets or action not in ("start", "stop", "restart"):
                self._json({"ok": False, "error": "bad target/action"}, 400)
                return
            if action == "restart" and target not in PROCESS_SPECS:
                self._json({"ok": False, "error": "restart needs a single service"}, 400)
                return
            _app.events.put(("web_action", target, action))
            self._json({"ok": True})
            return
        if path == "/api/command":
            try:
                data = json.loads(self._body() or b"{}")
            except Exception:
                self._json({"ok": False, "error": "bad json"}, 400)
                return
            text = str(data.get("text") or "").strip()
            if not text or len(text) > 500:
                self._json({"ok": False, "error": "bad command"}, 400)
                return
            _app.events.put(("web_command", text))
            self._json({"ok": True})
            return
        if path == "/api/upload":
            try:
                body = self._body()
            except ValueError as exc:
                self._json({"ok": False, "error": str(exc)}, 413)
                return
            if not body:
                self._json({"ok": False, "error": "empty upload"}, 400)
                return
            kind = (self.headers.get("X-Kind") or "media").lower()
            job = _safe_name(self.headers.get("X-Job") or "default")
            fname = _safe_name(self.headers.get("X-Filename") or "file")
            try:
                WEB_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
                if kind == "exr":
                    folder = WEB_UPLOAD_DIR / "exr" / job
                    folder.mkdir(parents=True, exist_ok=True)
                    dest = folder / (uuid.uuid4().hex[:8] + "_" + fname)
                    dest.write_bytes(body)
                    self._json({"ok": True, "name": dest.name, "kind": "exr"})
                    return
                dest = WEB_UPLOAD_DIR / (uuid.uuid4().hex[:8] + "_" + fname)
                dest.write_bytes(body)
                lines = []
                try:
                    lines = summarize_media_lines(dest)
                except Exception:
                    lines = [f"FILE:   {dest.name}", "(metadata could not be read)"]
                preview = None
                if dest.suffix.lower() in IMAGE_SUFFIXES:
                    preview = f"/api/file/up/{dest.name}?token={_token}"
                _prune_uploads()
                self._json({"ok": True, "name": dest.name, "kind": "media",
                            "lines": lines, "preview": preview})
            except Exception as exc:
                self._json({"ok": False, "error": str(exc)}, 500)
            return
        if path == "/api/extract":
            try:
                data = json.loads(self._body() or b"{}")
            except Exception:
                self._json({"ok": False, "error": "bad json"}, 400)
                return
            job = _safe_name(data.get("job") or "default")
            folder = WEB_UPLOAD_DIR / "exr" / job
            try:
                files = list_exr_files(folder)
            except Exception:
                files = []
            if not files:
                self._json({"ok": False, "error": "no .exr files uploaded for this job yet"}, 400)
                return
            with JOBS_LOCK:
                JOBS[job] = {"id": job, "status": "queued", "total": len(files),
                             "done": 0, "failed": 0, "files": [], "batch": None,
                             "error": None, "created": time.time()}
            _prune_jobs()
            threading.Thread(target=_extract_worker, args=(job, folder, files),
                             daemon=True).start()
            self._json({"ok": True, "job": job, "total": len(files)})
            return
        self._json({"ok": False, "error": "not found"}, 404)


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>AI Workflow Center</title>
<style>
:root{
  --bg:#14161B; --panel:#1C2027; --log:#0F1116; --fg:#F2F4F8; --muted:#96A0B4;
  --accent:#8FA0C0; --border:#2E3542; --button:#20242D; --running:#42D39A;
  --starting:#F2C14E; --error:#FF7070;
}
body[data-theme="light"]{--bg:#B7D2EF;--panel:#CFE1F8;--log:#C0D8F4;--fg:#12233A;--muted:#4A6486;--accent:#2F66D0;--border:#8AB1DC;--button:#B4CEEE;--running:#0E7A4E;--starting:#8F5E00;--error:#C43D3D}
body[data-theme="medieval"]{--bg:#1A120B;--panel:#2A1D12;--log:#140D07;--fg:#F0E2CC;--muted:#A98F6F;--accent:#D08A3E;--border:#4A3520;--button:#2E2013;--running:#7BC96F;--starting:#E0A84E;--error:#FF7070}
body[data-theme="bloodmoon"]{--bg:#120409;--panel:#1C070F;--log:#0D0306;--fg:#F8D8DC;--muted:#B07880;--accent:#F0304E;--border:#3A0E18;--button:#220810;--running:#6FCF97;--starting:#E8A34E;--error:#FF5050}
body[data-theme="voilet_respawn"]{--bg:#0E0918;--panel:#191029;--log:#0A0613;--fg:#EAE3FA;--muted:#9C8CC4;--accent:#A06BFF;--border:#382763;--button:#1B1233;--running:#5CE8A4;--starting:#E8C15A;--error:#FF6B81}
body[data-theme="galaxy"]{--panel:rgba(30,17,54,.93);--log:rgba(16,8,32,.95);--fg:#F6ECFF;--muted:#B79BE0;--accent:#FF5FD2;--border:#472B78;--button:#251547;--running:#4FE3A1;--starting:#FFB84F;--error:#FF6B81}
body[data-theme="matrix"]{--bg:#000;--panel:#031007;--log:#010A03;--fg:#7CFF9E;--muted:#3E9E58;--accent:#22FF66;--border:#0F5522;--button:#04180A;--running:#39FF6E;--starting:#D4FF4E;--error:#FF5555}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{
  background:var(--bg); color:var(--fg);
  font-family:"Segoe UI",system-ui,-apple-system,sans-serif; font-size:15px;
  min-height:100vh;
}
body[data-theme="galaxy"]{
  background:linear-gradient(165deg,#12081F 0%,#4A1D96 22%,#9333EA 40%,#EC4899 58%,#F97316 74%,#3B82F6 88%,#0B0618 100%) fixed;
}
body[data-theme="matrix"]{
  background:#000;
  background-image:repeating-linear-gradient(0deg,rgba(34,255,102,.04) 0 1px,transparent 1px 3px);
}
.wrap{max-width:1100px;margin:0 auto;padding:12px 12px 40px}
header{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:6px 0 14px}
h1{font-size:20px;margin:0;flex:1 1 auto;min-width:160px}
.ver{color:var(--muted);font-size:12px}
button,input,select{
  font:inherit;color:var(--fg);background:var(--button);
  border:1px solid var(--border);border-radius:8px;
}
button{min-height:44px;padding:8px 14px;cursor:pointer;touch-action:manipulation}
button:hover{border-color:var(--accent)}
button:disabled{opacity:.45;cursor:default}
button.primary{background:var(--accent);color:var(--bg);font-weight:600;border-color:var(--accent)}
button.sq{width:34px;height:34px;min-height:34px;padding:0;font-size:15px;flex:0 0 auto}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.card{
  background:var(--panel);border:1px solid var(--border);border-radius:12px;
  padding:12px;margin-bottom:12px;
}
body[data-theme="galaxy"] .card{
  border:1px solid transparent;
  background:linear-gradient(var(--panel),var(--panel)) padding-box,
             linear-gradient(135deg,#FF5FD2,#9333EA,#3B82F6,#F97316) border-box;
}
.card h2{margin:0 0 8px;font-size:16px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px}
.stat{display:flex;justify-content:space-between;gap:8px;font-size:13px;color:var(--muted);padding:2px 0}
.stat b{color:var(--fg);font-weight:600}
.badge{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;font-weight:600;border:1px solid var(--border)}
.badge.running{color:var(--running);border-color:var(--running)}
.badge.starting,.badge.stopping{color:var(--starting);border-color:var(--starting)}
.badge.stopped{color:var(--muted)}
.badge.error{color:var(--error);border-color:var(--error)}
.btns{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.btns button{min-height:40px;padding:6px 12px;font-size:13px}
pre.log{
  background:var(--log);border:1px solid var(--border);border-radius:8px;
  padding:8px;margin:8px 0 0;max-height:42vh;overflow:auto;
  font:12px/1.45 Consolas,monospace;white-space:pre-wrap;word-break:break-word;color:var(--fg);
}
input[type=text]{min-height:44px;padding:8px 12px;min-width:0;flex:1 1 200px}
select{min-height:44px;padding:8px}
input[type=file]{width:100%;padding:8px;color:var(--muted)}
#banner{
  display:none;background:var(--error);color:#fff;border-radius:8px;
  padding:10px 12px;margin-bottom:12px;font-size:14px;
}
.thumbs{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:8px;margin-top:10px}
.thumbs img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:8px;border:1px solid var(--border);cursor:zoom-in;background:#000}
#lightbox{
  display:none;position:fixed;inset:0;background:rgba(0,0,0,.9);z-index:1000;
  align-items:center;justify-content:center;cursor:zoom-out;padding:16px;
}
#lightbox img{max-width:100%;max-height:100%;border-radius:8px}
#rain{position:fixed;inset:0;z-index:999;background:#000;display:none}
.themes{display:flex;flex-wrap:wrap;gap:6px}
.themes button{min-height:36px;padding:4px 10px;font-size:13px;border-radius:999px}
.themes button.active{outline:2px solid var(--accent)}
.muted{color:var(--muted);font-size:13px}
#jobstatus{font-size:13px;color:var(--muted);margin-top:6px;white-space:pre-wrap}
#wrenchpanel{
  display:none;position:fixed;z-index:900;background:var(--panel);
  border:1px solid var(--border);border-radius:12px;padding:12px;
  box-shadow:0 8px 30px rgba(0,0,0,.45);width:320px;max-width:94vw;
  max-height:80vh;overflow:auto;
}
body[data-theme="galaxy"] #wrenchpanel{
  border:1px solid transparent;
  background:linear-gradient(var(--panel),var(--panel)) padding-box,
             linear-gradient(135deg,#FF5FD2,#9333EA,#3B82F6,#F97316) border-box;
}
#wrenchpanel h3{margin:14px 0 6px;font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
@media (max-width:640px){
  #wrenchpanel{left:50%;right:auto;top:10px;transform:translateX(-50%);width:min(92vw,420px)}
  h1{font-size:17px}
  .wrap{padding:8px 8px 32px}
  .btns button{flex:1 1 30%}
  .thumbs{grid-template-columns:repeat(auto-fill,minmax(88px,1fr))}
  pre.log{max-height:36vh;font-size:11px}
}
@media (min-width:641px){
  #wrenchpanel{right:12px;top:56px}
}
</style>
</head>
<body data-theme="dark">
<canvas id="rain"></canvas>
<div id="lightbox"><img alt=""></div>
<div id="wrenchpanel">
  <div class="row" style="justify-content:space-between">
    <h2 style="margin:0;font-size:16px">Settings</h2>
    <button id="wrenchclose" class="sq" title="Close">&#10005;</button>
  </div>
  <h3>Theme (this page only)</h3>
  <div class="themes" id="themes"></div>
  <h3>Credits</h3>
  <div class="muted">&middot; Clanker<br>&middot; Clanker Supervisor: Hylke</div>
</div>
<div class="wrap">
  <div id="banner"></div>
  <header>
    <h1 id="title">AI Workflow Center</h1>
    <span class="ver" id="ver"></span>
    <button id="wrench" class="sq" title="Settings">&#128736;&#65039;</button>
  </header>

  <div class="card">
    <h2>Services</h2>
    <div class="row" style="margin-bottom:10px">
      <button class="primary" id="startall">Start all</button>
      <button id="launchllm">Launch LLM Stack</button>
      <button id="launchcomfy">Launch ComfyUI</button>
      <button id="stopall">Stop all</button>
      <span class="muted" id="busy"></span>
    </div>
    <div class="cards" id="services"></div>
  </div>

  <div class="card">
    <h2>Log viewer</h2>
    <div class="row">
      <select id="logsource"></select>
      <button id="logrefresh">Refresh</button>
    </div>
    <pre class="log" id="logview">(loading&hellip;)</pre>
  </div>

  <div class="card">
    <h2>Launcher activity</h2>
    <pre class="log" id="activityview">(loading&hellip;)</pre>
  </div>

  <div class="card">
    <h2>Command</h2>
    <div class="row">
      <input type="text" id="cmd" placeholder="e.g. status, stop comfy, extract &hellip;">
      <button class="primary" id="cmdsend">Send</button>
    </div>
  </div>

  <div class="card">
    <h2>Data Viewer (upload media)</h2>
    <input type="file" id="mediafile" accept="image/*,video/*,.png,.jpg,.jpeg,.webp,.gif,.mp4,.webm,.mov,.txt">
    <pre class="log" id="medlog" style="display:none"></pre>
    <img id="medimg" style="display:none;max-width:100%;border-radius:8px;border:1px solid var(--border);margin-top:8px" alt="">
  </div>

  <div class="card">
    <h2>Image Extractor (.exr)</h2>
    <input type="file" id="exrfiles" accept=".exr" multiple>
    <div class="btns"><button class="primary" id="exrgo">Upload &amp; extract</button></div>
    <div id="jobstatus"></div>
    <div class="thumbs" id="thumbs"></div>
  </div>
  <div class="muted" style="margin-top:16px" id="selfurl"></div>
</div>

<script>
(function(){
"use strict";
var q = new URLSearchParams(location.search);
var token = q.get('token') || localStorage.getItem('awc_token') || '';
if (q.get('token')) { try { localStorage.setItem('awc_token', token); } catch(e){} }
var banner = document.getElementById('banner');
function showBanner(msg){ banner.textContent = msg; banner.style.display = 'block'; }
function api(path, opts){
  opts = opts || {};
  var sep = path.indexOf('?') >= 0 ? '&' : '?';
  return fetch(path + sep + 'token=' + encodeURIComponent(token), opts).then(function(r){
    if (r.status === 403) { showBanner('Wrong or missing token. Open the URL shown in the desktop app Settings tab.'); throw new Error('forbidden'); }
    return r.json();
  });
}
function post(path, obj){
  return api(path, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(obj||{})});
}
var state = null;
var themeApplied = false;

function setTheme(name){
  document.body.setAttribute('data-theme', name);
  var btns = document.querySelectorAll('#themes button');
  for (var i=0;i<btns.length;i++) btns[i].classList.toggle('active', btns[i].dataset.name === name);
}

function matrixRain(done){
  var c = document.getElementById('rain');
  c.style.display = 'block';
  var ctx = c.getContext('2d');
  var chars = 'アカサタナハマヤラワイキシチニヒミリウエケセテネヘメレオコソトノホモヨロヲン0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ$#*+=<>';
  var cols, drops, fs = 16;
  function size(){ c.width = window.innerWidth; c.height = window.innerHeight; cols = Math.ceil(c.width/fs); drops = []; for (var i=0;i<cols;i++) drops[i] = Math.floor(Math.random()*-40); }
  size(); window.addEventListener('resize', size);
  ctx.fillStyle = '#000'; ctx.fillRect(0,0,c.width,c.height);
  var iv = setInterval(function(){
    ctx.fillStyle = 'rgba(0,0,0,0.08)'; ctx.fillRect(0,0,c.width,c.height);
    ctx.font = fs + 'px monospace';
    for (var i=0;i<cols;i++){
      var ch = chars[Math.floor(Math.random()*chars.length)];
      ctx.fillStyle = Math.random() < 0.08 ? '#B6FFC8' : '#22FF66';
      ctx.fillText(ch, i*fs, drops[i]*fs);
      if (drops[i]*fs > c.height && Math.random() > 0.975) drops[i] = 0;
      drops[i]++;
    }
  }, 50);
  setTimeout(function(){
    clearInterval(iv);
    ctx.fillStyle = '#000'; ctx.fillRect(0,0,c.width,c.height);
    c.style.display = 'none';
    done();
  }, 3500);
}

// theme is local to this page; the desktop app is not changed
function pickTheme(name){
  if (name === 'matrix') {
    matrixRain(function(){ setTheme('matrix'); });
  } else {
    setTheme(name);
  }
}

function renderServices(){
  var box = document.getElementById('services');
  box.innerHTML = '';
  if (!state) return;
  Object.keys(state.services).forEach(function(name){
    var s = state.services[name];
    var card = document.createElement('div');
    card.className = 'card';
    var badge = '<span class="badge ' + s.status + '">' + s.status + '</span>';
    card.innerHTML = '<h2>' + s.label + ' ' + badge + '</h2>' +
      '<div class="stat"><span>CPU</span><b>' + s.cpu + ' %</b></div>' +
      '<div class="stat"><span>RAM</span><b>' + s.ram_gb + ' GB</b></div>' +
      (s.gpu !== null && s.gpu !== undefined ? '<div class="stat"><span>GPU</span><b>' + s.gpu + ' %</b></div>' : '') +
      '<div class="stat"><span>Uptime</span><b>' + (s.uptime || '—') + '</b></div>';
    var btns = document.createElement('div');
    btns.className = 'btns';
    // per-service buttons act on that one service only
    [['Start','start'],['Stop','stop'],['Restart','restart']].forEach(function(pair){
      var b = document.createElement('button');
      b.textContent = pair[0];
      b.disabled = (pair[1] === 'start' && s.status === 'running') || (pair[1] === 'stop' && s.status === 'stopped');
      b.onclick = function(){ post('/api/action', {target: name, action: pair[1]}).then(loadState).catch(function(){}); };
      btns.appendChild(b);
    });
    card.appendChild(btns);
    box.appendChild(card);
  });
  document.getElementById('busy').textContent = state.busy ? 'busy…' : '';
}

function renderThemes(){
  var box = document.getElementById('themes');
  box.innerHTML = '';
  if (!state) return;
  state.themes.forEach(function(t){
    var b = document.createElement('button');
    b.textContent = t.label;
    b.dataset.name = t.name;
    b.classList.toggle('active', t.name === (state.theme || 'dark'));
    b.onclick = function(){ pickTheme(t.name); };
    box.appendChild(b);
  });
}

function loadState(){
  return api('/api/state').then(function(s){
    state = s;
    document.getElementById('title').textContent = s.label.replace(/ v.*$/, '');
    document.getElementById('ver').textContent = s.version;
    if (!themeApplied) { themeApplied = true; setTheme(s.theme || 'dark'); }
    renderServices();
    renderThemes();
    var sel = document.getElementById('logsource');
    var cur = sel.value;
    sel.innerHTML = '';
    s.log_sources.forEach(function(src){
      var o = document.createElement('option');
      o.value = src; o.textContent = src;
      sel.appendChild(o);
    });
    if (s.log_sources.indexOf(cur) >= 0) sel.value = cur;
    loadLogs();
    loadActivity();
  }).catch(function(){});
}

function loadLogs(){
  var src = document.getElementById('logsource').value;
  if (!src) return;
  api('/api/logs?source=' + encodeURIComponent(src)).then(function(r){
    var lv = document.getElementById('logview');
    lv.textContent = r.lines || '(empty)';
    lv.scrollTop = lv.scrollHeight;
  }).catch(function(){});
}

function loadActivity(){
  api('/api/logs?source=Launcher').then(function(r){
    var lv = document.getElementById('activityview');
    lv.textContent = r.lines || '(empty)';
    lv.scrollTop = lv.scrollHeight;
  }).catch(function(){});
}

document.getElementById('startall').onclick = function(){ post('/api/action',{target:'all',action:'start'}).then(loadState).catch(function(){}); };
document.getElementById('stopall').onclick = function(){ post('/api/action',{target:'all',action:'stop'}).then(loadState).catch(function(){}); };
document.getElementById('launchllm').onclick = function(){ post('/api/action',{target:'llm',action:'start'}).then(loadState).catch(function(){}); };
document.getElementById('launchcomfy').onclick = function(){ post('/api/action',{target:'comfy',action:'start'}).then(loadState).catch(function(){}); };
document.getElementById('logrefresh').onclick = loadLogs;
document.getElementById('logsource').onchange = loadLogs;

var wp = document.getElementById('wrenchpanel');
document.getElementById('wrench').onclick = function(){ wp.style.display = (wp.style.display === 'block') ? 'none' : 'block'; };
document.getElementById('wrenchclose').onclick = function(){ wp.style.display = 'none'; };

function sendCmd(){
  var inp = document.getElementById('cmd');
  var v = inp.value.trim();
  if (!v) return;
  post('/api/command', {text: v}).then(function(){ inp.value=''; loadActivity(); }).catch(function(){});
}
document.getElementById('cmdsend').onclick = sendCmd;
document.getElementById('cmd').addEventListener('keydown', function(e){ if (e.key === 'Enter') sendCmd(); });

document.getElementById('mediafile').onchange = function(){
  var f = this.files[0];
  if (!f) return;
  api('/api/upload', {method:'POST', headers:{'X-Filename': f.name, 'X-Kind':'media'}, body: f}).then(function(r){
    var log = document.getElementById('medlog');
    log.style.display = 'block';
    log.textContent = (r.lines || []).join('\n');
    var img = document.getElementById('medimg');
    if (r.preview) { img.src = r.preview; img.style.display = 'block'; }
    else { img.style.display = 'none'; }
  }).catch(function(){});
};

var jobTimer = null;
function pollJob(job){
  api('/api/job/' + encodeURIComponent(job)).then(function(j){
    var st = document.getElementById('jobstatus');
    st.textContent = 'job ' + j.id + ': ' + j.status + '  (' + j.done + '/' + j.total + ' done' + (j.failed ? ', ' + j.failed + ' failed' : '') + ')' + (j.batch ? '\nbatch folder: IMG_outputs\\' + j.batch : '') + (j.error ? '\nerror: ' + j.error : '');
    var th = document.getElementById('thumbs');
    th.innerHTML = '';
    (j.files || []).forEach(function(f){
      var im = document.createElement('img');
      im.src = f.url; im.alt = f.name; im.title = f.name;
      im.onclick = function(){
        var lb = document.getElementById('lightbox');
        lb.querySelector('img').src = f.url;
        lb.style.display = 'flex';
      };
      th.appendChild(im);
    });
    if (j.status === 'done' || j.status === 'error') {
      if (jobTimer) { clearInterval(jobTimer); jobTimer = null; }
      loadState();
    }
  }).catch(function(){});
}
document.getElementById('exrgo').onclick = function(){
  var files = document.getElementById('exrfiles').files;
  if (!files.length) { showBanner('Pick one or more .exr files first.'); return; }
  var job = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random()).replace(/[^A-Za-z0-9._-]/g,'').slice(0,40);
  var chain = Promise.resolve();
  for (var i=0;i<files.length;i++) {
    (function(f){
      chain = chain.then(function(){
        return api('/api/upload', {method:'POST', headers:{'X-Filename': f.name, 'X-Kind':'exr', 'X-Job': job}, body: f});
      });
    })(files[i]);
  }
  chain.then(function(){
    return post('/api/extract', {job: job});
  }).then(function(r){
    document.getElementById('jobstatus').textContent = 'extracting ' + files.length + ' file(s)…';
    if (jobTimer) clearInterval(jobTimer);
    jobTimer = setInterval(function(){ pollJob(job); }, 1500);
    pollJob(job);
  }).catch(function(){});
};
document.getElementById('lightbox').onclick = function(){ this.style.display = 'none'; };

document.getElementById('selfurl').textContent = 'This page: ' + location.href;
loadState();
setInterval(loadState, 2000);
})();
</script>
</body>
</html>
"""
