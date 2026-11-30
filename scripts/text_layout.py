"""Explicit window profiles; preserve paragraphs and keep UI terms together."""
import re

MEMORY_CARD_COLUMNS = 34  # Conservative margin below the screenshot's observed hard wrap.
ATOMIC_UI = re.compile(
    r'"Zettai Zetsumei Toshi 2"[.,:;!?]*|'
    r'memory card \(PS2\)[.,:;!?]*|MEMORY CARD slot 1[.,:;!?]*|'
    r'saved game data|system data|game data|\S+', re.IGNORECASE)
DANGLING = {'a', 'an', 'the', 'to', 'for', 'in', 'on', 'or', 'and', 'of', 'from', 'with'}
COLOR_COMMAND = re.compile(r'\[C,\d+\]')


def color_visible_length(text):
    """Count columns excluding only color changes, never dynamic placeholders."""
    return len(COLOR_COMMAND.sub('', text))


def wrap_colored(text, columns, rows):
    """Wrap words with attached color commands, preserving every text token."""
    normalized = ' '.join(text.split())
    lines, current = [], ''
    for token in normalized.split(' '):
        if not token:
            continue
        if color_visible_length(token) > columns:
            raise ValueError('window_profile_exceeded')
        proposed = current + (' ' if current else '') + token
        if current and color_visible_length(proposed) > columns:
            lines.append(current)
            current = token
        else:
            current = proposed
    if current:
        lines.append(current)
    if not lines or len(lines) > rows:
        raise ValueError('window_profile_exceeded')
    result = '\n'.join(lines)
    if ' '.join(result.split()) != normalized:
        raise ValueError('Layout changed text or commands')
    return result


def wrap_ui(text, columns=MEMORY_CARD_COLUMNS):
    output = []
    for paragraph in text.split('\n'):
        if not paragraph.strip():
            output.append('')
            continue
        tokens = ATOMIC_UI.findall(paragraph)
        current = []
        for token in tokens:
            if len(token) > columns:
                raise ValueError(f'UI term exceeds window profile: {token!r}')
            if current and len(' '.join([*current, token])) > columns:
                carry = []
                while len(current) > 1 and current[-1].lower() in DANGLING:
                    carry.insert(0, current.pop())
                output.append(' '.join(current))
                current = carry
                if len(' '.join([*current, token])) > columns:
                    raise ValueError('Carried function words do not fit next UI line')
            current.append(token)
        if current:
            output.append(' '.join(current))
    result = '\n'.join(output)
    if ' '.join(text.split()) != ' '.join(result.split()):
        raise ValueError('Layout changed non-whitespace text')
    if any(len(line) > columns for line in output):
        raise ValueError('Layout exceeds window profile')
    return result
