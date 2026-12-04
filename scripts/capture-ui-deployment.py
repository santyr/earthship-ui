#!/usr/bin/env python3
"""Read-only private capture of the selected UI service and its configuration.

No reload, unit write, restart, command, profile synchronization or server startup
is performed. Captured private bytes stay outside source and browser releases.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess


PROPERTIES = (
    "Id", "LoadState", "ActiveState", "SubState", "MainPID", "FragmentPath",
    "DropInPaths", "WorkingDirectory", "ExecStart", "Environment",
    "EnvironmentFiles", "PassEnvironment", "UnsetEnvironment", "MemoryMax",
    "MemoryHigh", "TasksMax", "CPUQuotaPerSecUSec", "Restart", "KillSignal",
    "TimeoutStopUSec", "ControlGroup",
)
EXACT_ENV = {
    "RELEASE_MODE", "VITE_HOUSEHOLD_SHARED_STATE", "OPENHAB_PROXY_TARGET",
    "OPENHAB_TOKEN", "HOUSEHOLD_OBSERVATION_CACHE", "PATH", "HOME", "LANG",
    "TZ", "NODE_OPTIONS", "PORT", "HOST", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
}


def digest(value):
    return hashlib.sha256(value).hexdigest()


def digest_file(path):
    value = hashlib.sha256()
    with path.open('rb') as source:
        while chunk := source.read(1024 * 1024):
            value.update(chunk)
    return value.hexdigest()


def read_manager():
    result = subprocess.run(
        ["systemctl", "--user", "show", "earthship-ui.service", "--no-pager",
         "--property=" + ",".join(PROPERTIES)],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10,
    )
    return dict(line.split("=", 1) for line in result.stdout.decode().splitlines() if "=" in line)


def process_environment(pid):
    raw = Path(f"/proc/{pid}/environ").read_bytes()
    return {
        key: value for entry in raw.split(b"\0") if b"=" in entry
        for key, value in [entry.decode().split("=", 1)]
        if key in EXACT_ENV or key.startswith("EARTHSHIP_")
    }


def capture(destination):
    os.umask(0o077)
    destination = Path(destination).absolute()
    destination.mkdir(mode=0o700)  # Never replace a prior capture.
    manager = read_manager()
    if manager.get("LoadState") != "loaded" or manager.get("ActiveState") != "active":
        raise ValueError("Selected household UI must be loaded and active")
    pid = int(manager["MainPID"])
    if pid <= 0:
        raise ValueError("Selected service process is unavailable")
    environment = process_environment(pid)
    selected = Path(manager["WorkingDirectory"])
    if not selected.is_absolute() or not selected.is_dir():
        raise ValueError("Selected source directory is unavailable")
    fragments = [manager["FragmentPath"], *shlex.split(manager.get("DropInPaths", ""))]
    # systemd renders EnvironmentFiles as path plus one ignore_errors marker.
    # This project uses fixed paths without whitespace. Refuse ambiguous input.
    env_files = []
    tokens = shlex.split(manager.get("EnvironmentFiles", ""))
    while tokens:
        path = tokens.pop(0)
        if not path.startswith("/") or not tokens or tokens.pop(0) not in {"(ignore_errors=no)", "(ignore_errors=yes)"}:
            raise ValueError("Environment-file rendering requires explicit review")
        env_files.append(path)
    profile = environment.get("EARTHSHIP_SHADE_OWNER_PROFILE")
    paths = list(dict.fromkeys([*fragments, *env_files, *([profile] if profile else [])]))
    files = []
    for index, name in enumerate(paths):
        path = Path(name)
        if not path.is_absolute() or not path.is_file():
            raise ValueError("Referenced configuration file is unavailable")
        info = path.stat()
        if info.st_size > 2 * 1024 * 1024:
            raise ValueError("Configuration capture exceeds byte bound")
        raw = path.read_bytes()
        copy = f"original-{index:02d}.private"
        (destination / copy).write_bytes(raw)
        files.append({"path": str(path), "resolved": str(path.resolve()),
                      "symlink": os.readlink(path) if path.is_symlink() else None,
                      "sha256": digest(raw), "bytes": len(raw), "mode": info.st_mode & 0o777,
                      "uid": info.st_uid, "gid": info.st_gid, "copy": copy,
                      "role": "unit" if name in fragments else "environment" if name in env_files else "shade-owner-profile"})
    proc = Path(f"/proc/{pid}")
    executable = proc.joinpath("exe").resolve()
    command = proc.joinpath("cmdline").read_bytes().split(b"\0")
    command = [part.decode() for part in command if part]
    executable_hash = digest_file(executable)
    # Close the snapshot against PID/selection/configuration/environment drift.
    final = read_manager()
    if manager != final or environment != process_environment(pid):
        raise ValueError("UI selection or environment changed during capture")
    for value in files:
        path = Path(value["path"])
        if digest(path.read_bytes()) != value["sha256"] or str(path.resolve()) != value["resolved"]:
            raise ValueError("Configuration changed during capture")
        if (os.readlink(path) if path.is_symlink() else None) != value["symlink"]:
            raise ValueError("Configuration link changed during capture")
    private = {"schema": "earthship-ui-deployment-capture/v1", "at": datetime.now(timezone.utc).isoformat(),
               "service": "earthship-ui.service", "manager": manager, "environment": environment,
               "process": {"pid": pid, "executable": str(executable), "executableSha256": executable_hash,
                           "command": command}, "files": files,
               "operation": "read-only capture", "productionChanged": False}
    (destination / "capture.private.json").write_text(json.dumps(private, indent=2) + "\n")
    summary = {"schema": "earthship-ui-deployment-capture-summary/v1", "at": private["at"],
               "workingDirectory": str(selected), "pid": pid, "active": manager["ActiveState"],
               "executableSha256": executable_hash, "configurationFiles": len(files),
               "environmentNames": sorted(environment),
               "captureSha256": digest((destination / "capture.private.json").read_bytes()),
               "productionChanged": False}
    (destination / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_capture_directory")
    args = parser.parse_args()
    print(json.dumps(capture(args.new_capture_directory)))
