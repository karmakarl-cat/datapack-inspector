"""Check Java Edition 1.21.11 data pack directories before copying them into a world."""

import argparse
import json
import os
from pathlib import Path
import re
import sys


NAMESPACE = re.compile(r"[a-z0-9_.-]+")
RESOURCE = re.compile(r"[a-z0-9_.-]+:[a-z0-9_.-]+(?:/[a-z0-9_.-]+)*")
PATH_PART = re.compile(r"[a-z0-9_.-]+")
RENAMED = {"functions", "advancements", "loot_tables", "predicates", "recipes", "item_modifiers", "structures"}
MAX_JSON_BYTES = 2 * 1024 * 1024
TARGET = (94, 1)


def pack_format(value: object) -> tuple[int, int]:
    if type(value) is int and value >= 0:
        return value, 0
    if isinstance(value, list) and 1 <= len(value) <= 2 and all(type(part) is int and part >= 0 for part in value):
        return value[0], value[1] if len(value) == 2 else 0
    raise ValueError("pack format must be a nonnegative integer or a version array")


def unique_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def read_json(path: Path) -> object:
    def invalid_constant(_value: str) -> object:
        raise ValueError("invalid JSON constant")

    with path.open("rb") as source:
        payload = source.read(MAX_JSON_BYTES + 1)
    if len(payload) > MAX_JSON_BYTES:
        raise ValueError("JSON file exceeds the 2 MiB limit")
    return json.loads(payload.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=invalid_constant)


def inspect_pack(root: Path) -> list[str]:
    issues = []
    data = root / "data"
    metadata = root / "pack.mcmeta"
    if root.is_symlink() or root.is_junction() or not root.is_dir():
        return ["Specify an unpacked data pack directory."]
    try:
        if metadata.is_symlink() or not metadata.is_file():
            raise ValueError("missing regular file")
        document = read_json(metadata)
        if not isinstance(document, dict) or not isinstance(document.get("pack"), dict):
            raise ValueError("expected a pack object")
        pack = document["pack"]
        if not isinstance(pack.get("description"), (str, list, dict)):
            raise ValueError("missing text component description")
        minimum = pack_format(pack.get("min_format"))
        maximum = pack_format(pack.get("max_format"))
        if not minimum <= TARGET <= maximum:
            raise ValueError("format range must contain 94.1")
    except (OSError, ValueError, RecursionError):
        issues.append("pack.mcmeta: invalid metadata or format range does not include 94.1")
    if data.is_symlink() or data.is_junction() or not data.is_dir():
        return [*issues, "data/: missing regular data directory"]

    functions = set()
    namespaces = set()
    tags = {}
    for folder, directories, filenames in os.walk(data, onerror=lambda _: issues.append("data/: a directory could not be read")):
        base = Path(folder)
        for name in sorted(directories):
            path = base / name
            parts = path.relative_to(data).parts
            if path.is_symlink() or path.is_junction():
                issues.append(f"{path.relative_to(root).as_posix()}: linked directories are unsupported")
                directories.remove(name)
            elif not PATH_PART.fullmatch(name):
                issues.append(f"{path.relative_to(root).as_posix()}: invalid resource path")
                directories.remove(name)
            elif len(parts) == 1 and NAMESPACE.fullmatch(name):
                namespaces.add(name)
            elif (len(parts) == 2 and name in RENAMED) or (len(parts) == 3 and parts[1] == "tags" and name in RENAMED):
                issues.append(f"{path.relative_to(root).as_posix()}: use the singular directory name")
                directories.remove(name)
        for name in sorted(filenames):
            path = base / name
            label = path.relative_to(root).as_posix()
            parts = path.relative_to(data).parts
            if path.is_symlink() or not path.is_file() or not PATH_PART.fullmatch(name) or len(parts) < 3:
                issues.append(f"{label}: invalid file location or name")
                continue
            if parts[1] == "function" and path.suffix == ".mcfunction":
                functions.add(parts[0] + ":" + "/".join(parts[2:])[:-11])
            if path.suffix == ".json":
                try:
                    document = read_json(path)
                except (OSError, ValueError, RecursionError):
                    issues.append(f"{label}: invalid JSON")
                    continue
                if parts[1:3] == ("tags", "function"):
                    tag = parts[0] + ":" + "/".join(parts[3:])[:-5]
                    tags[tag] = (label, document)
    for label, document in tags.values():
        values = document.get("values") if isinstance(document, dict) else None
        if not isinstance(values, list):
            issues.append(f"{label}: function tag needs a values array")
            continue
        for item in values:
            target = item.get("id") if isinstance(item, dict) else item
            required = item.get("required", True) if isinstance(item, dict) else True
            if not isinstance(target, str) or type(required) is not bool:
                issues.append(f"{label}: malformed tag entry")
                continue
            is_tag = target.startswith("#")
            resource = target[1:] if is_tag else target
            if not RESOURCE.fullmatch(resource) or any(part in {".", ".."} for part in resource.split(":", 1)[1].split("/")):
                issues.append(f"{label}: invalid resource identifier")
            elif required and resource.split(":", 1)[0] in namespaces and resource not in (tags if is_tag else functions):
                issues.append(f"{label}: missing local {'tag' if is_tag else 'function'} {resource}")
    return sorted(set(issues))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    args = parser.parse_args()
    issues = inspect_pack(args.pack)
    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1
    print("Data pack structure looks valid for Java Edition 1.21.11.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
