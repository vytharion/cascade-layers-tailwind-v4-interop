"""Tests pinning the cascade-layer invariants we will rely on later."""

from __future__ import annotations

from pathlib import Path

import pytest

from cascade_layers import (
    LayerDeclaration,
    parse_layer_declarations,
    parse_layer_rules,
    resolve_cascade_order,
)

INTRO_CSS_PATH = Path(__file__).resolve().parents[1] / "styles" / "00-cascade-intro.css"


@pytest.fixture(scope="module")
def intro_css() -> str:
    return INTRO_CSS_PATH.read_text(encoding="utf-8")


def test_intro_declares_the_four_canonical_layers(intro_css: str) -> None:
    declarations = parse_layer_declarations(intro_css)
    assert declarations == [
        LayerDeclaration(("reset", "base", "components", "utilities"))
    ]


def test_cascade_order_matches_declaration_order(intro_css: str) -> None:
    assert resolve_cascade_order(intro_css) == [
        "reset",
        "base",
        "components",
        "utilities",
    ]


def test_every_declared_layer_has_a_rule_block(intro_css: str) -> None:
    declared = set(parse_layer_declarations(intro_css)[0].names)
    block_layers = {rule.name for rule in parse_layer_rules(intro_css)}
    assert declared <= block_layers, f"layers missing rule blocks: {declared - block_layers}"


def test_components_layer_owns_the_button_selector(intro_css: str) -> None:
    components = next(rule for rule in parse_layer_rules(intro_css) if rule.name == "components")
    assert ".btn" in components.selectors


def test_block_order_does_not_override_declaration_order(intro_css: str) -> None:
    block_order = [rule.name for rule in parse_layer_rules(intro_css)]
    cascade_order = resolve_cascade_order(intro_css)
    assert block_order == cascade_order, (
        "intro file happens to declare blocks in the same order as the @layer "
        "statement; if this ever drifts, update the article narrative too"
    )


def test_undeclared_block_layers_are_appended_after_declared_ones() -> None:
    css = """
    @layer reset, base;
    @layer base { body { margin: 0; } }
    @layer overrides { .danger { color: red; } }
    """
    assert resolve_cascade_order(css) == ["reset", "base", "overrides"]


def test_declaration_priority_is_independent_of_block_appearance_order() -> None:
    css = """
    @layer reset, base, utilities;
    @layer utilities { .text-red { color: red; } }
    @layer reset { * { box-sizing: border-box; } }
    @layer base { body { font-family: sans-serif; } }
    """
    assert resolve_cascade_order(css) == ["reset", "base", "utilities"]


def test_comments_do_not_confuse_the_parser() -> None:
    css = """
    /* @layer fake, decoy; */
    @layer real-reset, real-base;
    @layer real-base { /* nested @layer none; */ body { margin: 0; } }
    """
    assert resolve_cascade_order(css) == ["real-reset", "real-base"]
