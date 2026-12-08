"""Command line entry point: copyguard [options] FILE..."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import BUILTIN_PACKS, check_text, load_config


def _strings(value):
    """Yield every string inside a JSON value (so scripts stored as JSON are checked field by field)."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="copyguard",
        description="Lint social media copy (captions, video scripts, bios) for banned terms, "
                    "unhedged prices and AI-looking dashes. Exits 1 when anything is found.",
    )
    p.add_argument("files", nargs="+", type=Path, help="text, markdown or JSON files")
    p.add_argument("-p", "--pack", action="append", default=[],
                   help=f"built-in term pack, repeatable ({', '.join(sorted(BUILTIN_PACKS))})")
    p.add_argument("-w", "--wordlist", action="append", default=[], type=Path,
                   help="file with one banned term per line ('#' for comments), repeatable")
    p.add_argument("--allow-dashes", action="store_true", help="do not flag em/en dashes")
    p.add_argument("--price-hedge", metavar="WORD",
                   help="require prices to follow WORD, e.g. --price-hedge about")
    p.add_argument("--max-line-words", type=int, help="flag lines longer than N words")
    p.add_argument("--json", action="store_true", help="print findings as JSON")
    p.add_argument("--version", action="version", version=f"copyguard {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = load_config(args.pack, args.wordlist, check_dashes=not args.allow_dashes,
                          price_hedge=args.price_hedge, max_line_words=args.max_line_words)
    except (ValueError, OSError) as e:
        print(f"copyguard: {e}", file=sys.stderr)
        return 2
    findings = []
    for f in args.files:
        try:
            text = f.read_text(encoding="utf-8")
        except OSError as e:
            print(f"copyguard: {e}", file=sys.stderr)
            return 2
        if f.suffix.lower() == ".json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError as e:
                print(f"copyguard: {f}: invalid JSON: {e}", file=sys.stderr)
                return 2
            for i, s in enumerate(_strings(data)):
                findings += check_text(s, cfg, f"{f}#{i}")
        else:
            findings += check_text(text, cfg, str(f))
    if args.json:
        print(json.dumps([vars(x) for x in findings], ensure_ascii=False, indent=2))
    else:
        for x in findings:
            print(x)
        print(f"{len(findings)} finding(s) in {len(args.files)} file(s), {len(cfg.banned)} banned terms")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
