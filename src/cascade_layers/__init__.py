"""Utilities for reasoning about CSS cascade-layer ordering.

The cascade-layer model in CSS introduces a deterministic priority axis
that sits *above* selector specificity. A reader who understands the
declaration order can predict which rule wins without inspecting every
selector — that invariant is what later steps will lean on when Tailwind
v4 plugs its own base/components/utilities layers into the same stack.
"""

from __future__ import annotations

from .parser import (
    TAILWIND_V4_DEFAULT_LAYERS,
    LayerDeclaration,
    LayerRule,
    compare_layer_priority,
    custom_layers,
    find_selector_conflicts,
    layer_priority,
    parse_layer_declarations,
    parse_layer_rules,
    resolve_cascade_order,
    selector_layers,
    winning_layer,
)

__all__ = [
    "TAILWIND_V4_DEFAULT_LAYERS",
    "LayerDeclaration",
    "LayerRule",
    "compare_layer_priority",
    "custom_layers",
    "find_selector_conflicts",
    "layer_priority",
    "parse_layer_declarations",
    "parse_layer_rules",
    "resolve_cascade_order",
    "selector_layers",
    "winning_layer",
]
