"""services.py — launching/stopping/monitoring the local AI services
(llama server, OpenWebUI, ComfyUI): process helpers plus ServicesMixin with
the worker threads, status model and per-service CPU/RAM/GPU sampling."""

import base64
import json
import math
import os
import re
import struct
import zlib
import queue
import random
import faulthandler
import subprocess
import sys
import threading
import traceback
import time
import shutil
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
    messagebox = None

from launcher_config import *  # constants, crash logger, shared helpers

def http_responding(url):
    request = urllib.request.Request(url, headers={"User-Agent": "AI-Workflow-Launcher/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            return 100 <= response.status < 600
    except urllib.error.HTTPError as exc:
        exc.close()
        return True
    except (urllib.error.URLError, TimeoutError, OSError):
        return False



def wait_for_http(process, urls, timeout_seconds, cancel_event):
    deadline = time.monotonic() + timeout_seconds
    while True:
        if cancel_event.is_set():
            return "cancelled"
        if process is None or process.poll() is not None:
            return "exited"
        for url in urls:
            if http_responding(url):
                return "ready"
        if time.monotonic() >= deadline:
            return "timeout"
        time.sleep(HTTP_POLL_SECONDS)



def stop_process_tree(process):
    """Force-stop a process tree. Deliberately never raises: taskkill /F was
    already delivered, and if a child lingers past the wait the monitor picks
    up its exit. A slow shutdown (e.g. ComfyUI unloading torch) is normal,
    not an error."""
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
            check=False,
        )
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            pass
        return
    process.terminate()
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()



def pids_matching_commandline(patterns):
    """Return process ids whose command line contains any of the patterns (Windows)."""
    if os.name != "nt":
        return []
    pids = set()
    for pattern in patterns:
        escaped = pattern.replace("'", "''").replace("%", "[_%]").replace("_", "[_]")
        # Exclude the querying shell itself: its own command line contains the
        # pattern text, which otherwise makes every check report a false match.
        script = (
            "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and "
            f"($_.CommandLine -like '*{escaped}*') -and $_.ProcessId -ne $PID "
            "-and $_.Name -notlike '*powershell*' -and $_.Name -notlike 'pwsh*' "
            "} | ForEach-Object { $_.ProcessId }"
        )
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                capture_output=True,
                text=True,
                timeout=20,
                creationflags=creation_flags(),
            )
        except Exception:
            continue
        for line in (result.stdout or "").splitlines():
            line = line.strip()
            if line.isdigit():
                pids.add(int(line))
    return sorted(pids)



def sample_all_process_usage():
    """One PowerShell call returning {pid: (working_set_bytes, cpu_seconds,
    command_line)} for every process that has a command line. Filtering by the
    service patterns happens in Python. Empty dict off Windows."""
    if os.name != "nt":
        return {}
    script = (
        "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine } | "
        "ForEach-Object { \"$($_.ProcessId)`t$($_.WorkingSetSize)`t"
        "$([math]::Round(($_.KernelModeTime+$_.UserModeTime)/10000000,3))`t"
        "$($_.CommandLine)\" }"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=10, creationflags=creation_flags(),
        )
    except Exception:
        return {}
    out = {}
    for line in (result.stdout or "").splitlines():
        parts = line.split("\t")
        if len(parts) >= 4 and parts[0].isdigit():
            try:
                out[int(parts[0])] = (int(parts[1]), float(parts[2]), "\t".join(parts[3:]))
            except ValueError:
                continue
    return out



def gpu_utilization():
    """Total GPU utilization percent from nvidia-smi, or None if unavailable."""
    if os.name != "nt":
        return None
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, creationflags=creation_flags(),
        )
        return int(result.stdout.strip().splitlines()[0])
    except Exception:
        return None




class ServicesMixin:
    """Mixin: see AI_Launcher.py for the app-level overview."""

    def adopt_running_services(self):
        """Startup check (read-only): detect services already running, by command
        line AND by answering HTTP, and mark them Running. Never kills anything.
        Runs while the startup loading popup is visible; emits adoption_done when
        finished so the popup can go away."""
        results = []

        def scan(name, spec):
            try:
                pids = pids_matching_commandline(spec["match"])
            except Exception:
                pids = []
            try:
                port_up = any(http_responding(url) for url in spec["urls"])
            except Exception:
                port_up = False
            results.append((name, spec, pids, port_up))
            # this service's check just finished: advance the startup popup
            self.events.put(("adoption_step", name))

        threads = []
        for name, spec in PROCESS_SPECS.items():
            if self.is_running(name):
                # already tracked as running: counts as checked right away
                self.events.put(("adoption_step", name))
                continue
            thread = threading.Thread(target=scan, args=(name, spec), daemon=True)
            thread.start()
            threads.append(thread)
        for thread in threads:
            thread.join()
        for name, spec, pids, port_up in results:
            if pids or port_up:
                with self.process_lock:
                    self.adopted[name] = list(pids)
                self.emit_status(name, "running")
                details = []
                if pids:
                    details.append(f"PID {', '.join(map(str, pids))}")
                if port_up:
                    details.append("HTTP responding")
                self.emit_log(f"Detected {spec['label']} already running ({'; '.join(details)}); marked as Running.")
            else:
                self.emit_log(f"No running {spec['label']} processes found.")
        self.emit_log("Startup check complete.")
        self.events.put(("adoption_done",))


    def is_running(self, name):
        with self.process_lock:
            process = self.processes.get(name)
            if process is not None and process.poll() is None:
                return True
            return name in self.adopted


    def running_names(self):
        with self.process_lock:
            names = [
                name
                for name, process in self.processes.items()
                if process.poll() is None
            ]
            for name in self.adopted:
                if name not in names:
                    names.append(name)
            return names


    def start_process(self, name):
        spec = PROCESS_SPECS[name]
        with self.process_lock:
            existing = self.processes.get(name)
            if existing is not None and existing.poll() is None:
                self.emit_log(f"{spec['label']} is already running.")
                return existing
            old_handle = self.log_handles.pop(name, None)
            if old_handle is not None:
                old_handle.close()
            batch_path = spec["bat"]
            if not str(batch_path):
                self.emit_log(
                    f"{spec['label']} path is not configured. "
                    f"Set it in Settings → Service paths, or place the .bat in a default location."
                )
                return None
            if not batch_path.is_file():
                self.emit_log(f"Missing batch file: {batch_path}")
                return None
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            log_path = LOG_DIR / spec["log"]
            try:
                handle = log_path.open("a", encoding="utf-8")
                handle.write(f"\n--- Launcher start {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
                handle.flush()
                # always unbuffered, so service log output reaches the log
                # file (and the webpage log viewer) line by line instead of
                # in 8KB blocks
                env = dict(os.environ)
                env["PYTHONUNBUFFERED"] = "1"
                if name in getattr(self, "_no_browser_starts", set()):
                    # (re)started from the webpage: tell the .bat via env var not
                    # to open its browser page on this PC
                    env["AI_WORKFLOW_NO_BROWSER"] = "1"
                process = subprocess.Popen(
                    batch_command(batch_path),
                    cwd=str(spec["cwd"]),
                    stdin=subprocess.DEVNULL,
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    creationflags=creation_flags(),
                    shell=False,
                    env=env,
                )
            except Exception as exc:
                if "handle" in locals():
                    handle.close()
                self.emit_log(f"Could not start {spec['label']}: {exc}")
                return None
            self.processes[name] = process
            self.log_handles[name] = handle
            self.emit_log(f"Started {spec['label']} (PID {process.pid}).")
            self.emit_log(f"Log: {log_path}")
            return process


    def stop_process(self, name):
        spec = PROCESS_SPECS[name]
        # Only the bookkeeping happens under the lock. The slow work (PowerShell
        # PID scan, taskkill, process.wait) runs WITHOUT it; holding the lock
        # during those froze the whole UI thread in monitor_processes/is_running.
        with self.process_lock:
            process = self.processes.pop(name, None)
            handle = self.log_handles.pop(name, None)
            adopted = self.adopted.pop(name, None)
        if adopted is not None:
            # adopted via port check only -> PID list may be empty; rescan now
            pids_to_kill = adopted or pids_matching_commandline(spec["match"])
            if pids_to_kill:
                self.emit_log(f"Stopping {spec['label']} (detected PID {', '.join(map(str, pids_to_kill))})…")
                ok = True
                for pid in pids_to_kill:
                    result = subprocess.run(
                        ["taskkill", "/PID", str(pid), "/T", "/F"],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=15,
                        check=False,
                    )
                    if result.returncode != 0:
                        ok = False
                if not ok:
                    with self.process_lock:
                        self.adopted[name] = adopted
                    if handle is not None:
                        handle.close()
                    self.emit_log(f"Could not stop {spec['label']} (detected PID); it may still be running.")
                    return False
            else:
                self.emit_log(f"{spec['label']} was adopted but no PID found; leaving it alone.")
        if process is None:
            if handle is not None:
                handle.close()
            return True
        if process.poll() is None:
            self.emit_log(f"Stopping {spec['label']} (PID {process.pid})…")
            try:
                stop_process_tree(process)
            except Exception as exc:
                with self.process_lock:
                    self.processes[name] = process
                    if handle is not None:
                        self.log_handles[name] = handle
                self.emit_log(f"Could not stop {spec['label']}: {exc}")
                return False
        if handle is not None:
            handle.close()
        return True


    def launch_comfy(self):
        if self.is_running("comfy"):
            self.emit_log("ComfyUI is already running.")
            return
        # Clear a stale cancel from a previous stop: without this, comfy_worker's
        # readiness wait returns "cancelled" instantly and ComfyUI gets stuck
        # in "starting" forever, which then blocks every action as "busy".
        self.llm_cancel.clear()
        self.set_status("comfy", "starting")
        process = self.start_process("comfy")
        if process is None:
            self.set_status("comfy", "error")
            return
        threading.Thread(target=self.comfy_worker, args=(process,), daemon=True).start()


    def comfy_worker(self, process):
        self.emit_log("Waiting for ComfyUI HTTP readiness at http://127.0.0.1:8188…")
        result = wait_for_http(process, COMFY_URLS, COMFY_TIMEOUT_SECONDS, self.llm_cancel)
        if result == "cancelled":
            self.emit_log("ComfyUI startup was cancelled.")
            if self.status.get("comfy") == "starting":
                self.emit_status("comfy", "stopped")
            return
        if result == "ready":
            self.emit_status("comfy", "running")
            self.emit_log("ComfyUI is ready: http://127.0.0.1:8188")
        elif result == "exited":
            self.emit_status("comfy", "error")
            self.emit_log("ComfyUI exited during startup. Check Active_logs/comfyui.log.")
        elif result == "timeout":
            self.emit_status("comfy", "running")
            self.emit_log("ComfyUI process is up but did not answer HTTP within 5 minutes; check Logs/Active_logs/comfyui.log.")


    def launch_llm_stack(self):
        if self.llm_thread is not None and self.llm_thread.is_alive():
            self.emit_log("LLM stack startup is already in progress.")
            return
        if self.is_running("llama") and self.is_running("openwebui"):
            self.emit_log("The LLM stack is already running.")
            self.set_status("llama", "running")
            self.set_status("openwebui", "running")
            return
        self.llm_cancel.clear()
        self.llm_thread = threading.Thread(target=self.llm_worker, daemon=True)
        self.llm_thread.start()


    def llm_worker(self):
        with self.process_lock:
            if self.llm_cancel.is_set():
                return
            llama = self.start_process("llama")
            if llama is None:
                self.emit_status("llama", "error")
                return
        self.emit_status("llama", "starting")
        self.emit_log("Waiting for llama server HTTP readiness…")
        result = wait_for_http(llama, LLAMA_URLS, LLAMA_TIMEOUT_SECONDS, self.llm_cancel)
        if result == "cancelled":
            return
        if result == "exited":
            self.emit_status("llama", "error")
            self.emit_log("llama server exited before becoming ready; OpenWebUI was not started.")
            return
        if result == "timeout":
            self.emit_status("llama", "error")
            self.emit_log(
                f"llama server did not respond within {LLAMA_TIMEOUT_SECONDS // 60} minutes; "
                "OpenWebUI was not started. Check Active_logs/llama-server.log."
            )
            return
        self.emit_status("llama", "running")
        self.emit_log("llama server is ready. Starting OpenWebUI…")
        with self.process_lock:
            if self.llm_cancel.is_set():
                return
            openwebui = self.start_process("openwebui")
            if openwebui is None:
                self.emit_status("openwebui", "error")
                return
        if self.llm_cancel.is_set():
            return
        self.emit_status("openwebui", "starting")
        self.emit_log("Waiting for OpenWebUI at http://127.0.0.1:8080…")
        result = wait_for_http(openwebui, (OPENWEBUI_URL,), OPENWEBUI_TIMEOUT_SECONDS, self.llm_cancel)
        if result == "cancelled":
            return
        if result == "ready":
            self.emit_status("openwebui", "running")
            self.emit_log(f"OpenWebUI is ready: {OPENWEBUI_BROWSER_URL}")
            # The loading bar goes away as soon as OpenWebUI answers HTTP (and
            # nothing else is still launching). The browser page itself is opened
            # by start-openwebui.bat only; the launcher never opens a second tab.
            others_done = all(
                self.status.get(n) in ("running", "error")
                for n in self.launch_targets if n != "openwebui"
            )
            if others_done:
                self.events.put(("progress_finish",))
        elif result == "exited":
            self.emit_status("openwebui", "error")
            self.emit_log("OpenWebUI exited during startup. Check Active_logs/openwebui.log.")
        elif result == "timeout":
            self.emit_status("openwebui", "running")
            self.emit_log(
                "OpenWebUI is running, but its web interface did not respond within "
                f"{OPENWEBUI_TIMEOUT_SECONDS // 60} minutes. Check Active_logs/openwebui.log."
            )


    def launch_all(self):
        self.launch_comfy()
        self.launch_llm_stack()


    def stop_llm(self):
        self.llm_cancel.set()
        self.request_stop(("openwebui", "llama"))


    def stop_comfy(self):
        self.request_stop(("comfy",))


    def stop_all(self):
        self.llm_cancel.set()
        self.request_stop(tuple(PROCESS_SPECS))


    def toggle_web_server(self):
        """Settings toggle: start/stop the webpage interface (web_server.py)."""
        from web_server import web_server_running, start_web_server, stop_web_server
        if web_server_running():
            stop_web_server()
            self.emit_log("Webpage interface stopped.")
        else:
            ok, info = start_web_server(self)
            if ok:
                self.emit_log(f"Webpage interface available at {info}")
                self.emit_log("Phone cannot reach it? Allow the launcher through the Windows Firewall and use the 192.168.x.x address.")
            else:
                self.emit_log(f"Webpage interface could not start: {info}")
        self.draw_ui()


    def _handle_web_action(self, target, action):
        """Service action coming from the webpage (already on the Tk thread via
        the event queue). Starts triggered here are marked in
        _no_browser_starts so the service .bat gets AI_WORKFLOW_NO_BROWSER=1 and
        no browser page of that service opens on this PC."""
        if action == "restart" and target in PROCESS_SPECS:
            self._no_browser_starts.add(target)
            self.restart_service(target)
            return
        if target in ("llama", "openwebui"):
            # single service (its own card on the webpage), not the whole stack
            if action == "start":
                if not self.is_running(target):
                    self._no_browser_starts.add(target)
                    self.launch_single(target)
            elif action == "stop":
                self.llm_cancel.set()
                self.request_stop((target,))
            self.refresh_launch_buttons()
            return
        if target == "llm":
            if action == "start" and not self.llm_active():
                self._no_browser_starts.update(("llama", "openwebui"))
                self.start_progress(("llama", "openwebui"))
                self.launch_llm_stack()
            elif action == "stop":
                self.stop_llm()
            self.refresh_launch_buttons()
        elif target == "comfy":
            if action == "start" and not self.is_running("comfy"):
                self._no_browser_starts.add("comfy")
                self.start_progress(("comfy",))
                self.launch_comfy()
            elif action == "stop":
                self.stop_comfy()
            self.refresh_launch_buttons()
        elif target == "all":
            if action == "start" and not self.all_apps_running():
                self._no_browser_starts.update(tuple(PROCESS_SPECS))
                self.start_progress(tuple(PROCESS_SPECS))
                self.launch_all()
            elif action == "stop":
                self.stop_all()
            self.refresh_launch_buttons()


    def request_stop(self, names, title=None):
        """Stop services on a worker thread so the UI stays live and the stop
        popup animates while taskkill runs (which can take a while).
        The popup is shown first and the actual stop starts about a second
        later, so the user always sees the 'Stopping...' feedback, even when
        the stop itself would finish almost instantly."""
        if self._stop_thread is not None and self._stop_thread.is_alive():
            return
        names = tuple(names)
        self.start_stop_progress(names, title=title)
        for name in names:
            if self.is_running(name):
                self.set_status(name, "stopping")
        self._stop_thread = threading.Thread(target=self._delayed_stop_worker, args=(names,), daemon=True)
        self._stop_thread.start()


    def _delayed_stop_worker(self, names):
        # Give the stop popup about a second to pop up before the services are
        # actually stopped; the visual feedback matters more than the wait.
        time.sleep(STOP_POPUP_DELAY_SECONDS)
        if self._closed:
            return
        self.stop_worker(names)


    def stop_worker(self, names):
        results = {}
        # No lock around the loop: stop_process does its slow work outside the
        # process lock, so the UI thread never freezes during a stop.
        for name in names:
            results[name] = self.stop_process(name)
        for name in names:
            ok = results[name]
            self.emit_status(name, "stopped" if ok else "error")
            if ok:
                self.emit_log(f"{PROCESS_SPECS[name]['label']} stopped.")
            else:
                self.emit_log(f"Could not fully stop {PROCESS_SPECS[name]['label']}; check the log.")
        self.events.put(("cooldown",))
        restart = getattr(self, "_restart_after_stop", None)
        if restart is not None:
            self._restart_after_stop = None
            self.events.put(("restart", restart))


    def stop_all_sync(self):
        """Blocking stop used when exiting the app (no popup needed then)."""
        self.llm_cancel.set()
        for name in PROCESS_SPECS:
            if self.is_running(name):
                self.set_status(name, "stopping")
        for name in PROCESS_SPECS:
            self.stop_process(name)
        for name in PROCESS_SPECS:
            self.set_status(name, "stopped")
        self.start_cooldown()


    def monitor_processes(self):
        exited = []
        with self.process_lock:
            for name, process in list(self.processes.items()):
                code = process.poll()
                if code is None:
                    continue
                self.processes.pop(name, None)
                handle = self.log_handles.pop(name, None)
                if handle is not None:
                    handle.close()
                exited.append((name, code))
        for name, code in exited:
            if self.status.get(name) in ("stopped", "error"):
                continue
            self.set_status(name, "error" if code != 0 else "stopped")
            self.emit_log(
                f"{PROCESS_SPECS[name]['label']} exited with code {code}. "
                f"See Logs/Active_logs/{PROCESS_SPECS[name]['log']}."
            )
        self._monitor_cycles += 1
        if self._monitor_cycles % 4 == 0:
            # refresh the CPU/RAM/GPU usage columns (every ~2s)
            self.update_usage()
        if self._monitor_cycles % 12 == 0:
            self.recheck_adopted_services()
        self.resolve_stuck_starting()
        self.update_uptimes()
        self.refresh_launch_buttons()
        self.safe_after(500, self.monitor_processes)


    def resolve_stuck_starting(self):
        """Safety net: if a service stays "starting" past its own readiness timeout
        plus a margin (e.g. its worker thread died), force it to running/error so
        the busy lock can never get stuck permanently."""
        limits = {
            "llama": LLAMA_TIMEOUT_SECONDS,
            "openwebui": OPENWEBUI_TIMEOUT_SECONDS,
            "comfy": COMFY_TIMEOUT_SECONDS,
        }
        for name, limit in limits.items():
            if self.status.get(name) != "starting":
                continue
            if time.monotonic() - self.status_since.get(name, 0) <= limit + 60:
                continue
            if self.is_running(name):
                self.set_status(name, "running")
                self.emit_log(f"{PROCESS_SPECS[name]['label']} is alive but never confirmed readiness; marked as Running.")
            else:
                self.set_status(name, "error")
                self.emit_log(f"{PROCESS_SPECS[name]['label']} never became ready and is not running; marked as Check log.")


    def recheck_adopted_services(self):
        """Verify adopted (externally started) PIDs are still alive; drop dead ones."""
        def worker():
            for name, spec in PROCESS_SPECS.items():
                with self.process_lock:
                    if name not in self.adopted:
                        continue
                    pids = list(self.adopted.get(name, ()))
                try:
                    alive = set(pids_matching_commandline(spec["match"]))
                except Exception:
                    alive = set()
                try:
                    port_up = any(http_responding(url) for url in spec["urls"])
                except Exception:
                    port_up = False
                remaining = [pid for pid in pids if pid in alive]
                if remaining == pids and (pids or port_up):
                    continue
                with self.process_lock:
                    if remaining or port_up:
                        self.adopted[name] = remaining
                    else:
                        self.adopted.pop(name, None)
                if not remaining and not port_up and self.status.get(name) == "running":
                    self.emit_status(name, "stopped")
                    self.emit_log(f"{spec['label']} (detected at startup) is no longer running.")
        threading.Thread(target=worker, daemon=True).start()


    def launch_single(self, name):
        """Launch exactly one service (from its own status-row play button)."""
        if name not in PROCESS_SPECS:
            return
        if self.is_running(name):
            self.emit_log(f"{PROCESS_SPECS[name]['label']} is already running.")
            return
        label = PROCESS_SPECS[name]["label"]
        self.start_progress((name,), title=f"Launching {label}")
        if name == "comfy":
            self.launch_comfy()
            return
        self.llm_cancel.clear()
        self.set_status(name, "starting")
        process = self.start_process(name)
        if process is None:
            self.set_status(name, "error")
            return
        threading.Thread(target=self.single_worker, args=(name, process), daemon=True).start()


    def single_worker(self, name, process):
        spec = PROCESS_SPECS[name]
        limits = {
            "llama": LLAMA_TIMEOUT_SECONDS,
            "openwebui": OPENWEBUI_TIMEOUT_SECONDS,
            "comfy": COMFY_TIMEOUT_SECONDS,
        }
        timeout_is_error = {"llama": True, "openwebui": False, "comfy": False}
        self.emit_log(f"Waiting for {spec['label']} HTTP readiness…")
        result = wait_for_http(process, spec["urls"], limits[name], self.llm_cancel)
        if result == "cancelled":
            if self.status.get(name) == "starting":
                self.emit_status(name, "stopped")
            return
        if result == "ready":
            self.emit_status(name, "running")
            self.emit_log(f"{spec['label']} is ready.")
            others_done = all(
                self.status.get(n) in ("running", "error")
                for n in self.launch_targets if n != name
            )
            if others_done:
                self.events.put(("progress_finish",))
        elif result == "exited":
            self.emit_status(name, "error")
            self.emit_log(f"{spec['label']} exited during startup. Check Active_logs/{spec['log']}.")
        elif result == "timeout":
            if timeout_is_error.get(name):
                self.emit_status(name, "error")
                self.emit_log(f"{spec['label']} did not respond within {limits[name] // 60} minutes; check Logs/Active_logs/{spec['log']}.")
            else:
                self.emit_status(name, "running")
                self.emit_log(f"{spec['label']} is up but did not answer HTTP within {limits[name] // 60} minutes; check Logs/Active_logs/{spec['log']}.")


    def restart_service(self, name):
        """Recycle button: stop the service, then launch it again once stopped."""
        if self.is_busy() or not self.is_running(name):
            return
        if self._stop_thread is not None and self._stop_thread.is_alive():
            return
        label = PROCESS_SPECS[name]["label"]
        self._restart_after_stop = name
        if name in ("llama", "openwebui"):
            self.llm_cancel.set()
        self.request_stop((name,), title=f"Restarting {label}")
        self.refresh_launch_buttons()


    def kill_all_services(self):
        # Fail-safe: always allowed, even while services are starting/stopping or
        # the busy lock is stuck. That is exactly when it is needed.
        self.start_stop_progress(tuple(PROCESS_SPECS), title="Fail-safe: stopping all services")
        self.emit_log("Fail-safe: scanning for llama / OpenWebUI / ComfyUI processes…")
        threading.Thread(target=self.kill_all_worker, daemon=True).start()


    def kill_all_worker(self):
        self.llm_cancel.set()
        total = 0
        for name, spec in PROCESS_SPECS.items():
            pids = pids_matching_commandline(spec["match"])
            killed = 0
            for pid in pids:
                result = subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=15,
                    check=False,
                )
                if result.returncode == 0:
                    killed += 1
            total += killed
            if killed:
                self.emit_log(f"Killed {killed} {spec['label']} process(es).")
            else:
                self.emit_log(f"No running {spec['label']} processes found.")
        with self.process_lock:
            for name, process in list(self.processes.items()):
                if process.poll() is None:
                    self.processes.pop(name, None)
                    handle = self.log_handles.pop(name, None)
                    if handle is not None:
                        handle.close()
            self.adopted.clear()
        for name in PROCESS_SPECS:
            if self.status.get(name) in ("running", "starting", "stopping"):
                self.emit_status(name, "stopped")
        self.emit_log(f"Fail-safe done. {total} process(es) killed in total.")
        self.start_cooldown()


    def status_button_action(self, name):
        """Mini button in a status row: play launches that service, × stops it."""
        if self.is_busy():
            return
        label = PROCESS_SPECS[name]["label"]
        if self.is_running(name):
            self.request_stop((name,), title=f"Stopping {label}")
        else:
            self.launch_single(name)
        self.refresh_launch_buttons()


    def llm_active(self):
        if self.llm_thread is not None and self.llm_thread.is_alive():
            return True
        return self.is_running("llama") or self.is_running("openwebui")


    def all_apps_running(self):
        return all(self.is_running(name) for name in PROCESS_SPECS)


    def transition_state(self, names):
        states = [self.status.get(name) for name in names]
        if "stopping" in states:
            return "stopping"
        if "starting" in states:
            return "starting"
        return None


    def is_busy(self):
        if any(state in ("starting", "stopping") for state in self.status.values()):
            return True
        return time.monotonic() < self.cooldown_until


    def start_cooldown(self):
        self.cooldown_until = time.monotonic() + STOP_COOLDOWN_SECONDS
        self.refresh_launch_buttons()
        self.safe_after(int(STOP_COOLDOWN_SECONDS * 1000) + 100, self.refresh_launch_buttons)


    def update_usage(self):
        """Refresh the per-service CPU/RAM (one PowerShell call) and GPU
        (nvidia-smi, ComfyUI only) columns in the Systems section.
        No-ops off Windows."""
        samples = sample_all_process_usage()
        now = time.monotonic()
        cpus = os.cpu_count() or 1
        gpu = None
        for name, spec in PROCESS_SPECS.items():
            pids = [
                pid for pid, (_ws, _cpu, cmd) in samples.items()
                if any(m in cmd for m in spec["match"])
            ]
            ram = sum(samples[p][0] for p in pids)
            cpu_total = sum(samples[p][1] for p in pids)
            prev = self._last_cpu_sample.get(name)
            cpu_pct = 0.0
            if prev and pids and now > prev[0]:
                cpu_pct = max(
                    0.0,
                    min(100.0, (cpu_total - prev[1]) / ((now - prev[0]) * cpus) * 100.0),
                )
            self._last_cpu_sample[name] = (now, cpu_total)
            if name == "comfy" and pids and gpu is None:
                gpu = gpu_utilization()
            self.usage[name] = {
                "cpu": cpu_pct,
                "ram": ram,
                "gpu": gpu if name == "comfy" else None,
            }
            entry = self.status_items.get(name)
            if entry is not None:
                try:
                    self.canvas.itemconfigure(entry[2], text=self.usage_text(name))
                except Exception:
                    pass


    def usage_text(self, name):
        """One-line CPU/RAM(/GPU) usage string for a Systems row."""
        u = self.usage.get(name) or {"cpu": 0.0, "ram": 0, "gpu": None}
        if name == "comfy":
            # GPU first for ComfyUI, so the usage column reads consistently
            gpu = f"{u['gpu']}%" if u["gpu"] is not None else "—"
            text = f"GPU {gpu:>4}  CPU {u['cpu']:4.0f}%  RAM {u['ram'] / 1073741824:.1f}GB"
        else:
            text = f"CPU {u['cpu']:4.0f}%  RAM {u['ram'] / 1073741824:.1f}GB"
        return text

