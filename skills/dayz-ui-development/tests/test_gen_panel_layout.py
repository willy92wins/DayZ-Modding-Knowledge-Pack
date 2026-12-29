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

# Frozen against the previous generator with explicit rounding boundaries and
# whitespace/Unicode title normalization, including small catalogue panels.
@pytest.mark.parametrize("kind,rows,expected", [
    ("feed", 2, "3523723c0c12a9cd952b4037f366d5d20fa1b2a5730008e7fb52f8f7171d9327"),
    ("feed", 6, "468c55b040a9c970d58a6d63c310bcb50b86e6eadf813def1e9ef329d10820fb"),
    ("feed", 10, "ad0efc763cd14a0bd5ab937729b7b69735bf5f063c008dcc6c88ec81fe03a30c"),
    ("feed", 32, "0048e05704678fc17ed0fb5a0ff0b8462b092c2c7e8b4981e65cbaea955a5873"),
    ("feed", 128, "1a4ed5714406d6329d71a333af5b9b3bb63f6320fa3cee718a86ed399768fb62"),
    ("info", 2, "67c32cd011158db71f021183845af2f78e62e21e9269f380c12bdce5a2da101c"),
    ("info", 6, "81ade5b1ce0bcb889e402f085393ea275fb8ac6533420cfaf2b39a54bd5a6e39"),
    ("info", 10, "c8061d9ba7944ce67f9b2216de26bc06296aa7b608beea76df4a915f0aee3de1"),
    ("info", 32, "10032a0e5b7de419501e7f15db59722370c1eca2d30a7cd2dc9ecf435997d8be"),
    ("info", 128, "2bf21eb8ae31d87688777ed10d691708bd48b493f6af497df0fc3a12e34ffa9b"),
    ("hud", 2, "b8eeace42f63b1d2375124ffbbcf9e3cd05f2c022d96e567f02c791523948992"),
    ("hud", 6, "3ab3ec78c35237538d5ff74332b8bf59d8cffaad7189d1d795d5ad1a0d6fca43"),
    ("hud", 10, "810940636ffd71e75019a7ca36b0a81c65975fd4b46338daf53de575ca1cb64c"),
    ("hud", 32, "653d32ac3ae72eeb54e0c19c6110a68610f7fde735ec297855425e0cbede76a1"),
    ("hud", 128, "9d5333282a7d8a5a0defd44485d22dc22c32960ed538946611b9969af4b99710"),
])
def test_panel_generation_preserves_exact_bytes(kind, rows, expected):
    import hashlib

    actual = PANEL.generate_layout(
        kind, rows, "  Plant\n shelf café  ", .12345, .45789, -.00049, .0005
    )
    assert hashlib.sha256(actual.encode("utf-8")).hexdigest() == expected


@pytest.mark.parametrize("kind,expected", [
    ("feed", ["feed", "feed", "feed", "hud", "hud", "info", "info", "info"]),
    ("info", ["info", "info", "feed", "info", "hud", "hud", "info", "info", "info"]),
    ("hud", ["hud", "hud", "feed", "info", "hud", "hud", "info", "info", "info"]),
])
def test_nonstock_kind_comparison_order(kind, expected):
    events = []

    class Kind(str):
        __hash__ = str.__hash__

        def __eq__(self, other):
            events.append(str(other))
            if len(events) > len(expected):
                raise LookupError("unexpected additional comparison")
            return super().__eq__(other)

    assert PANEL.generate_layout(Kind(kind), 3) == PANEL.generate_layout(kind, 3)
    assert events == expected


def test_dynamic_default_height_and_label_width_keep_callbacks(monkeypatch):
    events = []

    class ChangingFloat:
        def __init__(self, label, base):
            self.label = label
            self.base = base
            self.calls = 0

        def __float__(self):
            self.calls += 1
            events.append(self.label)
            return self.base + self.calls * .001

    monkeypatch.setitem(PANEL.DEFAULTS["info"], "height", ChangingFloat("height", .4))
    monkeypatch.setattr(PANEL, "LABEL_W", ChangingFloat("label", .245))
    PANEL.generate_layout("info", 3)
    assert events == ["height", "height", "height", "label",
                      "height", "label", "height", "label"]


def test_direct_widget_keeps_custom_format_order():
    events = []

    class Value:
        def __init__(self, label, value):
            self.label = label
            self.value = value

        def __format__(self, spec):
            events.append(self.label)
            return format(self.value, spec)

        def __float__(self):
            events.append(self.label)
            return float(self.value)

    PANEL.emit_text_widget(
        Value("name", "Lamp"), Value("x", .1), Value("y", .2),
        Value("w", .3), Value("h", .4), Value("color", "1 1 1 1"),
        Value("proportion", .3)
    )
    assert events == ["name", "name", "x", "y", "w", "h", "color", "proportion"]
