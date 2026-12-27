"""Ordinary generated panel checks across the name-count indexing threshold."""
import importlib.util
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "gen_panel_layout.py"
SPEC = importlib.util.spec_from_file_location("panel_layout", SCRIPT)
PANEL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PANEL)


@pytest.mark.parametrize("kind", ["feed", "info", "hud"])
@pytest.mark.parametrize("rows", [2, 10, 14, 15, 29, 30, 31, 32, 33, 100, 500])
@pytest.mark.parametrize("title", [None, "Ordinary information"])
def test_generated_panel_is_clean(kind, rows, title):
    text = PANEL.generate_layout(kind, rows, title)
    assert PANEL.verify_layout_text(text, kind, rows, PANEL.has_title_widget(kind, title)) == []


@pytest.mark.parametrize("rows", [2, 40])
@pytest.mark.parametrize("kind,missing,extra,label", [
    ("feed", "FeedLine0", "FeedLine9998", "FeedLine"),
    ("info", "Label0", "Value9998", "Value"),
    ("hud", "FeedLine0", "FeedLine9998", "FeedLine"),
])
def test_duplicate_missing_class_and_extra_diagnostics_order(rows, kind, missing, extra, label):
    text = PANEL.generate_layout(kind, rows, "Ordinary information")
    text = text.replace(f'name "{missing}"', f'name "{extra}"', 1)
    text += '\nname "Zed"\nname "Zed"\n'
    assert PANEL.verify_layout_text(text, kind, rows, True) == [
        "duplicate name: Zed",
        f'name "{extra}" has no matching Class identifier',
        'name "Zed" count=2',
        'name "Zed" has no matching Class identifier',
        'name "Zed" count=2',
        'name "Zed" has no matching Class identifier',
        f'declared {missing} appears 0 time(s)',
        f'unexpected {label}: {extra}',
    ]


def test_bad_kind_keeps_original_exception():
    with pytest.raises(KeyError, match="unknown"):
        PANEL.verify_layout_text("", "unknown", 1, False)
