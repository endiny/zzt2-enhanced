"""Build-time word wrapping for the verified JP news window (not other UIs)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class NewsWindow:
    width: int = 630
    step: int = 21
    rows: int = 3
    margin: int = 15
    buffer_bytes: int = 0x2d1
    table_x: int = 5

    @property
    def usable_width(self):
        return self.width - 2 * self.margin

    def measure_ascii(self, text):
        if any(not 32 <= ord(c) < 127 for c in text):
            raise ValueError('News layout accepts printable ASCII and explicit LF only')
        return len(text) * (self.step // 2)


NEWS = NewsWindow()


def page_buffers(text, profile=NEWS):
    """Match the game's LF grouping, including the LF terminating a full page."""
    lines = text.split('\n')
    if text.endswith('\n'):
        lines.pop()  # The game does not count a terminal LF as another line.
    lines = lines or ['']
    pages = []
    for start in range(0, len(lines), profile.rows):
        end = min(start + profile.rows, len(lines))
        page = '\n'.join(lines[start:end])
        if end < len(lines) or text.endswith('\n'):
            page += '\n'
        if len(page.encode('ascii')) + 1 > profile.buffer_bytes:
            raise ValueError('News page would be truncated by the game buffer')
        pages.append(page)
    return pages


def layout_news(text, profile=NEWS):
    """Preserve hard LF; insert soft breaks between words, never drop content."""
    result = []
    for paragraph in text.split('\n'):
        profile.measure_ascii(paragraph)
        if paragraph != paragraph.strip() or '  ' in paragraph:
            raise ValueError('Ambiguous news whitespace; use single spaces and LF')
        line = ''
        for word in paragraph.split(' ') if paragraph else []:
            if profile.measure_ascii(word) > profile.usable_width:
                raise ValueError(f'News word does not fit: {word!r}; placement decision required')
            candidate = f'{line} {word}' if line else word
            if profile.measure_ascii(candidate) > profile.usable_width:
                result.append(line)
                line = word
            else:
                line = candidate
        result.append(line)
    laid_out = '\n'.join(result)
    if text.split() != laid_out.split():
        raise ValueError('News layout changed words')
    pages = page_buffers(laid_out, profile)
    report = dict(profile='jp_news_units_v2', width=profile.width,
                  usable_width=profile.usable_width, rows=profile.rows,
                  height=profile.rows * profile.step, buffer_bytes=profile.buffer_bytes,
                  pages=[dict(text=p, bytes_with_nul=len(p.encode('ascii')) + 1,
                              measured_width=max(map(profile.measure_ascii, p.split('\n'))))
                         for p in pages])
    return laid_out, report
