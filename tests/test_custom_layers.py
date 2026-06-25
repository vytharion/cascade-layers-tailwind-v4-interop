"""Tests pinning step 3: custom layers interleaved with Tailwind defaults."""

from __future__ import annotations

from pathlib import Path

import pytest

from cascade_layers import (
    TAILWIND_V4_DEFAULT_LAYERS,
    LayerDeclaration,
    compare_layer_priority,
    custom_layers,
    layer_priority,
    parse_layer_declarations,
    parse_layer_rules,
    resolve_cascade_order,
)

STYLES_DIR = Path(__file__).resolve().parents[1] / "styles"
CUSTOM_CSS_PATH = STYLES_DIR / "02-custom-layers.css"

EXPECTED_ORDER: tuple[str, ...] = (
    "theme",
    "base",
    "vendor",
    "components",
    "app",
    "utilities",
    "overrides",
)


@pytest.fixture(scope="module")
def custom_css() -> str:
    return CUSTOM_CSS_PATH.read_text(encoding="utf-8")


def test_step3_declares_the_interleaved_layer_order(custom_css: str) -> None:
    assert parse_layer_declarations(custom_css) == [LayerDeclaration(EXPECTED_ORDER)]


def test_step3_cascade_order_matches_declaration_order(custom_css: str) -> None:
    assert resolve_cascade_order(custom_css) == list(EXPECTED_ORDER)


def test_tailwind_defaults_keep_their_relative_order_when_interleaved(
    custom_css: str,
) -> None:
    order = resolve_cascade_order(custom_css)
    default_positions = [order.index(name) for name in TAILWIND_V4_DEFAULT_LAYERS]
    assert default_positions == sorted(default_positions), (
        "interleaving custom layers must never reshuffle Tailwind's own "
        "theme -> base -> components -> utilities priority chain"
    )


def test_layer_declaration_still_precedes_tailwind_import(custom_css: str) -> None:
    declaration_index = custom_css.index("@layer theme")
    import_index = custom_css.index('@import "tailwindcss"')
    assert declaration_index < import_index


def test_layer_priority_indexes_named_layer(custom_css: str) -> None:
    assert layer_priority(custom_css, "theme") == 0
    assert layer_priority(custom_css, "vendor") == 2
    assert layer_priority(custom_css, "app") == 4
    assert layer_priority(custom_css, "overrides") == 6


def test_layer_priority_returns_none_for_undeclared_layer(custom_css: str) -> None:
    assert layer_priority(custom_css, "nope") is None


def test_app_layer_outranks_tailwinds_components(custom_css: str) -> None:
    assert compare_layer_priority(custom_css, "components", "app") == -1
    assert compare_layer_priority(custom_css, "app", "components") == 1


def test_vendor_layer_sits_below_user_components(custom_css: str) -> None:
    assert compare_layer_priority(custom_css, "vendor", "components") == -1


def test_overrides_layer_beats_every_other_layer(custom_css: str) -> None:
    order = resolve_cascade_order(custom_css)
    for name in order:
        if name == "overrides":
            continue
        assert compare_layer_priority(custom_css, name, "overrides") == -1


def test_compare_layer_priority_returns_zero_for_same_layer(custom_css: str) -> None:
    assert compare_layer_priority(custom_css, "vendor", "vendor") == 0


def test_compare_layer_priority_raises_on_missing_layer(custom_css: str) -> None:
    with pytest.raises(KeyError):
        compare_layer_priority(custom_css, "vendor", "ghost")
    with pytest.raises(KeyError):
        compare_layer_priority(custom_css, "ghost", "vendor")


def test_custom_layers_excludes_tailwind_defaults(custom_css: str) -> None:
    assert custom_layers(custom_css) == ["vendor", "app", "overrides"]


def test_custom_layers_respects_custom_defaults_argument(custom_css: str) -> None:
    # Treating `vendor` as a default should drop it from the custom list.
    assert custom_layers(
        custom_css,
        defaults=TAILWIND_V4_DEFAULT_LAYERS + ("vendor",),
    ) == ["app", "overrides"]


def test_every_custom_layer_has_a_rule_block(custom_css: str) -> None:
    block_layers = {rule.name for rule in parse_layer_rules(custom_css)}
    for name in custom_layers(custom_css):
        assert name in block_layers, (
            f"custom layer {name!r} is declared in the @layer statement but "
            "never receives a rule block — readers would expect to see it"
        )


def test_user_authored_selectors_land_in_their_named_layer(custom_css: str) -> None:
    rules_by_name = {rule.name: rule for rule in parse_layer_rules(custom_css)}
    assert ".prose pre" in rules_by_name["vendor"].selectors
    assert ".card-title" in rules_by_name["app"].selectors
    assert ".card-meta" in rules_by_name["app"].selectors
    assert ".force-black" in rules_by_name["overrides"].selectors
