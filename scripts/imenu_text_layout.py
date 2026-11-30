"""Conservative ASCII authoring budget matching native24_v1 advances."""
from imenu_spacing_patch import metric_table
from text_layout import COLOR_COMMAND


def advances(text):
    table = metric_table()
    for char in COLOR_COMMAND.sub('', text):
        i = ord(char) - 32
        if not 0 <= i < 95:
            raise ValueError('IMENU metric profile supports printable ASCII only')
        yield 12 + (table[i // 2] >> (4 * (i % 2)) & 15)


def wrap_imenu(text, width=384, rows=2):
    # This is an authoring budget, not a newly proven physical window width.
    words = text.split()
    lines, current = [], ''
    for word in words:
        candidate = current + ' ' + word if current else word
        if sum(advances(candidate)) <= width:
            current = candidate
        else:
            if not current or sum(advances(word)) > width:
                raise ValueError('window_profile_exceeded')
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    if not lines or len(lines) > rows:
        raise ValueError('window_profile_exceeded')
    return '\n'.join(lines)
