#!/usr/bin/env python3
"""Download and run Oar's pinned open-weight models on this computer."""

import argparse
from contextlib import contextmanager
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
from urllib.error import URLError
from urllib.request import Request, urlopen
import zipfile


ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "models.json").read_text(encoding="utf-8"))
PROFILES = CONFIG["profiles"]
RUNTIME = CONFIG["runtime"]
HOME = Path(os.environ.get("OAR_HOME") or ROOT / ".oar").expanduser().resolve()
RELEASE = "https://github.com/finn-ship-it/oar-model/releases/download/" + CONFIG["release"]
LLAMA_RELEASE = "https://github.com/ggml-org/llama.cpp/releases/download/" + RUNTIME["tag"]
BLOCK = 4 * 1024 * 1024


def matches(path, item):
    if not path.is_file() or path.stat().st_size != item["bytes"]:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(BLOCK), b""):
            digest.update(chunk)
    return digest.hexdigest() == item["sha256"]


@contextmanager
def setup_lock(home):
    """One downloader owns the resumable files. The OS releases this lock on exit."""
    home.mkdir(parents=True, exist_ok=True)
    with (home / "setup.lock").open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("Another Oar download is running. Try again when it finishes.") from error
        yield


def transfer(url, partial, size):
    offset = partial.stat().st_size if partial.exists() else 0
    headers = {"User-Agent": "Oar-Model/1.0", "Accept-Encoding": "identity"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
        # Get a fresh signed redirect for the remaining range, including after a long pause.
        url += "?offset=" + str(offset)
    with urlopen(Request(url, headers=headers), timeout=45) as response:
        if response.status == 206:
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
            if not match or int(match[1]) != offset or int(match[3]) != size:
                raise ValueError("The download server returned a different byte range.")
            mode = "ab"
        elif response.status == 200:
            offset = 0
            mode = "wb"
        else:
            raise ValueError(f"Unexpected download response {response.status}.")
        position = offset
        with partial.open(mode) as stream:
            for chunk in iter(lambda: response.read(BLOCK), b""):
                position += len(chunk)
                if position > size:
                    raise ValueError("The download exceeded its published size.")
                stream.write(chunk)
        if position == offset:
            raise ValueError("The server returned an empty download.")


def obtain(folder, item, urls):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / item["file"]
    if path.exists():
        if matches(path, item):
            return path
        raise ValueError(f"The existing file failed verification. Move it aside and retry: {path}")
    partial = path.with_suffix(path.suffix + ".part")
    last_error = None
    for url in urls:
        print(f"Fetching {item['file']} ({item['bytes']:,} bytes) from {url.split('/')[2]}…",
              file=sys.stderr, flush=True)
        for _ in range(2):
            try:
                while not partial.exists() or partial.stat().st_size < item["bytes"]:
                    transfer(url, partial, item["bytes"])
                if not matches(partial, item):
                    partial.unlink()
                    raise ValueError("The downloaded file failed SHA-256 verification.")
                partial.replace(path)
                return path
            except (OSError, URLError, http.client.HTTPException, ValueError) as error:
                last_error = error
                print(f"Download interrupted: {error}", file=sys.stderr, flush=True)
    raise ValueError(f"Download incomplete. Run the same command to resume. {last_error}")


def get_model(profile):
    item = PROFILES[profile]
    return obtain(HOME / "models", item, [RELEASE + "/" + item["file"], item["source"]])


def runtime_item():
    machine = platform.machine().lower()
    machine = {"aarch64": "arm64", "amd64": "x86_64"}.get(machine, machine)
    key = f"{platform.system()}-{machine}"
    if key not in RUNTIME["platforms"]:
        raise ValueError(f"No pinned native build for {key}. Use 'fetch' to get the GGUF alone.")
    return RUNTIME["platforms"][key]


def safe_member(name):
    parts = PurePosixPath(name).parts
    if not parts or name.startswith("/") or ".." in parts or "\\" in name or ":" in name:
        raise ValueError("Unexpected path in runtime archive.")


def unpack_runtime(archive, destination):
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as bundle:
            for name in bundle.namelist():
                safe_member(name)
            bundle.extractall(destination)
    else:
        with tarfile.open(archive, "r:gz") as bundle:
            for member in bundle:
                safe_member(member.name)
                if member.issym():
                    safe_member(member.linkname)
                    if "/" in member.linkname:
                        raise ValueError("Unexpected library link in runtime archive.")
                elif not (member.isfile() or member.isdir()):
                    raise ValueError("Unexpected entry in runtime archive.")
            bundle.extractall(destination)


def completion_binary(directory):
    name = "llama-completion.exe" if os.name == "nt" else "llama-completion"
    bins = list(directory.rglob(name))
    if len(bins) != 1:
        raise ValueError("The local runtime is missing. Run 'setup' for your chosen model.")
    return bins[0]


def check_runtime(binary):
    result = subprocess.run([str(binary), "--version"], capture_output=True, timeout=20)
    expected = "build 12503, commit " + RUNTIME["commit"][:9]
    if result.returncode or expected.encode() not in result.stdout + result.stderr:
        raise ValueError("This computer could not run the pinned llama.cpp b12503 binary.")


def setup_runtime():
    package = runtime_item()
    installed = HOME / "runtime" / RUNTIME["tag"]
    if not installed.exists():
        archive = obtain(HOME / "downloads", package, [LLAMA_RELEASE + "/" + package["file"]])
        installed.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=installed.parent) as work:
            staging = Path(work) / "runtime"
            staging.mkdir()
            unpack_runtime(archive, staging)
            check_runtime(completion_binary(staging))
            staging.rename(installed)
    binary = completion_binary(installed)
    check_runtime(binary)
    return binary


def ask(profile, question, runtime):
    item = PROFILES[profile]
    weights = HOME / "models" / item["file"]
    if not matches(weights, item):
        raise ValueError(f"Missing or altered {item['name']} file. Run 'setup --model {profile}'.")
    binary = runtime.resolve() if runtime else completion_binary(HOME / "runtime" / RUNTIME["tag"])
    check_runtime(binary)
    if question is None:
        question = input("Ask Oar: ") if sys.stdin.isatty() else sys.stdin.read()
    if not question.strip():
        raise ValueError("Enter a question or pipe in text.")
    command = [
        str(binary), "--offline", "--model", str(weights), "--device", "none", "--n-gpu-layers", "0",
        "--threads", "2", "--threads-batch", "2", "--ctx-size", "1024", "--batch-size", "64",
        "--ubatch-size", "64", "--no-repack", "--no-warmup", "--poll", "0", "--poll-batch", "0",
        "--predict", "108", "--temp", "0", "--seed", "17", "--simple-io", "--no-display-prompt",
        "--conversation", "--single-turn", "--jinja", "--no-escape",
    ]
    if profile == "desktop":
        command.extend(["--system-prompt", "/no_think", "--reasoning", "off"])
    # Unix can pass a private pipe directly. The Windows CLI accepts inline prompt text.
    command.extend(["--prompt", question] if os.name == "nt" else ["--file", "/dev/stdin"])
    result = subprocess.run(command, input=question, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"The native runtime exited with code {result.returncode}.")
    answer = result.stdout.strip().removesuffix("[end of text]").strip()
    if not answer:
        raise ValueError("The model produced an empty reply.")
    print(answer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="Download and verify just the chosen GGUF")
    setup = commands.add_parser("setup", help="Download and verify the GGUF and the CPU runtime")
    query = commands.add_parser("ask", help="Run one short prompt offline")
    for command in (fetch, setup, query):
        command.add_argument("--model", choices=PROFILES, default="pocket")
    query.add_argument("--runtime", type=Path, help="Path to your own llama-completion b12503 executable")
    query.add_argument("question", nargs="?", help="Prompt text, or omit to read from standard input")
    args = parser.parse_args()
    if args.command == "ask":
        ask(args.model, args.question, args.runtime)
    else:
        with setup_lock(HOME):
            if args.command == "setup":
                setup_runtime()
            weights = get_model(args.model)
        print(f"Verified {PROFILES[args.model]['name']}\n{weights}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile, EOFError) as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        sys.exit(130)
