"""Tests pinning the Tailwind v4 input + compiled cascade-layer skeleton."""

from __future__ import annotations

from pathlib import Path

import pytest

from cascade_layers import (
    LayerDeclaration,
    parse_layer_declarations,
    parse_layer_rules,
    resolve_cascade_order,
)
from cascade_layers.inspect import main as inspect_main
from cascade_layers.inspect import render_report

STYLES_DIR = Path(__file__).resolve().parents[1] / "styles"
INPUT_CSS_PATH = STYLES_DIR / "01-tailwind-input.css"
COMPILED_SNIPPET_PATH = STYLES_DIR / "01-tailwind-compiled.snippet.css"

EXPECTED_TAILWIND_LAYERS = ("theme", "base", "components", "utilities")


@pytest.fixture(scope="module")
def input_css() -> str:
    return INPUT_CSS_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def compiled_css() -> str:
    return COMPILED_SNIPPET_PATH.read_text(encoding="utf-8")


def test_input_declares_tailwind_v4_canonical_layers(input_css: str) -> None:
    declarations = parse_layer_declarations(input_css)
    assert declarations == [LayerDeclaration(EXPECTED_TAILWIND_LAYERS)]


def test_layer_declaration_precedes_the_tailwind_import(input_css: str) -> None:
    declaration_index = input_css.index("@layer theme")
    import_index = input_css.index('@import "tailwindcss"')
    assert declaration_index < import_index, (
        "the @layer statement must appear before the Tailwind import so "
        "the cascade priority is fixed before Tailwind's own @layer "
        "rules are inlined"
    )


def test_input_attaches_user_blocks_to_components_and_utilities(input_css: str) -> None:
    layer_names = [rule.name for rule in parse_layer_rules(input_css)]
    assert "components" in layer_names
    assert "utilities" in layer_names


def test_compiled_output_preserves_declared_layer_order(compiled_css: str) -> None:
    assert resolve_cascade_order(compiled_css) == list(EXPECTED_TAILWIND_LAYERS)


def test_compiled_output_has_a_block_for_every_declared_layer(compiled_css: str) -> None:
    block_layers = {rule.name for rule in parse_layer_rules(compiled_css)}
    assert set(EXPECTED_TAILWIND_LAYERS) <= block_layers


def test_compiled_output_contains_user_component_authored_in_input(compiled_css: str) -> None:
    components = next(
        rule for rule in parse_layer_rules(compiled_css) if rule.name == "components"
    )
    assert ".card" in components.selectors


def test_compiled_output_contains_user_utility_authored_in_input(compiled_css: str) -> None:
    utilities = next(
        rule for rule in parse_layer_rules(compiled_css) if rule.name == "utilities"
    )
    assert ".text-balance-narrow" in utilities.selectors


def test_input_and_compiled_share_the_same_top_level_layer_order(
    input_css: str, compiled_css: str
) -> None:
    assert resolve_cascade_order(input_css) == resolve_cascade_order(compiled_css)


def test_tailwind_import_does_not_register_a_phantom_layer(input_css: str) -> None:
    cascade = resolve_cascade_order(input_css)
    assert "tailwindcss" not in cascade
    assert cascade == list(EXPECTED_TAILWIND_LAYERS)


def test_inspect_report_lists_layers_in_cascade_order(input_css: str) -> None:
    report = render_report(input_css)
    lines = report.splitlines()
    assert lines[0] == "cascade order:"
    layer_names = [line.strip().split(" ")[1] for line in lines[1:]]
    assert layer_names == list(EXPECTED_TAILWIND_LAYERS)


def test_inspect_report_counts_selectors_per_layer(compiled_css: str) -> None:
    report = render_report(compiled_css)
    assert "components (1 selector)" in report
    assert "utilities (2 selectors)" in report


def test_inspect_cli_prints_report_for_a_valid_path(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = inspect_main([str(INPUT_CSS_PATH)])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "cascade order:" in captured.out
    assert "theme" in captured.out
    assert "utilities" in captured.out


def test_inspect_cli_errors_on_missing_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "does-not-exist.css"
    exit_code = inspect_main([str(missing)])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "is not a file" in captured.err
