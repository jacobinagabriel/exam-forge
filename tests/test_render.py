from examforge.render.common import blocks, markup_html, markup_md


def test_underline_markup():
    assert markup_html("o __tenaz__ menino") == "o <u>tenaz</u> menino"
    assert markup_md("**a** __b__") == "**a** <u>b</u>"


def test_blanks_are_not_underline_markup():
    text = "levaria seu filho a _____ desvalidos, e não o _____ noções; (___) Você"
    assert markup_html(text) == text
    assert markup_md("a ______ lei e __negrito__") == "a ______ lei e <u>negrito</u>"


def test_blocks_split_paragraphs_and_tables():
    text = "Veja a tabela:\n\n| Ano | Total |\n|---|---:|\n| 2018 | 48 |\n\nÉ correto afirmar que"
    assert blocks(text) == ["Veja a tabela:", [["Ano", "Total"], ["2018", "48"]], "É correto afirmar que"]
    assert blocks("a | b\n\n\n\nc") == ["a | b", "c"]
