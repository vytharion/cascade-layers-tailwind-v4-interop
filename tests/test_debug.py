"""Tests pinning step 5: diagnosing cascade-layer pitfalls.

The pitfalls catalogued here are all things a browser would resolve
silently in the user's favour OR in the user's face, with no obvious
hint of which it was. The diagnosis helpers turn each silent verdict
into something a reader can `print(...)` and reason about without
opening DevTools.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cascade_layers import (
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
    selector_layers,
)

STYLES_DIR = Path(__file__).resolve().parents[1] / "styles"
PITFALLS_CSS_PATH = STYLES_DIR / "04-debug-pitfalls.css"


@pytest.fixture(scope="module")
def pitfalls_css() -> str:
    return PITFALLS_CSS_PATH.read_text(encoding="utf-8")


def test_find_unlayered_selectors_flags_stray_top_level_rule(pitfalls_css: str) -> None:
    assert find_unlayered_selectors(pitfalls_css) == [".cta-banner"]


def test_unlayered_detector_ignores_rules_inside_layer_blocks(pitfalls_css: str) -> None:
    layered_only = ".cta-banner { color: red; }"
    wrapped = (
        "@layer utilities;\n"
        "@layer utilities { .wrapped { color: red; } }\n"
    )
    assert find_unlayered_selectors(layered_only) == [".cta-banner"]
    assert find_unlayered_selectors(wrapped) == []


def test_find_anonymous_layers_returns_the_unaddressable_block(pitfalls_css: str) -> None:
    anonymous = find_anonymous_layers(pitfalls_css)
    assert anonymous == [AnonymousLayer((".anonymous-only",))]


def test_find_anonymous_layers_is_empty_when_every_layer_block_is_named() -> None:
    css = """
    @layer base, utilities;
    @layer base { body { margin: 0; } }
    @layer utilities { .x { color: red; } }
    """
    assert find_anonymous_layers(css) == []


def test_find_import_layer_shadows_reports_undeclared_layer_targets(pitfalls_css: str) -> None:
    shadows = find_import_layer_shadows(pitfalls_css)
    assert len(shadows) == 1
    shadow = shadows[0]
    assert shadow.layer_name == "legacy"
    assert "legacy" not in shadow.declared_layers
    # The seven-band manifest is the SOURCE of the declared list, so the last
    # entry is the band the import will outrank.
    assert shadow.declared_layers[-1] == "overrides"


def test_find_import_layer_shadows_skips_declared_layer_targets() -> None:
    css = """
    @layer base, utilities;
    @import url("util-pack.css") layer(utilities);
    """
    assert find_import_layer_shadows(css) == []


def test_find_import_layer_shadows_handles_quoted_url_form() -> None:
    css = """
    @layer base, utilities;
    @import "vendor.css" layer(third-party);
    """
    assert find_import_layer_shadows(css) == [
        ImportLayerShadow("third-party", ("base", "utilities"))
    ]


def test_diagnose_selector_reports_unlayered_shadow_for_contested_selector(
    pitfalls_css: str,
) -> None:
    diagnosis = diagnose_selector(pitfalls_css, ".cta-banner")
    assert diagnosis.winning_band == UNLAYERED_BAND
    assert diagnosis.layer_chain == ["utilities", "overrides"]
    assert diagnosis.unlayered_shadow is True
    assert any("unlayered declaration" in pitfall for pitfall in diagnosis.pitfalls)


def test_diagnose_selector_lists_pitfalls_in_a_stable_order(pitfalls_css: str) -> None:
    diagnosis = diagnose_selector(pitfalls_css, ".cta-banner")
    # The pitfall ordering matters for the article narrative: unlayered shadow
    # first (it's the one explaining the verdict), import shadow second.
    pitfall_summary = [pitfall.split(" ")[0] for pitfall in diagnosis.pitfalls]
    assert pitfall_summary[0].startswith("`.cta-banner`")
    assert any("`@import" in pitfall for pitfall in diagnosis.pitfalls)


def test_diagnose_selector_handles_anonymous_only_selector(pitfalls_css: str) -> None:
    diagnosis = diagnose_selector(pitfalls_css, ".anonymous-only")
    assert diagnosis.winning_band is None
    assert diagnosis.layer_chain == []
    assert diagnosis.unlayered_shadow is False
    assert any("anonymous" in pitfall for pitfall in diagnosis.pitfalls)


def test_diagnose_selector_returns_none_winner_for_unknown_selector(pitfalls_css: str) -> None:
    diagnosis = diagnose_selector(pitfalls_css, ".never-declared")
    assert diagnosis.winning_band is None
    assert diagnosis.layer_chain == []
    assert diagnosis.unlayered_shadow is False
    # The file-level pitfalls (the legacy import shadow) should still be
    # surfaced — they explain why ANY selector in this file might misbehave.
    assert any("`@import" in pitfall for pitfall in diagnosis.pitfalls)


def test_diagnose_selector_on_clean_layered_file_picks_top_band() -> None:
    css = """
    @layer base, utilities, overrides;
    @layer utilities { .x { color: red; } }
    @layer overrides { .x { color: blue; } }
    """
    diagnosis = diagnose_selector(css, ".x")
    assert diagnosis.winning_band == "overrides"
    assert diagnosis.layer_chain == ["utilities", "overrides"]
    assert diagnosis.unlayered_shadow is False
    assert diagnosis.pitfalls == []


def test_render_diagnosis_produces_a_human_readable_summary(pitfalls_css: str) -> None:
    diagnosis = diagnose_selector(pitfalls_css, ".cta-banner")
    rendered = render_diagnosis(diagnosis)
    assert "selector: .cta-banner" in rendered
    assert f"winning band: {UNLAYERED_BAND}" in rendered
    assert "layer chain: utilities -> overrides" in rendered
    assert "unlayered shadow: yes" in rendered
    assert "pitfalls:" in rendered


def test_render_diagnosis_shows_no_pitfalls_marker_when_clean() -> None:
    css = """
    @layer base, utilities;
    @layer utilities { .x { color: red; } }
    """
    diagnosis = diagnose_selector(css, ".x")
    rendered = render_diagnosis(diagnosis)
    assert "pitfalls: none" in rendered
    assert "winning band: utilities" in rendered


def test_anonymous_band_sentinel_is_distinct_from_unlayered() -> None:
    # The two sentinel strings exist precisely so the article can show
    # `if winning_band == UNLAYERED_BAND:` and `... == ANONYMOUS_BAND:`
    # branches without anyone confusing them.
    assert UNLAYERED_BAND != ANONYMOUS_BAND


def test_selector_layers_does_not_see_unlayered_selectors(pitfalls_css: str) -> None:
    # The seven-band cascade has `.cta-banner` declared in `utilities` and
    # `overrides`, but the bare top-level `.cta-banner { ... }` rule is
    # NOT a layer — selector_layers (a parser helper) must therefore
    # report only the two layered hits.
    assert selector_layers(pitfalls_css, ".cta-banner") == ["utilities", "overrides"]


def test_diagnose_selector_on_anonymous_block_flags_only_the_anonymous_pitfall() -> None:
    css = """
    @layer base, utilities;
    @layer { .only-here { color: red; } }
    @layer utilities { .other { color: blue; } }
    """
    diagnosis = diagnose_selector(css, ".only-here")
    assert diagnosis.winning_band is None
    assert diagnosis.layer_chain == []
    assert diagnosis.unlayered_shadow is False
    assert len(diagnosis.pitfalls) == 1
    assert "anonymous" in diagnosis.pitfalls[0]


def test_unlayered_detector_does_not_count_at_rules_as_selectors() -> None:
    # A reader might paste `@media` queries at the top level — those are
    # at-rules, not selectors, and must not be misreported as "unlayered
    # selectors". The selector extractor already filters them by shape.
    css = """
    @layer utilities;
    @media (min-width: 640px) {
        @layer utilities { .lg-only { display: block; } }
    }
    """
    assert find_unlayered_selectors(css) == []


def test_pitfall_diagnosis_is_immutable_dataclass_safe(pitfalls_css: str) -> None:
    diagnosis = diagnose_selector(pitfalls_css, ".cta-banner")
    assert isinstance(diagnosis, SelectorDiagnosis)
    # Mutating the returned chain must not mutate a re-fetched diagnosis,
    # because each call should rebuild from the source CSS.
    diagnosis.layer_chain.append("ghost-band")
    fresh = diagnose_selector(pitfalls_css, ".cta-banner")
    assert "ghost-band" not in fresh.layer_chain
