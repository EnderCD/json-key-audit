"""Find duplicate object keys and non-finite constants in JSON files."""

import argparse
import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

_MAX_BYTES = 16 * 1024 * 1024


@dataclass(frozen=True)
class JsonObject:
    pairs: list[tuple[str, object]]


@dataclass(frozen=True)
class NonFinite:
    token: str


@dataclass(frozen=True)
class Finding:
    pointer: str
    message: str


def _location(parent: str, key: str) -> str:
    return parent + "/" + key.replace("~", "~0").replace("/", "~1")


def audit(text: str) -> list[Finding]:
    """Parse JSON while retaining repeated members and invalid constants."""
    root = json.loads(
        text,
        object_pairs_hook=JsonObject,
        parse_constant=NonFinite,
        # The audit never computes on numbers. Keep their original tokens
        # instead of imposing float rounding, overflow or integer size limits.
        parse_int=str,
        parse_float=str,
    )
    findings: list[Finding] = []
    branches = [iter(((root, ""),))]
    while branches:
        node = next(branches[-1], None)
        if node is None:
            branches.pop()
            continue
        value, pointer = node
        if isinstance(value, JsonObject):
            branches.append(_members(value, pointer, findings))
        elif isinstance(value, list):
            branches.append(_items(value, pointer))
        elif isinstance(value, NonFinite):
            findings.append(Finding(pointer, f"non-finite constant {value.token} is not valid JSON"))
    return findings


def _members(
    value: JsonObject, pointer: str, findings: list[Finding]
) -> Iterator[tuple[object, str]]:
    occurrences: dict[str, int] = {}
    for key, item in value.pairs:
        target = _location(pointer, key)
        occurrences[key] = count = occurrences.get(key, 0) + 1
        if count > 1:
            findings.append(Finding(target, f"duplicate key (occurrence {count})"))
        yield item, target


def _items(value: list[object], pointer: str) -> Iterator[tuple[object, str]]:
    for index, item in enumerate(value):
        yield item, f"{pointer}/{index}"


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help="UTF-8 JSON files to check")
    args = parser.parse_args(argv)
    status = 0
    for path in args.paths:
        label = _quote(path.as_posix())
        try:
            with path.open("rb") as stream:
                data = stream.read(_MAX_BYTES + 1)
            if len(data) > _MAX_BYTES:
                print(f"{label}: error: input exceeds the {_MAX_BYTES}-byte limit", file=sys.stderr)
                status = 2
                continue
            findings = audit(data.decode("utf-8-sig"))
        except RecursionError:
            print(f"{label}: error: JSON nesting is too deep", file=sys.stderr)
            status = 2
            continue
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            print(f"{label}: error: {error}", file=sys.stderr)
            status = 2
            continue
        if findings:
            for item in findings:
                print(f"{label}: {_quote(item.pointer)}: {item.message}", file=sys.stderr)
            status = max(status, 1)
        else:
            print(f"{label}: OK")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
