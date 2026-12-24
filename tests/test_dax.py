"""Unit tests for comment- and string-safe DAX noise stripping."""

from modelaudit_core.dax import strip_dax_noise


def test_strips_line_and_block_comments() -> None:
    expr = (
        "// comment with a / b and IFERROR(1,2)\n"
        "-- another comment / here\n"
        "/* block comment\n"
        "   with FILTER(Table, x) / y */\n"
        "DIVIDE(SUM(Sales[Amount]), SUM(Sales[Qty]))"
    )
    cleaned = strip_dax_noise(expr)
    assert "/" not in cleaned
    assert "IFERROR" not in cleaned
    assert "FILTER" not in cleaned
    assert "DIVIDE(SUM(Sales[Amount]), SUM(Sales[Qty]))" in cleaned


def test_strips_strings_and_escaped_quotes() -> None:
    expr = 'IF([Flag] = 1, "N/A ""quoted/val""", "ok")'
    cleaned = strip_dax_noise(expr)
    assert "/" not in cleaned
    assert '""' in cleaned


def test_strips_single_quoted_table_names() -> None:
    expr = "SUM('Cost/Unit ''USD'''[Amount])"
    cleaned = strip_dax_noise(expr)
    assert "/" not in cleaned
    assert "''[Amount]" in cleaned


def test_preserves_real_division_operator() -> None:
    expr = "SUM(Sales[Revenue]) / SUM(Sales[Orders])"
    cleaned = strip_dax_noise(expr)
    assert "/" in cleaned
