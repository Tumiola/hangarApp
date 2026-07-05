"""
Spike for Hangar's riskiest assumption (spec rule 2).

Menu bar apps inherit a minimal environment, not your shell environment.
The plan is to run every update command through `zsh -lc` so PATH, brew,
nvm etc. resolve like they do in your terminal. This script proves that.

Run it two ways and compare:

1. From your terminal (baseline):
   .venv/bin/python3 spike_login_shell.py

2. From a scrubbed environment that mimics how launchd starts a
   menu bar app (this is the run that matters):
   env -i HOME="$HOME" ./.venv/bin/python3 spike_login_shell.py

If run 2 finds brew git and node, the approach works.
"""
import subprocess

CHECKS = [
    "echo PATH=$PATH",
    "which git node npm",
    "git --version && node --version",
]

for check in CHECKS:
    result = subprocess.run(
        ["/bin/zsh", "-lc", check],
        capture_output=True, text=True, timeout=30,
        stdin=subprocess.DEVNULL,
    )
    print(f"$ {check}")
    print(result.stdout.strip())
    if result.stderr.strip():
        print("stderr:", result.stderr.strip())
    print()