"""Utilities for reasoning about CSS cascade-layer ordering.

The cascade-layer model in CSS introduces a deterministic priority axis
that sits *above* selector specificity. A reader who understands the
declaration order can predict which rule wins without inspecting every
selector — that invariant is what later steps will lean on when Tailwind
v4 plugs its own base/components/utilities layers into the same stack.
"""

from __future__ import annotations

from .debug import (
    ANONYMOUS_BAND,
    UNLAYERED_BAND,
    AnonymousLayer,
    ImportLayerShadow,
    SelectorDiagnosis,
    diagnose_selector,
    find_anonymous_layers,
    find_import_layer_shadows,
    find_unlayered_selectors,
    render_diagnosis,
)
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
    "ANONYMOUS_BAND",
    "AnonymousLayer",
    "ImportLayerShadow",
    "LayerDeclaration",
    "LayerRule",
    "SelectorDiagnosis",
    "TAILWIND_V4_DEFAULT_LAYERS",
    "UNLAYERED_BAND",
    "compare_layer_priority",
    "custom_layers",
    "diagnose_selector",
    "find_anonymous_layers",
    "find_import_layer_shadows",
    "find_selector_conflicts",
    "find_unlayered_selectors",
    "layer_priority",
    "parse_layer_declarations",
    "parse_layer_rules",
    "render_diagnosis",
    "resolve_cascade_order",
    "selector_layers",
    "winning_layer",
]
