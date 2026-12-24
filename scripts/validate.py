#!/usr/bin/env python3
"""Validate the plugin manifest, locales and repository metadata."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_DIR = ROOT / "plugins" / "clice"
SCHEMA_PATH = ROOT / "schema" / "plugin.schema.json"
EXPECTED_SCHEMA = "https://winc.si/schema/plugin.schema.json"
SETTING_REFERENCE = re.compile(r"\$\{setting:([A-Za-z][A-Za-z0-9._-]*)\}")
LOCALE_REFERENCE = re.compile(r'"%([^"%]+)%"')
BUILTIN_ICON = re.compile(r"^winc:[a-z0-9-]+$")


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def load_json(path: Path, errors: list[str]) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail(errors, f"missing {path.relative_to(ROOT)}")
    except json.JSONDecodeError as error:
        fail(errors, f"invalid JSON in {path.relative_to(ROOT)}: {error}")
    return {}


def without_patterns(value):
    """Drop regex patterns Python's re cannot compile, such as \\p{Alphabetic}.

    The schema's patterns use Unicode properties; Winc's own parser checks them, and the
    identifier and version rules below cover the manifest fields that matter here.
    """
    if isinstance(value, dict):
        return {
            key: without_patterns(item)
            for key, item in value.items()
            if key != "pattern"
        }
    if isinstance(value, list):
        return [without_patterns(item) for item in value]
    return value


def check_schema(manifest: dict, errors: list[str]) -> None:
    schema = load_json(SCHEMA_PATH, errors)
    if not schema:
        return
    validator = Draft202012Validator(without_patterns(schema))
    for error in sorted(validator.iter_errors(manifest), key=lambda e: list(e.path)):
        location = ".".join(str(part) for part in error.path) or "<root>"
        fail(errors, f"plugin.json {location}: {error.message}")
    plugin_id = manifest.get("id")
    if not isinstance(plugin_id, str) or not re.fullmatch(r"[a-z0-9._-]*[a-z0-9_-]", plugin_id):
        fail(errors, f"plugin.json id is invalid: {plugin_id!r}")
    version = manifest.get("version")
    if not isinstance(version, str) or not re.fullmatch(
        r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
        r"(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?(\+[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?",
        version,
    ):
        fail(errors, f"plugin.json version is not semver: {version!r}")
    if not isinstance(manifest.get("winc"), str) or not manifest["winc"]:
        fail(errors, "plugin.json winc bounds are missing")


def check_locales(manifest: dict, errors: list[str]) -> None:
    raw = json.dumps(manifest)
    used = set(LOCALE_REFERENCE.findall(raw))
    locale_dir = PLUGIN_DIR / "locales"
    files = sorted(locale_dir.glob("*.json"))
    if not files:
        fail(errors, "no locale files in plugins/clice/locales")
        return
    for path in files:
        locale = load_json(path, errors)
        missing = sorted(used - locale.keys())
        unused = sorted(locale.keys() - used)
        if missing:
            fail(errors, f"{path.name} missing keys: {missing}")
        if unused:
            fail(errors, f"{path.name} unused keys: {unused}")
    keysets = [set(load_json(path, errors)) for path in files]
    for path, keys in zip(files[1:], keysets[1:]):
        if keys != keysets[0]:
            fail(errors, f"{path.name} does not match {files[0].name}")


def check_commands(manifest: dict, errors: list[str]) -> None:
    contributes = manifest.get("contributes", {})
    plugin_id = manifest.get("id", "")
    commands = contributes.get("commands", [])
    ids: set[str] = set()
    for command in commands:
        local_id = command.get("id")
        if not isinstance(local_id, str):
            continue
        if local_id in ids:
            fail(errors, f"duplicate command id: {local_id}")
        ids.add(f"{plugin_id}.{local_id}")

    for kind in ("menus", "buttons"):
        for entry in contributes.get(kind, []):
            target = entry.get("command")
            if target not in ids:
                fail(errors, f"{kind} references unknown command: {target}")

    for button in contributes.get("buttons", []):
        icon = button.get("icon", "")
        if icon.startswith("icons/"):
            if not (PLUGIN_DIR / icon).is_file():
                fail(errors, f"button references missing icon: {icon}")
        elif not BUILTIN_ICON.match(icon):
            fail(errors, f"button icon is neither a file nor a winc: icon: {icon}")

    for binding in contributes.get("keybindings", []):
        target = binding.get("command")
        if target is not None and target not in ids:
            fail(errors, f"keybinding references unknown command: {target}")


def check_requires(manifest: dict, errors: list[str]) -> None:
    commands = manifest.get("contributes", {}).get("commands", [])
    ids = {command.get("id") for command in commands if isinstance(command.get("id"), str)}
    groups = [("requires", manifest.get("requires", []))]
    for command in commands:
        groups.append((f"command {command.get('id')}", command.get("requires", [])))
    for where, entries in groups:
        for entry in entries:
            install = entry.get("install")
            if install is not None and install not in ids:
                fail(errors, f"{where} references unknown install command: {install}")


def check_settings(manifest: dict, errors: list[str]) -> None:
    declared = {
        setting.get("key") for setting in manifest.get("contributes", {}).get("settings", [])
    }
    for key in SETTING_REFERENCE.findall(json.dumps(manifest)):
        if key not in declared:
            fail(errors, f"unknown setting reference: {key}")


def check_problem_patterns(manifest: dict, errors: list[str]) -> None:
    patterns = manifest.get("problemPatterns", {})
    if not isinstance(patterns, dict):
        return
    for name, entries in patterns.items():
        if not isinstance(entries, list):
            entries = [entries]
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                fail(errors, f"problem pattern {name}[{index}] is not an object")
                continue
            regexp = entry.get("regexp")
            if not isinstance(regexp, str):
                fail(errors, f"problem pattern {name}[{index}] has no regexp")
                continue
            try:
                compiled = re.compile(regexp)
            except re.error as error:
                fail(errors, f"problem pattern {name}[{index}] does not compile: {error}")
                continue
            for field in (
                "file",
                "line",
                "column",
                "endLine",
                "endColumn",
                "severity",
                "message",
                "code",
            ):
                group = entry.get(field)
                if group is None:
                    continue
                if not isinstance(group, int) or group < 1 or group > compiled.groups:
                    fail(
                        errors,
                        f"problem pattern {name}[{index}] {field} group {group} "
                        f"is not within 1..{compiled.groups}",
                    )


def check_metadata(manifest: dict, errors: list[str]) -> None:
    if manifest.get("$schema") != EXPECTED_SCHEMA:
        fail(errors, f"$schema must be {EXPECTED_SCHEMA}")

    plugin_id = manifest.get("id")
    readme = (PLUGIN_DIR / "README.md").read_text(encoding="utf-8")
    if plugin_id and f"`{plugin_id}`" not in readme:
        fail(errors, f"plugins/clice/README.md does not mention plugin id `{plugin_id}`")
    if not (PLUGIN_DIR / "LICENSE").read_text(encoding="utf-8").strip():
        fail(errors, "plugins/clice/LICENSE is empty")

    version = manifest.get("version")
    changelog = (PLUGIN_DIR / "CHANGELOG.md").read_text(encoding="utf-8")
    if version and version not in changelog:
        fail(errors, f"CHANGELOG.md does not mention version {version}")

    support = load_json(ROOT / "clice-version.json", errors)
    if support.get("channel") not in {"stable", "nightly"}:
        fail(errors, "clice-version.json channel must be stable or nightly")
    if not isinstance(support.get("version"), str) or not support.get("version", "").startswith(
        "v"
    ):
        fail(errors, "clice-version.json version must start with v")


def main() -> int:
    errors: list[str] = []
    manifest = load_json(PLUGIN_DIR / "plugin.json", errors)
    if manifest:
        check_schema(manifest, errors)
        check_locales(manifest, errors)
        check_commands(manifest, errors)
        check_requires(manifest, errors)
        check_settings(manifest, errors)
        check_problem_patterns(manifest, errors)
        check_metadata(manifest, errors)
    if errors:
        print(f"Validation failed with {len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print("OK: clice plugin is valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
