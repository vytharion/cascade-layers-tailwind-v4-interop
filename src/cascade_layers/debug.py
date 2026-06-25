"""Diagnose cascade-layer pitfalls without firing up a browser.

The four traps this module flags are the ones most likely to make a
team think Tailwind v4 has "broken" their `overrides` band:

* **Unlayered rules** — declarations sitting outside every `@layer { }`
  block sit ABOVE every named layer. A single stray rule at file top
  level silently outranks `overrides`.
* **Anonymous layers** — a `@layer { ... }` block with no name creates
  a layer that no later `@layer name { }` can address. The rules inside
  are reachable to the cascade but unreachable to the rest of the
  codebase.
* **`@import url(...) layer(name)` shadowing** — pulling a stylesheet
  into a layer name that was not listed in the bare `@layer` priority
  declaration appends that layer at the end of the cascade, which means
  it outranks every band the author thought was the top of the stack.
* **Selector contests inside the same band** — when two layers fight
  over a selector the cascade resolves it correctly, but the helper
  still lists the loser so the reader can see what was demoted.

Each detector is a pure function that takes the CSS text and returns
structured data, so the article can show real `print(...)` output as
the screenshot of record.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .parser import (
    _BLOCK_HEAD_RE,
    _COMMENT_RE,
    _extract_balanced_block,
    _extract_top_level_selectors,
    resolve_cascade_order,
    selector_layers,
)

UNLAYERED_BAND: str = "(unlayered)"
"""Sentinel name we use when reporting a rule that sits above every layer.

CSS itself has no name for the implicit "no layer" band; using a single
string everywhere keeps the diagnosis output greppable without sprinkling
`None` checks through the reader's code.
"""

ANONYMOUS_BAND: str = "(anonymous)"
"""Sentinel name for the unaddressable layer created by `@layer { ... }`."""

_ANON_BLOCK_HEAD_RE = re.compile(r"@layer\s*\{")
_IMPORT_LAYER_RE = re.compile(
    r"@import\s+(?:url\s*\([^)]*\)|\"[^\"]*\"|'[^']*')\s+layer\s*\(\s*([A-Za-z0-9_.-]+)\s*\)\s*;"
)


@dataclass(frozen=True)
class AnonymousLayer:
    """A `@layer { ... }` block with no name."""

    selectors: tuple[str, ...]


@dataclass(frozen=True)
class ImportLayerShadow:
    """An `@import url(...) layer(name);` whose `name` is not in the cascade declaration."""

    layer_name: str
    declared_layers: tuple[str, ...]


@dataclass
class SelectorDiagnosis:
    """Structured verdict for `diagnose_selector`."""

    selector: str
    winning_band: str | None
    layer_chain: list[str] = field(default_factory=list)
    unlayered_shadow: bool = False
    pitfalls: list[str] = field(default_factory=list)


def find_anonymous_layers(css: str) -> list[AnonymousLayer]:
    """Return every `@layer { ... }` block with no layer name."""

    cleaned = _COMMENT_RE.sub("", css)
    anonymous: list[AnonymousLayer] = []
    for match in _ANON_BLOCK_HEAD_RE.finditer(cleaned):
        body = _extract_balanced_block(cleaned, match.end() - 1)
        if body is None:
            continue
        selectors = _extract_top_level_selectors(body)
        anonymous.append(AnonymousLayer(tuple(selectors)))
    return anonymous


def find_unlayered_selectors(css: str) -> list[str]:
    """Return top-level selectors that sit outside every `@layer { ... }` block.

    Unlayered rules win against every named or anonymous layer. Their
    presence is almost always a mistake in a stylesheet that otherwise
    leans on the cascade-layer ordering — a "quick fix" pasted at the
    bottom of the file that nobody remembered to wrap.
    """

    stripped = _strip_layer_constructs(_COMMENT_RE.sub("", css))
    return [selector for selector in _extract_top_level_selectors(stripped)
            if not selector.startswith("@")]


def find_import_layer_shadows(css: str) -> list[ImportLayerShadow]:
    """Return `@import ... layer(name)` directives whose layer is not declared.

    Browsers append undeclared `layer(name)` imports to the end of the
    cascade order, so the imported rules outrank everything the author
    listed in their bare `@layer a, b, ...;` priority statement.
    """

    cleaned = _COMMENT_RE.sub("", css)
    declared = _declared_layer_names(cleaned)
    shadows: list[ImportLayerShadow] = []
    for match in _IMPORT_LAYER_RE.finditer(cleaned):
        layer_name = match.group(1).strip()
        if layer_name not in declared:
            shadows.append(ImportLayerShadow(layer_name, tuple(declared)))
    return shadows


def diagnose_selector(css: str, selector: str) -> SelectorDiagnosis:
    """Explain how `selector` resolves through the cascade.

    The returned record is the on-page debugging story for one selector:
    every band that owns the selector, the band that wins, and a list of
    pitfalls the parser noticed in the surrounding stylesheet. The
    pitfalls are global to the file but reported alongside the verdict
    because they often EXPLAIN why a layered band stopped winning.
    """

    layer_chain = selector_layers(css, selector)
    unlayered = find_unlayered_selectors(css)
    has_unlayered_hit = selector in unlayered
    winning_band = _resolve_winning_band(layer_chain, has_unlayered_hit)
    pitfalls = _collect_pitfalls(css, selector, has_unlayered_hit)
    return SelectorDiagnosis(
        selector=selector,
        winning_band=winning_band,
        layer_chain=layer_chain,
        unlayered_shadow=has_unlayered_hit and bool(layer_chain),
        pitfalls=pitfalls,
    )


def render_diagnosis(diagnosis: SelectorDiagnosis) -> str:
    """Render a `SelectorDiagnosis` as a multi-line, copy-pasteable report."""

    header = f"selector: {diagnosis.selector}"
    winner = f"  winning band: {diagnosis.winning_band or '(none — selector not found)'}"
    chain = "  layer chain: " + (
        " -> ".join(diagnosis.layer_chain) if diagnosis.layer_chain else "(none)"
    )
    shadow = f"  unlayered shadow: {'yes' if diagnosis.unlayered_shadow else 'no'}"
    if diagnosis.pitfalls:
        pitfall_lines = ["  pitfalls:"]
        pitfall_lines.extend(f"    - {item}" for item in diagnosis.pitfalls)
    else:
        pitfall_lines = ["  pitfalls: none"]
    return "\n".join([header, winner, chain, shadow, *pitfall_lines])


def _resolve_winning_band(layer_chain: list[str], has_unlayered_hit: bool) -> str | None:
    if has_unlayered_hit:
        return UNLAYERED_BAND
    if layer_chain:
        return layer_chain[-1]
    return None


def _collect_pitfalls(css: str, selector: str, has_unlayered_hit: bool) -> list[str]:
    pitfalls: list[str] = []
    if has_unlayered_hit:
        pitfalls.append(
            f"`{selector}` has an unlayered declaration that outranks every named layer"
        )
    anonymous_hits = [block for block in find_anonymous_layers(css) if selector in block.selectors]
    if anonymous_hits:
        pitfalls.append(
            f"`{selector}` is declared inside an anonymous `@layer {{ ... }}` block — "
            f"the rule is reachable to the cascade but unaddressable by name"
        )
    shadows = find_import_layer_shadows(css)
    for shadow in shadows:
        pitfalls.append(
            f"`@import ... layer({shadow.layer_name})` references an undeclared layer; "
            f"its rules will be appended after `{shadow.declared_layers[-1]}` "
            f"and outrank every declared band"
        )
    return pitfalls


def _strip_layer_constructs(css: str) -> str:
    """Remove every `@layer ...;` declaration, `@layer [name] { ... }` block, and `@import ...;`."""

    without_imports = re.sub(r"@import[^;]*;", "", css)
    without_declarations = re.sub(r"@layer\s+[A-Za-z0-9_,\s.-]+;", "", without_imports)
    return _strip_layer_blocks(without_declarations)


def _strip_layer_blocks(css: str) -> str:
    output = list(css)
    spans = _layer_block_spans(css)
    for start, end in spans:
        for index in range(start, end):
            output[index] = " "
    return "".join(output)


def _layer_block_spans(css: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    spans.extend(_collect_block_spans(css, _BLOCK_HEAD_RE))
    spans.extend(_collect_block_spans(css, _ANON_BLOCK_HEAD_RE))
    return spans


def _collect_block_spans(css: str, head_re: re.Pattern[str]) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for match in head_re.finditer(css):
        open_index = match.end() - 1
        body = _extract_balanced_block(css, open_index)
        if body is None:
            continue
        end_index = open_index + len(body) + 2
        spans.append((match.start(), end_index))
    return spans


def _declared_layer_names(css: str) -> list[str]:
    return resolve_cascade_order(css)
