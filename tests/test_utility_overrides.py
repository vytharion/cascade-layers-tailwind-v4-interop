"""Tests pinning step 4: overriding Tailwind utilities via the overrides layer."""

from __future__ import annotations

from pathlib import Path

import pytest

from cascade_layers import (
    compare_layer_priority,
    find_selector_conflicts,
    layer_priority,
    parse_layer_rules,
    resolve_cascade_order,
    selector_layers,
    winning_layer,
)

STYLES_DIR = Path(__file__).resolve().parents[1] / "styles"
OVERRIDES_CSS_PATH = STYLES_DIR / "03-utility-overrides.css"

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
def overrides_css() -> str:
    return OVERRIDES_CSS_PATH.read_text(encoding="utf-8")


def test_step4_reuses_the_step3_seven_layer_manifest(overrides_css: str) -> None:
    assert resolve_cascade_order(overrides_css) == list(EXPECTED_ORDER)


def test_overrides_layer_outranks_utilities_layer(overrides_css: str) -> None:
    assert compare_layer_priority(overrides_css, "utilities", "overrides") == -1
    assert compare_layer_priority(overrides_css, "overrides", "utilities") == 1


def test_same_selector_appears_in_utilities_and_overrides(overrides_css: str) -> None:
    assert selector_layers(overrides_css, ".text-red-500") == ["utilities", "overrides"]


def test_winning_layer_picks_overrides_for_a_conflicted_selector(overrides_css: str) -> None:
    assert winning_layer(overrides_css, ".text-red-500") == "overrides"


def test_winning_layer_is_none_for_an_unknown_selector(overrides_css: str) -> None:
    assert winning_layer(overrides_css, ".never-declared") is None


def test_winning_layer_returns_the_only_owning_band(overrides_css: str) -> None:
    # `.bg-blue-500` lives in `utilities`; the `overrides` rule for the
    # same visual target wraps it in `[data-theme="brand"]`, so the
    # top-level selector is *different* and `.bg-blue-500` itself only
    # appears in one band.
    assert winning_layer(overrides_css, ".bg-blue-500") == "utilities"


def test_find_selector_conflicts_reports_only_multi_layer_selectors(
    overrides_css: str,
) -> None:
    conflicts = find_selector_conflicts(overrides_css)
    assert conflicts == {".text-red-500": ["utilities", "overrides"]}


def test_high_specificity_utility_loses_to_low_specificity_override(
    overrides_css: str,
) -> None:
    # `.card.is-active .text-red-500` has higher specificity (0,3,0) than
    # the bare `.text-red-500` (0,1,0) that lives in `overrides`. In a
    # layer-free cascade the high-specificity utility would win; here the
    # `overrides` priority outranks `utilities`, so the bare rule still
    # wins for any element matching just `.text-red-500`.
    util_index = layer_priority(overrides_css, "utilities")
    override_index = layer_priority(overrides_css, "overrides")
    assert util_index is not None and override_index is not None
    assert override_index > util_index


def test_data_attribute_override_lives_in_the_overrides_band(overrides_css: str) -> None:
    rules = {rule.name: rule for rule in parse_layer_rules(overrides_css)}
    assert '[data-theme="brand"] .bg-blue-500' in rules["overrides"].selectors


def test_utilities_band_still_owns_its_descendant_chain(overrides_css: str) -> None:
    rules = {rule.name: rule for rule in parse_layer_rules(overrides_css)}
    assert ".card.is-active .text-red-500" in rules["utilities"].selectors


def test_selector_layers_dedupes_within_a_single_band() -> None:
    css = """
    @layer utilities, overrides;
    @layer overrides { .x { color: red; } }
    @layer overrides { .x { color: blue; } }
    """
    assert selector_layers(css, ".x") == ["overrides"]
    assert winning_layer(css, ".x") == "overrides"
    assert find_selector_conflicts(css) == {}


def test_find_selector_conflicts_orders_owners_by_cascade_priority() -> None:
    # Block-form `@layer` mentions appear in REVERSE order of priority.
    # The conflict list must still come back in cascade order, not block
    # order — otherwise readers cannot tell which band actually wins.
    css = """
    @layer utilities, overrides;
    @layer overrides { .y { color: red; } }
    @layer utilities { .y { color: blue; } }
    """
    assert find_selector_conflicts(css) == {".y": ["utilities", "overrides"]}
