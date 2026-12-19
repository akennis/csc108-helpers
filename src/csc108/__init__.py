"""CSC108 notebook helpers: run Flask servers you wrote as background processes.

In a notebook's setup cell:

    %pip install -q git+https://github.com/akennis/csc108-helpers@v1.0.0
    from csc108 import workdir, start_server, stop_server, show_log, open_in_browser, check
    workdir()

workdir() moves into ./csc108-work/ so every file the notebook writes lands there.
start_server() runs a Python file you wrote (e.g. with %%writefile app.py) as a
background process and waits until its port accepts connections.
stop_server() stops it. show_log() prints the end of its log file.
open_in_browser() opens a running server in a Colab browser tab.
check() runs one lab self-check and records the result for the autograder.
"""
import atexit
import json
import os
import socket
import subprocess
import sys
import time

__version__ = "1.0.0"
__all__ = ["workdir", "start_server", "stop_server", "show_log", "open_in_browser", "check"]

WORKDIR_NAME = "csc108-work"

_SERVERS = {}  # port -> (process, log file name)


def workdir(name=WORKDIR_NAME):
    """Create ./<name>/ if needed and move into it (does nothing if already there).

    Every file the notebook writes (app.py, templates/, server.log, ...) then goes in that
    folder. Git ignores it, so running a notebook locally never adds files to a repository.
    """
    if os.path.basename(os.getcwd()) != name:
        os.makedirs(name, exist_ok=True)
        os.chdir(name)
    return os.getcwd()


def _port_open(port, host="127.0.0.1"):
    with socket.socket() as s:
        s.settimeout(0.2)
        return s.connect_ex((host, port)) == 0


def _pids_listening(port):
    """Linux only: find processes listening on `port` by reading /proc."""
    inodes = set()
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(table) as f:
                next(f)
                for line in f:
                    parts = line.split()
                    local, state, inode = parts[1], parts[3], parts[9]
                    if state == "0A" and int(local.rsplit(":", 1)[1], 16) == port:
                        inodes.add(inode)
        except (OSError, StopIteration):
            pass
    pids = set()
    if not inodes:
        return pids
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            for fd in os.listdir(f"/proc/{pid}/fd"):
                link = os.readlink(f"/proc/{pid}/fd/{fd}")
                if link.startswith("socket:[") and link[8:-1] in inodes:
                    pids.add(int(pid))
        except OSError:
            continue
    pids.discard(os.getpid())
    return pids


def show_log(log="server.log", lines=20):
    """Print the last `lines` lines of a server log."""
    try:
        with open(log) as f:
            tail = f.readlines()[-lines:]
        print("".join(tail) if tail else f"({log} is empty)")
    except FileNotFoundError:
        print(f"({log} does not exist yet)")


def stop_server(port=None, quiet=False):
    """Stop the server on `port` (or every server started here if port is None)."""
    ports = list(_SERVERS) if port is None else [port]
    for p in ports:
        proc, _ = _SERVERS.pop(p, (None, None))
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        # A server left over from an earlier run (e.g. before a kernel restart)
        for pid in _pids_listening(p):
            try:
                os.kill(pid, 15)
            except OSError:
                pass
        for _ in range(50):
            if not _port_open(p):
                break
            time.sleep(0.1)
        if not quiet:
            print(f"Server on port {p} stopped.")


def start_server(script="app.py", port=5000, args=(), log="server.log", timeout=15, env=None):
    """Run `python script` in the background; wait until `port` accepts connections."""
    stop_server(port, quiet=True)
    logf = open(log, "w")
    proc = subprocess.Popen(
        [sys.executable, script, *map(str, args)],
        stdout=logf, stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONUNBUFFERED": "1", **(env or {})},
    )
    _SERVERS[port] = (proc, log)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            _SERVERS.pop(port, None)
            show_log(log)
            raise RuntimeError(f"{script} exited with code {proc.returncode} (log above).")
        if _port_open(port):
            print(f"Server running: {script} on port {port} (pid {proc.pid}), log: {log}")
            return proc
        time.sleep(0.1)
    show_log(log)
    stop_server(port, quiet=True)
    raise RuntimeError(f"{script} did not open port {port} within {timeout}s (log above).")


def open_in_browser(port=5000, path="/"):
    """Colab: open the running server in a browser tab via Colab's port proxy."""
    try:
        from google.colab import output
        output.serve_kernel_port_as_window(port, path=path)
    except ImportError:
        print(f"Not running in Colab. Open http://127.0.0.1:{port}{path}")


def check(label, test):
    """Lab self-check: run `test` (a function or a bool) and print a pass/fail line.

    It never raises, so the notebook keeps running when a check fails. Results are
    recorded in selfcheck_results.json, which the autograder reads.
    """
    try:
        ok, why = bool(test() if callable(test) else test), ""
    except Exception as e:  # a failing check must not stop the notebook
        ok, why = False, f"{type(e).__name__}: {e}"
    print(("✅ " if ok else "❌ ") + label + (f"  ({why})" if why else ""))
    try:
        with open("selfcheck_results.json") as f:
            results = json.load(f)
    except (OSError, ValueError):
        results = {}
    results[label] = ok
    with open("selfcheck_results.json", "w") as f:
        json.dump(results, f, indent=1)
    return ok


atexit.register(stop_server, None, True)
