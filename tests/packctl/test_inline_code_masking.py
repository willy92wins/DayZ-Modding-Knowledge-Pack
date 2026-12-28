import pytest

from packctl.validation import _mask_inline_code


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("plain text", "plain text"),
        ("", ""),
        ("unmatched ` delimiter", "unmatched ` delimiter"),
        ("``", "``"),
        ("a `é😀` b", "a      b"),
        ("`e\u0301`", "    "),
        ("`a\nb`", "  \n  "),
        ("`a\n\nb`", "  \n\n  "),
        ("`a\rb`", "     "),
        ("`a\r\nb`", "   \n  "),
        ("x `a` y `é\nz` z", "x     y   \n   z"),
    ],
)
def test_mask_inline_code_exact(text: str, expected: str) -> None:
    assert _mask_inline_code(text) == expected
