"""Command-line helper for inspecting the cascade-layer skeleton of a CSS file.

The article uses this as the "tiny build script" promised by step 2:
point it at either the hand-written `input.css` or the compiled Tailwind
output and it prints the resolved cascade order plus how many top-level
selectors each layer owns. That lets a reader confirm, without opening
the browser, that the layer ordering they declared survives the
Tailwind compile pass intact.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .parser import parse_layer_rules, resolve_cascade_order


def render_report(css: str) -> str:
    """Return a human-readable summary of the layer order found in `css`."""

    order = resolve_cascade_order(css)
    selector_counts = {rule.name: len(rule.selectors) for rule in parse_layer_rules(css)}
    lines = ["cascade order:"]
    for index, name in enumerate(order):
        count = selector_counts.get(name, 0)
        plural = "" if count == 1 else "s"
        lines.append(f"  {index}: {name} ({count} selector{plural})")
    return "\n".join(lines)


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect the cascade-layer skeleton of a CSS file.",
    )
    parser.add_argument("path", type=Path, help="Path to the CSS file to inspect.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    if not args.path.is_file():
        print(f"error: {args.path} is not a file", file=sys.stderr)
        return 1
    css = args.path.read_text(encoding="utf-8")
    print(render_report(css))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
