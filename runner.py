"""Runs the launch and update actions for a Hangar entry.

Everything goes through the login shell (/bin/zsh -lc) so PATH, brew,
nvm etc. resolve the way they do in your terminal -- this was the
riskiest assumption in the spec and the spike proved it works, as long
as stdin is detached (a login shell that inherits a real stdin can hang).

This module is deliberately synchronous and UI-free: run_update blocks
until the command finishes, so you can test it straight from a prompt.
app.py is what runs it on a background thread and draws the spinner.
"""
import os
import signal
import subprocess
import time

LOGIN_SHELL = "/bin/zsh"
UPDATE_TIMEOUT_SECONDS = 10 * 60  # spec rule 4; change here to adjust


def launch(entry):
    """Perform an entry's launch action. Raises RuntimeError on failure.

    App bundles open normally (and outlive Hangar because `open` hands
    them to launchd). Shell launches run detached in a new session so
    closing Hangar never kills them.
    """
    action = entry["launch"]
    if action["type"] == "app":
        path = os.path.expanduser(action["path"])
        result = subprocess.run(
            ["/usr/bin/open", path],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or f"Could not open {path}")
    elif action["type"] == "shell":
        working_dir = os.path.expanduser(action.get("working_dir") or "~")
        subprocess.Popen(
            [LOGIN_SHELL, "-lc", action["command"]],
            cwd=working_dir,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,  # detach: survives Hangar quitting
        )
    else:
        raise RuntimeError(f"Unknown launch type: {action['type']!r}")


def run_update(entry):
    """Run an entry's update command and return a result dict:

        {"exit_code": int, "output": str, "duration": float, "timed_out": bool}

    stdout and stderr are merged into one chronological stream. On
    timeout the whole process group is killed and the output so far is
    returned with timed_out=True. Never raises for a failed command --
    a nonzero exit is data, not an exception.
    """
    action = entry["update"]
    working_dir = os.path.expanduser(action.get("working_dir") or "~")
    started = time.time()

    process = subprocess.Popen(
        [LOGIN_SHELL, "-lc", action["command"]],
        cwd=working_dir,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,  # own process group, so we can kill the whole chain
    )

    timed_out = False
    try:
        output, _ = process.communicate(timeout=UPDATE_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_group(process)
        output, _ = process.communicate()  # collect whatever was buffered

    duration = time.time() - started
    return {
        "exit_code": process.returncode,
        "output": output or "",
        "duration": duration,
        "timed_out": timed_out,
    }


def _kill_process_group(process):
    """Kill the command and anything it spawned. Best effort."""
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except ProcessLookupError:
        pass  # already gone


# Run directly to exercise the update path without any UI:
#   .venv/bin/python3 runner.py
if __name__ == "__main__":
    print("A successful update:")
    ok = run_update({"update": {"command": "echo hello && echo done", "working_dir": "~"}})
    print(ok, "\n")

    print("A failing update (exit 1):")
    bad = run_update({"update": {"command": "echo oops >&2; exit 1", "working_dir": "~"}})
    print(bad, "\n")

    print("PATH resolution through the login shell:")
    path_check = run_update({"update": {"command": "which git node", "working_dir": "~"}})
    print(path_check)