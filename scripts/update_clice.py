#!/usr/bin/env python3
"""Check the newest clice release against this plugin and record the verified version.

The script downloads the release for the current system, runs the same clice commands and
the same LSP handshake the plugin uses, then updates clice-version.json. When the release
changes, it also bumps the plugin patch version and adds a changelog entry.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_PATH = ROOT / "plugins" / "clice" / "plugin.json"
CHANGELOG_PATH = ROOT / "plugins" / "clice" / "CHANGELOG.md"
SUPPORT_PATH = ROOT / "clice-version.json"
API = "https://api.github.com/repos/clice-io/clice"
USER_AGENT = "winc-plugin-clice-updater"

ASSET_SUFFIXES = {
    ("windows", "x86_64"): "x86_64-w64-mingw32.zip",
    ("windows", "aarch64"): "aarch64-w64-mingw32.zip",
    ("linux", "x86_64"): "x86_64-unknown-linux-gnu.tar.gz",
    ("linux", "aarch64"): "aarch64-unknown-linux-gnu.tar.gz",
    ("macos", "x86_64"): "x86_64-apple-darwin.tar.gz",
    ("macos", "aarch64"): "aarch64-apple-darwin.tar.gz",
}


class UpdateError(Exception):
    pass


def log(message: str) -> None:
    print(message, flush=True)


def run(
    args: list[str],
    cwd: Path | None = None,
    timeout: int = 600,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    log("$ " + " ".join(shlex.quote(str(arg)) for arg in args))
    try:
        result = subprocess.run(
            [str(arg) for arg in args],
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError as error:
        raise UpdateError(f"cannot start {args[0]}: {error}") from error
    except subprocess.TimeoutExpired as error:
        raise UpdateError(f"{args[0]} did not finish within {timeout}s") from error
    if check and result.returncode != 0:
        tail = (result.stdout + result.stderr).strip().splitlines()[-20:]
        raise UpdateError(
            f"{' '.join(args)} exited with {result.returncode}:\n" + "\n".join(tail)
        )
    return result


def github_get(url: str) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace")[:500]
        hint = ""
        if error.code in (403, 429) and not token:
            hint = " (set GITHUB_TOKEN to raise the rate limit)"
        raise UpdateError(f"GitHub API {url} returned {error.code}{hint}: {body}") from error
    except urllib.error.URLError as error:
        raise UpdateError(f"cannot reach GitHub API: {error.reason}") from error


def fetch_release(channel: str) -> dict:
    if channel == "stable":
        release = github_get(f"{API}/releases/latest")
        if not isinstance(release, dict):
            raise UpdateError("GitHub returned no stable release")
        return release
    releases = github_get(f"{API}/releases?per_page=50")
    if not isinstance(releases, list):
        raise UpdateError("GitHub returned no releases")
    for release in releases:
        if isinstance(release, dict) and release.get("prerelease"):
            return release
    raise UpdateError("no nightly release found")


def platform_key() -> tuple[str, str]:
    system = {"win32": "windows", "darwin": "macos", "linux": "linux"}.get(sys.platform)
    if system is None:
        raise UpdateError(f"unsupported system: {sys.platform}")
    machine = platform.machine().lower()
    arch = {
        "x86_64": "x86_64",
        "amd64": "x86_64",
        "aarch64": "aarch64",
        "arm64": "aarch64",
    }.get(machine)
    if arch is None:
        raise UpdateError(f"unsupported processor: {platform.machine()}")
    return system, arch


def find_asset(release: dict, suffix: str) -> dict:
    tag = release["tag_name"].removeprefix("v")
    name = f"clice-{tag}.{suffix}"
    for asset in release.get("assets", []):
        if asset.get("name") == name:
            return asset
    available = ", ".join(asset.get("name", "?") for asset in release.get("assets", []))
    raise UpdateError(f"release {release['tag_name']} has no asset {name} (assets: {available})")


def download(asset: dict, destination: Path) -> str:
    url = asset["browser_download_url"]
    log(f"Downloading {asset['name']} ({asset['size'] / 1024 / 1024:.1f} MB)")
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=600) as response, destination.open("wb") as out:
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
            out.write(block)
    if destination.stat().st_size != asset["size"]:
        raise UpdateError(
            f"{asset['name']}: downloaded {destination.stat().st_size} bytes, "
            f"expected {asset['size']}"
        )
    return digest.hexdigest()


def extract(archive: Path, destination: Path) -> Path:
    log(f"Extracting {archive.name}")
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.infolist():
                target = (destination / member.filename).resolve()
                if not target.is_relative_to(destination.resolve()):
                    raise UpdateError(f"archive member escapes the folder: {member.filename}")
                bundle.extract(member, destination)
    else:
        with tarfile.open(archive) as bundle:
            try:
                bundle.extractall(destination, filter="data")
            except TypeError:  # Python before 3.12 has no extraction filter
                bundle.extractall(destination)
    pattern = "clice.exe" if sys.platform == "win32" else "clice"
    candidates = sorted(destination.rglob(pattern))
    binaries = [
        candidate
        for candidate in candidates
        if candidate.parent.name == "bin" and candidate.is_file()
    ]
    if not binaries:
        raise UpdateError(f"no bin/{pattern} found in {archive.name}")
    binary = binaries[0]
    if sys.platform != "win32":
        binary.chmod(binary.stat().st_mode | 0o111)
    resource = binary.parent.parent / "lib" / "clang"
    if not resource.is_dir():
        log(f"Warning: {resource} is missing from the archive")
    return binary


def plugin_problem_patterns() -> list[dict]:
    manifest = json.loads(PLUGIN_PATH.read_text(encoding="utf-8"))
    patterns = manifest.get("problemPatterns", {}).get("clice", [])
    return [entry for entry in patterns if isinstance(entry, dict)]


def match_problems(lines: list[str], patterns: list[dict]) -> list[re.Match[str]]:
    compiled = [re.compile(entry["regexp"]) for entry in patterns]
    found = []
    for line in lines:
        for regexp in compiled:
            match = regexp.match(line)
            if match:
                found.append(match)
                break
    return found


def same_file(a: str, b: Path) -> bool:
    left = os.path.normcase(os.path.normpath(a))
    right = os.path.normcase(os.path.normpath(str(b)))
    return left == right


def write_project(folder: Path, compiler: str) -> tuple[Path, Path]:
    main = folder / "main.cpp"
    badly = folder / "badly.cpp"
    main.write_text(
        "int main() {\n"
        "  int unused = 3;\n"
        "  return 0;\n"
        "}\n",
        encoding="utf-8",
    )
    badly.write_text("int  main( ){return 0;}\n", encoding="utf-8")
    (folder / ".clang-format").write_text("BasedOnStyle: LLVM\n", encoding="utf-8")
    (folder / ".clang-tidy").write_text(
        'Checks: "-*,clang-diagnostic-*,bugprone-*"\n', encoding="utf-8"
    )
    compiler_parts = shlex.split(compiler)
    if not compiler_parts:
        raise UpdateError("the compiler command is empty")
    entries = []
    for source in (main, badly):
        command = " ".join(
            [
                *(shlex.quote(part) for part in compiler_parts),
                "-std=c++20",
                "-Wall",
                "-c",
                source.name,
                "-o",
                source.stem + ".o",
            ]
        )
        entries.append(
            {
                "directory": folder.as_posix(),
                "file": source.name,
                "command": command,
            }
        )
    (folder / "compile_commands.json").write_text(
        json.dumps(entries, indent=2) + "\n", encoding="utf-8"
    )
    return main, badly


def check_lint(binary: Path, project: Path, main: Path) -> None:
    result = run([binary, "lint"], cwd=project, check=False)
    output = result.stdout + "\n" + result.stderr
    if result.returncode != 1:
        raise UpdateError(
            f"clice lint exited with {result.returncode}, expected 1 for findings:\n"
            + output[-2000:]
        )
    problems = match_problems(output.splitlines(), plugin_problem_patterns())
    matching = [match for match in problems if same_file(match.group(1), main)]
    if not matching:
        raise UpdateError(
            "clice lint output does not match the plugin problem pattern:\n" + output[-2000:]
        )
    codes = [match.group(6) for match in matching if match.group(6)]
    if not any(code.startswith("clang-diagnostic-") for code in codes):
        raise UpdateError(f"clice lint findings have no clang-diagnostic code: {codes}")
    sample = matching[0]
    log(
        "Lint finding parsed: "
        f"{sample.group(1)}:{sample.group(2)}:{sample.group(3)} "
        f"{sample.group(4)} [{sample.group(6)}] {sample.group(5)}"
    )


def check_format(binary: Path, project: Path, badly: Path) -> None:
    result = run([binary, "format", "--check"], cwd=project, check=False)
    output = result.stdout + "\n" + result.stderr
    if result.returncode != 1:
        raise UpdateError(
            f"clice format --check exited with {result.returncode}, expected 1 for "
            "unformatted files:\n" + output[-2000:]
        )
    problems = match_problems(output.splitlines(), plugin_problem_patterns())
    matching = [match for match in problems if same_file(match.group(1), badly)]
    if not matching:
        raise UpdateError(
            "clice format --check output does not match the plugin problem pattern:\n"
            + output[-2000:]
        )
    log(f"Format finding parsed: {matching[0].group(0)}")


def check_index(binary: Path, project: Path) -> None:
    result = run([binary, "index"], cwd=project)
    if "translation unit" not in result.stdout.lower() and "indexed" not in result.stdout.lower():
        raise UpdateError(f"clice index did not report an index:\n{result.stdout[-2000:]}")
    log(result.stdout.strip().splitlines()[-1])


def check_command(binary: Path, project: Path) -> None:
    result = run([binary, "command", "main.cpp"], cwd=project)
    if "resolved:" not in result.stdout:
        raise UpdateError(f"clice command printed no resolved command:\n{result.stdout[-2000:]}")


def check_query(binary: Path, project: Path) -> None:
    result = run([binary, "query", "file-deps", "main.cpp"], cwd=project)
    try:
        answer = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise UpdateError(f"clice query did not print JSON: {error}") from error
    payload = answer.get("result", answer) if isinstance(answer, dict) else answer
    if not isinstance(payload, dict) or "includes" not in payload:
        raise UpdateError(f"clice query returned an unexpected answer: {answer}")


def check_analyze(binary: Path, project: Path) -> None:
    result = run([binary, "analyze", "modules"], cwd=project)
    try:
        answer = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise UpdateError(f"clice analyze did not print JSON: {error}") from error
    if not isinstance(answer, dict) or "modules" not in answer:
        raise UpdateError(f"clice analyze returned an unexpected answer: {answer}")


def read_message(stream) -> dict:
    header = b""
    while b"\r\n\r\n" not in header:
        byte = stream.read(1)
        if not byte:
            raise UpdateError("clice serve closed stdout before a response")
        header += byte
    match = re.search(br"Content-Length:\s*(\d+)", header, re.IGNORECASE)
    if not match:
        raise UpdateError(f"clice serve sent a frame without Content-Length: {header!r}")
    length = int(match.group(1))
    body = b""
    while len(body) < length:
        block = stream.read(length - len(body))
        if not block:
            raise UpdateError("clice serve closed stdout inside a frame")
        body += block
    return json.loads(body)


def send_message(stream, message: dict) -> None:
    body = json.dumps(message).encode("utf-8")
    stream.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    stream.flush()


def check_lsp(binary: Path, project: Path) -> None:
    process = subprocess.Popen(
        [str(binary), "serve"],
        cwd=str(project),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    outcome: list[BaseException] = []

    def handshake() -> None:
        try:
            assert process.stdin and process.stdout
            uri = project.resolve().as_uri()
            send_message(
                process.stdin,
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "processId": os.getpid(),
                        "rootUri": uri,
                        "capabilities": {},
                        "workspaceFolders": [{"uri": uri, "name": project.name}],
                    },
                },
            )
            response = read_message(process.stdout)
            if "error" in response:
                raise UpdateError(f"clice serve rejected initialize: {response['error']}")
            capabilities = response.get("result", {}).get("capabilities", {})
            required = [
                "completionProvider",
                "definitionProvider",
                "documentFormattingProvider",
                "semanticTokensProvider",
            ]
            missing = [name for name in required if name not in capabilities]
            if missing:
                raise UpdateError(f"clice serve lacks capabilities: {missing}")
            send_message(process.stdin, {"jsonrpc": "2.0", "method": "initialized", "params": {}})
            send_message(
                process.stdin,
                {"jsonrpc": "2.0", "id": 2, "method": "shutdown", "params": None},
            )
            for _ in range(50):
                message = read_message(process.stdout)
                if message.get("id") == 2:
                    break
            else:
                raise UpdateError("clice serve did not answer shutdown")
            send_message(process.stdin, {"jsonrpc": "2.0", "method": "exit", "params": None})
            process.stdin.close()
            process.wait(timeout=15)
        except BaseException as error:  # noqa: BLE001 - re-raised in the main thread
            outcome.append(error)

    thread = threading.Thread(target=handshake, daemon=True)
    thread.start()
    thread.join(60)
    if thread.is_alive():
        process.kill()
        raise UpdateError("clice serve did not finish the LSP handshake within 60s")
    if outcome:
        error = outcome[0]
        if isinstance(error, UpdateError):
            raise error
        raise UpdateError(f"clice serve handshake failed: {error}")
    log("LSP handshake parsed: initialize, capabilities, shutdown, exit")


def smoke_test(binary: Path, compiler: str) -> None:
    version = run([binary, "--version"], timeout=60)
    log(version.stdout.strip().splitlines()[0])
    help_text = run([binary, "--help"], timeout=60).stdout
    for command in ("serve", "index", "lint", "format", "command", "query", "analyze"):
        if not re.search(rf"^\s*{command}\b", help_text, re.MULTILINE):
            raise UpdateError(f"clice --help does not list the {command} command")
    with tempfile.TemporaryDirectory(prefix="winc-clice-") as temp:
        project = Path(temp)
        main, badly = write_project(project, compiler)
        check_lint(binary, project, main)
        check_format(binary, project, badly)
        check_index(binary, project)
        check_command(binary, project)
        check_query(binary, project)
        check_analyze(binary, project)
        check_lsp(binary, project)


def bump_patch(version: str) -> str:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        raise UpdateError(f"plugin version is not X.Y.Z: {version}")
    major, minor, patch = (int(part) for part in match.groups())
    return f"{major}.{minor}.{patch + 1}"


def update_plugin_version(new_version: str) -> None:
    text = PLUGIN_PATH.read_text(encoding="utf-8")
    updated, count = re.subn(
        r'("version":\s*")[^"]+(")',
        rf"\g<1>{new_version}\g<2>",
        text,
        count=1,
    )
    if count != 1:
        raise UpdateError("cannot find the version field in plugins/clice/plugin.json")
    PLUGIN_PATH.write_text(updated, encoding="utf-8")


def add_changelog_entry(version: str, tag: str, date: str) -> None:
    text = CHANGELOG_PATH.read_text(encoding="utf-8")
    marker = "# Changelog\n\n"
    if marker not in text:
        raise UpdateError("CHANGELOG.md does not start with '# Changelog'")
    entry = f"## {version}\n\n- Verified against clice {tag} ({date}).\n\n"
    CHANGELOG_PATH.write_text(text.replace(marker, marker + entry, 1), encoding="utf-8")


def write_support(
    channel: str,
    tag: str,
    released: str,
    asset_name: str,
    sha256: str,
    dry_run: bool,
) -> None:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    document = {
        "channel": channel,
        "version": tag,
        "released": released,
        "verified": today,
        "asset": {"name": asset_name, "sha256": sha256},
    }
    if dry_run:
        log("Would write clice-version.json:")
        log(json.dumps(document, indent=2))
        return
    SUPPORT_PATH.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--channel",
        choices=("stable", "nightly"),
        help="release channel to track; defaults to the channel in clice-version.json",
    )
    parser.add_argument("--force", action="store_true", help="re-check the current version")
    parser.add_argument("--dry-run", action="store_true", help="check but write nothing")
    parser.add_argument(
        "--binary",
        type=Path,
        help="use this clice binary instead of downloading a release",
    )
    parser.add_argument("--tag", help="release tag for --binary")
    parser.add_argument("--asset", help="release asset name to download")
    parser.add_argument(
        "--compiler",
        default=os.environ.get("CLICE_TEST_COMPILER", "c++"),
        help="compiler command for the temporary project (default: c++)",
    )
    args = parser.parse_args()

    support = json.loads(SUPPORT_PATH.read_text(encoding="utf-8"))
    channel = args.channel or support.get("channel", "stable")

    with tempfile.TemporaryDirectory(prefix="clice-release-") as temp:
        temp_path = Path(temp)
        if args.binary:
            tag = args.tag or support.get("version")
            if not tag:
                raise UpdateError("--binary needs --tag when clice-version.json has no version")
            released = support.get("released", "")
            asset_name = args.asset or f"clice-{tag.removeprefix('v')}.local"
            binary = args.binary.resolve()
            if not binary.is_file():
                raise UpdateError(f"no such binary: {binary}")
            sha256 = hashlib.sha256(binary.read_bytes()).hexdigest()
        else:
            release = fetch_release(channel)
            tag = release["tag_name"]
            released = release.get("published_at", "")
            current = support.get("version")
            if tag == current and not args.force:
                log(f"clice {tag} is already the verified version; nothing to do")
                return 0
            if (
                not args.force
                and current
                and released
                and support.get("released")
                and released <= support["released"]
            ):
                log(
                    f"clice {tag} ({released}) is not newer than {current} "
                    f"({support['released']}); nothing to do"
                )
                return 0
            system, arch = platform_key()
            suffix = args.asset or ASSET_SUFFIXES.get((system, arch))
            if not suffix:
                raise UpdateError(f"no release asset for {system} {arch}")
            asset = find_asset(release, suffix)
            archive = temp_path / asset["name"]
            sha256 = download(asset, archive)
            log(f"sha256 {sha256}")
            binary = extract(archive, temp_path / "clice")
            asset_name = asset["name"]

        smoke_test(binary, args.compiler)

        changed = support.get("version") != tag
        if changed:
            old_version = json.loads(PLUGIN_PATH.read_text(encoding="utf-8"))["version"]
            new_version = bump_patch(old_version)
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            if args.dry_run:
                log(f"Would bump plugin {old_version} -> {new_version} for clice {tag}")
            else:
                update_plugin_version(new_version)
                add_changelog_entry(new_version, tag, today)
                log(f"Bumped plugin {old_version} -> {new_version}")
        write_support(
            channel,
            tag,
            released,
            asset_name,
            sha256,
            args.dry_run,
        )
        if args.dry_run:
            log(f"clice {tag} passed all checks; nothing was written")
        else:
            log(f"clice {tag} verified and recorded")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except UpdateError as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
