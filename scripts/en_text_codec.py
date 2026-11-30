"""EN bank bytes: ASCII plus explicitly supported original CP932 glyphs."""

BUTTON_GLYPHS = frozenset('○×△□←→')
FULLWIDTH_LATIN = frozenset('ＡＣＥＩＮＯＰＳＴＵＸ')  # Proven original pause-label glyphs.
GLYPHS = BUTTON_GLYPHS | FULLWIDTH_LATIN


def encode_text(text):
    unsupported = {char for char in text if not char.isascii() and char not in GLYPHS}
    if unsupported:
        raise UnicodeEncodeError('en-cp932', text, 0, len(text), 'unsupported EN bank glyph')
    raw = text.encode('cp932')
    if b'\0' in raw or b'\x7f' in raw or any(byte < 32 and byte != 10 for byte in raw):
        raise ValueError('Unsupported text bank bytes')
    return raw
