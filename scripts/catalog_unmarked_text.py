"""Queue unmarked standard text records separately from the translated MES count."""
import hashlib
import json
import re
import struct
from collections import Counter
from pathlib import Path

from find_text import cstring

ROOT = Path(__file__).resolve().parents[1]
FILES = ('M1_00_00.BIN', 'M1_01_00.BIN', 'M1_01_01.BIN', 'M1_01_05.BIN')


def word(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def main():
    mes = json.loads((ROOT / 'analysis/text/jp_messages.json').read_text(encoding='utf-8'))
    events = json.loads((ROOT / 'translation/chapter1/banquet_item_events.json').read_text(encoding='utf-8'))
    already = {(e['source_file'], e['record_offset']) for e in events['entries']}
    rows, hashes = [], {}
    for file in FILES:
        jp_path = ROOT / 'extracted/jp/archives/ROOT/OVERLAY/DISC' / file
        us_path = ROOT / 'extracted/undub/archives/ROOT/OVERLAY/DISC' / file
        jp, us = jp_path.read_bytes(), us_path.read_bytes()
        base, us_base = word(jp, 8), word(us, 8)
        hashes[file] = dict(jp=hashlib.sha256(jp).hexdigest(), source_en=hashlib.sha256(us).hexdigest())
        code_end = 0x40 + word(jp, 12)
        aliases = {}
        for entry in mes:
            if entry['file'] == file:
                aliases.setdefault(entry['text_offset'], []).append(entry['id'])
        for record in range(code_end, len(jp) - 31, 4):
            if word(jp, record) & 0xFF000000 != 0x01000000 or word(jp, record + 8) != 0:
                continue
            if (file, record) in already:
                continue
            ref, offset = record + 4, word(jp, record + 4) - base
            try:
                jp_text, jp_raw = cstring(jp, offset)
            except (ValueError, UnicodeError):
                continue
            if not jp_text or any(ord(c) < 32 and c != '\n' for c in jp_text):
                continue
            us_candidate = None
            if record + 32 <= len(us) and jp[record:ref] + jp[ref + 4:record + 32] == us[record:ref] + us[ref + 4:record + 32]:
                try:
                    us_offset = word(us, ref) - us_base
                    text, raw = cstring(us, us_offset)
                    us_candidate = dict(offset=us_offset, pointer_offset=ref, text=text, raw_hex=raw.hex(),
                                        status='metadata_position_candidate_only_not_a_semantically_verified_pair')
                except (ValueError, UnicodeError):
                    pass
            rows.append(dict(key=f'{file}:record@0x{record:08X}', file=file, record_offset=record,
                             offset=offset, pointer_offsets=[ref], jp=jp_text, jp_raw_hex=jp_raw.hex(),
                             record_flags=word(jp, record), shared_mes_alias_ids=aliases.get(offset, []),
                             source_en_candidate=us_candidate, status='unprocessed', runtime_verified=False))
    rows.sort(key=lambda e: (e['file'], e['record_offset']))
    assert len({r['key'] for r in rows}) == len(rows)
    report = dict(records=len(rows), by_file=dict(Counter(r['file'] for r in rows)), source_hashes=hashes,
                  scope='Nonempty printable data-section text records with 0x01xxxxxx flags and a null MES-ID field; excludes 65 catalogued item-event records, retains aliases of MES text.',
                  limitations=['Not a proof of complete unmarked coverage or menu linkage.',
                               'Same metadata/position alone does not prove a JP/US semantic pair.',
                               'No translation or ISO integration is implied.'])
    output = ROOT / 'analysis/chapter1'
    output.mkdir(parents=True, exist_ok=True)
    for name, value in [('unmarked_worklist', rows), ('unmarked_coverage', report)]:
        (output / f'{name}.json').write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    previous = output / 'unmarked_initial_worklist.json'
    if previous.exists():
        original = json.loads(previous.read_text(encoding='utf-8'))
        previous_keys = {e['key'] for e in original}
        extra = [e for e in rows if e['key'] not in previous_keys]
        (output / 'unmarked_supplement.json').write_text(json.dumps(extra, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(records=report['records'], by_file=report['by_file'])))


if __name__ == '__main__':
    main()
