"""Explicit experimental layout estimates; never a claim of runtime window fit."""
import hashlib
import re

from check_segment_sources import COMMANDS
from imenu_text_layout import advances
from en_text_codec import GLYPHS


def fingerprint(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def snapshot(text, laid):
    if ' '.join(text.split()) != ' '.join(laid.split()):
        raise ValueError('Playtest layout changed non-whitespace text')
    return dict(method='whitespace_snapshot', normalized_sha256=fingerprint(' '.join(text.split())),
                spaces=re.findall(r'\s+', laid), leading=bool(laid and laid[0].isspace()),
                trailing=bool(laid and laid[-1].isspace()))


def restore(text, settings):
    if fingerprint(' '.join(text.split())) != settings['normalized_sha256']:
        raise ValueError('Playtest snapshot is stale after PO edit')
    words = re.findall(r'\S+', text)
    if not words:
        result = ''.join(settings['spaces'])
    else:
        spaces = iter(settings['spaces'])
        result = next(spaces) if settings['leading'] else ''
        for index, word in enumerate(words):
            result += word
            if index < len(words)-1 or settings['trailing']:
                result += next(spaces)
        if next(spaces, None) is not None:
            raise ValueError('Invalid playtest whitespace snapshot')
    if ' '.join(result.split()) != ' '.join(text.split()):
        raise ValueError('Playtest snapshot changed text')
    return result


def glyph_steps(text, quad=24, step=24):
    """Bound both native half advance and scaled_v2 FONT_IMENU advance."""
    result = []
    for char in text:
        if char in GLYPHS:
            result.append(max(step, quad))
        else:
            result.extend(max(step//2, (metric*quad+23)//24) for metric in advances(char))
    return result


def line_width(text, quad=24, step=24, dynamic=None):
    # Exact command bytes remain intact. Dynamic expansions are reservations,
    # explicitly reported as estimates rather than measured live values.
    def reserve(match):
        command = match.group()
        if dynamic and command in dynamic:
            return dynamic[command]
        if command.startswith('[C,') or command == '<p>':
            return ''
        if command == '%%':
            return '%'
        if command.startswith('%') and command[-1:] not in ('s', 'p'):
            return '8'*8
        return 'M'*(26 if command == '[BITEM]' else 20)
    visible = COMMANDS.sub(reserve, text)
    steps = glyph_steps(visible, quad, step)
    return sum(steps[:-1])+quad if steps else 0


def format_text(text, settings):
    method = settings['method']
    quad, step = settings.get('quad_width', 24), settings.get('step_x', 24)
    width = settings.get('width_pixels', 480)
    if method == 'whitespace_snapshot':
        laid = restore(text, settings)
    elif method == 'single_line':
        laid = text
    elif method == 'pixel_words':
        lines = []
        for paragraph in text.split('\n'):
            current = ''
            for word in paragraph.split():
                proposed = current + (' ' if current else '') + word
                if current and line_width(proposed, quad, step) > width:
                    lines.append(current)
                    current = word
                else:
                    current = proposed
            lines.append(current)
        laid = '\n'.join(lines)
    else:
        raise ValueError('Unknown experimental layout method')
    if ' '.join(text.split()) != ' '.join(laid.split()) or COMMANDS.findall(text) != COMMANDS.findall(laid):
        raise ValueError('Experimental layout changed text/commands')
    approved = settings.get('parser_approved_target_sha256')
    if approved and fingerprint(laid) != approved:
        raise ValueError('Document parser approval does not match laid target')
    widths = [line_width(line, quad, step, settings.get('known_dynamic_expansions')) for line in laid.split('\n')]
    return laid, dict(runtime_verified=False, window_fit='unverified',
                     width_basis=settings.get('basis', 'estimated authoring budget'),
                     width_pixels=width, estimated_line_pixels=widths,
                     over_width_rows=[i for i, value in enumerate(widths) if value > width],
                     rows=len(widths), row_limit_estimate=settings.get('row_limit_estimate'),
                     dynamic_reservations=bool(COMMANDS.search(text)),
                     layout_changed=text != laid)
