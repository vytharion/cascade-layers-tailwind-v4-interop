"""Tiny CSS @layer parser used to demonstrate cascade-layer ordering.

This is intentionally minimal — it covers the two `@layer` shapes that
matter for the article's narrative:

1. A bare declaration like `@layer reset, base, components, utilities;`
   which fixes layer priority without attaching any rules.
2. A block form like `@layer components { .btn { ... } }` which assigns
   rules to a named layer.

A real CSS engine (browser, PostCSS, Lightning CSS) does much more, but
the article only needs to verify ordering invariants — a couple of
regex passes over a stripped source string is enough.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_DECLARATION_RE = re.compile(r"@layer\s+([A-Za-z0-9_,\s.-]+);")
_BLOCK_HEAD_RE = re.compile(r"@layer\s+([A-Za-z0-9_.-]+)\s*\{")

TAILWIND_V4_DEFAULT_LAYERS: tuple[str, ...] = ("theme", "base", "components", "utilities")
"""The four cascade layers Tailwind v4 registers via its own `@import "tailwindcss"`.

Step 3 of the tutorial slots additional layers around these defaults; the
constant is exported so reader code can ask "which of my layers are mine
versus inherited from the framework?" without re-hardcoding the list.
"""


@dataclass(frozen=True)
class LayerDeclaration:
    """A bare `@layer a, b, c;` statement: names + their declared order."""

    names: tuple[str, ...]


@dataclass
class LayerRule:
    """A `@layer name { ... }` block: the layer name plus its rule body."""

    name: str
    body: str = ""
    selectors: list[str] = field(default_factory=list)


def _strip_comments(css: str) -> str:
    return _COMMENT_RE.sub("", css)


def parse_layer_declarations(css: str) -> list[LayerDeclaration]:
    """Return every bare `@layer a, b, c;` declaration in source order."""

    cleaned = _strip_comments(css)
    matches = _DECLARATION_RE.findall(cleaned)
    return [
        LayerDeclaration(tuple(name.strip() for name in raw.split(",") if name.strip()))
        for raw in matches
    ]


def parse_layer_rules(css: str) -> list[LayerRule]:
    """Return every `@layer name { ... }` block in source order."""

    cleaned = _strip_comments(css)
    rules: list[LayerRule] = []
    for match in _BLOCK_HEAD_RE.finditer(cleaned):
        name = match.group(1).strip()
        body = _extract_balanced_block(cleaned, match.end() - 1)
        if body is None:
            continue
        selectors = _extract_top_level_selectors(body)
        rules.append(LayerRule(name=name, body=body, selectors=selectors))
    return rules


def resolve_cascade_order(css: str) -> list[str]:
    """Resolve the effective cascade order of named layers.

    Bare declarations fix priority once; subsequent block-form mentions
    only attach rules — they do NOT reorder. We honour the first bare
    declaration we see, then append any block-only layers in the order
    the engine would discover them.
    """

    order: list[str] = []
    seen: set[str] = set()
    for declaration in parse_layer_declarations(css):
        for name in declaration.names:
            if name not in seen:
                order.append(name)
                seen.add(name)
    for rule in parse_layer_rules(css):
        if rule.name not in seen:
            order.append(rule.name)
            seen.add(rule.name)
    return order


def layer_priority(css: str, name: str) -> int | None:
    """Return the cascade-priority index of `name` in `css`, or None if absent.

    A higher index wins against a lower index. The index is the position
    the layer occupies in the resolved cascade order, so step 3 readers
    can ask "where exactly does my `overrides` layer land?" without
    eyeballing the `@layer` statement themselves.
    """

    order = resolve_cascade_order(css)
    if name not in order:
        return None
    return order.index(name)


def compare_layer_priority(css: str, a: str, b: str) -> int:
    """Compare two layers by cascade priority.

    Returns -1 if `a` has lower priority than `b` (i.e. `b` wins when both
    target the same selector), +1 if `a` has higher priority, and 0 if
    they share priority. Raises `KeyError` if either layer is absent —
    silently treating "missing" as "equal priority" would hide the kind
    of typo step 3 specifically warns against.
    """

    order = resolve_cascade_order(css)
    if a not in order:
        raise KeyError(a)
    if b not in order:
        raise KeyError(b)
    index_a = order.index(a)
    index_b = order.index(b)
    if index_a < index_b:
        return -1
    if index_a > index_b:
        return 1
    return 0


def custom_layers(
    css: str,
    defaults: tuple[str, ...] = TAILWIND_V4_DEFAULT_LAYERS,
) -> list[str]:
    """Return the cascade layers in `css` that are NOT part of `defaults`.

    Useful for the step 3 narrative: "tell me which layers I added on top
    of Tailwind's built-ins, in their cascade order".
    """

    return [name for name in resolve_cascade_order(css) if name not in defaults]


def selector_layers(css: str, selector: str) -> list[str]:
    """Return every cascade layer that owns `selector`, sorted in cascade order.

    The list is de-duplicated by layer name — a selector that appears
    twice inside the same `@layer overrides { ... }` block (or across
    multiple `@layer overrides { ... }` blocks) still counts as one
    layer-hit. Layers that do not contain the selector are omitted.
    """

    order = resolve_cascade_order(css)
    hits: list[str] = []
    for rule in parse_layer_rules(css):
        if selector in rule.selectors and rule.name not in hits:
            hits.append(rule.name)
    return sorted(hits, key=order.index)


def winning_layer(css: str, selector: str) -> str | None:
    """Return the highest-priority cascade layer that contains `selector`.

    A return value of `None` means the selector is not declared inside
    any `@layer { ... }` block. Layer priority always beats selector
    specificity in CSS — so the answer here is exactly the rule a
    browser would apply, regardless of how complex the losing layer's
    selectors happen to be.
    """

    hits = selector_layers(css, selector)
    if not hits:
        return None
    return hits[-1]


def find_selector_conflicts(css: str) -> dict[str, list[str]]:
    """Return selectors that appear in more than one cascade layer.

    The mapping is `{selector: [layer_names_in_cascade_order]}`. Only
    selectors with two or more *distinct* owning layers are included —
    duplicates inside the same layer are not conflicts, they are the
    last-wins behaviour CSS has always had.
    """

    order = resolve_cascade_order(css)
    owners: dict[str, list[str]] = {}
    for rule in parse_layer_rules(css):
        for selector in rule.selectors:
            existing = owners.setdefault(selector, [])
            if rule.name not in existing:
                existing.append(rule.name)
    conflicts: dict[str, list[str]] = {}
    for selector, layers in owners.items():
        if len(layers) > 1:
            conflicts[selector] = sorted(layers, key=order.index)
    return conflicts


def _extract_balanced_block(source: str, open_index: int) -> str | None:
    if open_index >= len(source) or source[open_index] != "{":
        return None
    depth = 0
    for index in range(open_index, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[open_index + 1 : index]
    return None


def _extract_top_level_selectors(body: str) -> list[str]:
    selectors: list[str] = []
    depth = 0
    buffer: list[str] = []
    index = 0
    while index < len(body):
        char = body[index]
        if char == "{" and depth == 0:
            raw = "".join(buffer).strip()
            if raw:
                selectors.extend(part.strip() for part in raw.split(",") if part.strip())
            buffer.clear()
            depth += 1
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                buffer.clear()
        elif depth == 0:
            buffer.append(char)
        index += 1
    return selectors
