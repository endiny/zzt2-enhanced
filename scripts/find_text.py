"""Export pointer-backed MES records from MWo3 overlays; do not modify game data."""
import csv
import json
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDS = re.compile(rb'MES_[A-Za-z0-9_]+\x00')


def cstring(data, offset):
    if not 0 <= offset < len(data):
        raise ValueError('Pointer outside file')
    end = data.find(b'\0', offset)
    if end < 0:
        raise ValueError('Unterminated string')
    raw = data[offset:end]
    text = raw.decode('cp932')
    if text.encode('cp932') != raw:
        raise ValueError('Non-roundtrippable CP932')
    return text, raw


def messages(path):
    data = path.read_bytes()
    if data[:4] != b'MWo3':
        return [], []
    base = struct.unpack_from('<I', data, 8)[0]
    pointers = defaultdict(list)
    for offset in range(0x80, len(data) - 3, 4):
        value = struct.unpack_from('<I', data, offset)[0]
        if base <= value < base + len(data):
            pointers[value - base].append(offset)
    rows, rejected = [], []
    for match in IDS.finditer(data):
        if match.start() and data[match.start() - 1] != 0:
            continue
        ident = match.group()[:-1].decode('ascii')
        for ref in pointers.get(match.start(), []):
            if ref < 4:
                continue
            text_offset = struct.unpack_from('<I', data, ref - 4)[0] - base
            try:
                text, raw = cstring(data, text_offset)
                if not text or any(ord(c) < 32 and c not in '\n\r\t' for c in text):
                    raise ValueError('Empty text or unclassified control bytes')
            except (ValueError, UnicodeError) as error:
                rejected.append({'id': ident, 'reference_offset': ref, 'reason': str(error)})
                continue
            rows.append({'id': ident, 'text': text, 'text_offset': text_offset,
                         'text_bytes': len(raw), 'raw_hex': raw.hex(),
                         'id_offset': match.start(), 'id_pointer_offset': ref,
                         'text_pointer_offset': ref - 4, 'load_base': base,
                         'metadata_before_pointer': struct.unpack_from('<I', data, ref - 8)[0]})
    return rows, rejected


def write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8-sig', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def text_candidates(path):
    """Heuristic strings referenced by aligned data words; not a complete UI parser."""
    data = path.read_bytes()
    if data[:4] == b'MWo3':
        regions = [(0, struct.unpack_from('<I', data, 8)[0], len(data))]
    elif data[:7] == b'\x7fELF\x01\x01\x01':
        phoff = struct.unpack_from('<I', data, 28)[0]
        step, count = struct.unpack_from('<HH', data, 42)
        regions = []
        for i in range(count):
            kind, offset, address, _, size, *_ = struct.unpack_from('<8I', data, phoff + i * step)
            if kind == 1 and size:
                regions.append((offset, address, size))
    else:
        return []
    targets = defaultdict(list)
    for ref in range(0, len(data) - 3, 4):
        address = struct.unpack_from('<I', data, ref)[0]
        for offset, base, size in regions:
            if base <= address < base + size:
                targets[offset + address - base].append(ref)
                break
    rows = []
    for offset, refs in sorted(targets.items()):
        if offset == 0 or data[offset - 1] != 0:
            continue
        try:
            text, raw = cstring(data, offset)
        except (ValueError, UnicodeError):
            continue
        if not 2 <= len(text) <= 10000 or any(ord(c) < 32 and c not in '\n\r\t' for c in text):
            continue
        japanese = bool(re.search('[\u3040-\u30ff]', text))
        english = bool(re.search(r'[A-Za-z]{2,}[ ,.!?]+[A-Za-z]{2,}', text))
        if not (japanese or english):
            continue
        rows.append({'file': path.name, 'offset': offset, 'bytes': len(raw),
                     'text': text, 'pointer_offsets': ' '.join(hex(ref) for ref in refs),
                     'status': 'heuristic_candidate'})
    return rows


def main():
    output = ROOT / 'analysis' / 'text'
    output.mkdir(parents=True, exist_ok=True)
    versions, summary = {}, {}
    for version in ('jp', 'undub'):
        rows, rejected = [], []
        folder = ROOT / 'extracted' / version / 'archives' / 'ROOT' / 'OVERLAY' / 'DISC'
        for path in sorted(folder.glob('*.BIN')):
            found, skipped = messages(path)
            rows.extend(dict(file=path.name, **row) for row in found)
            rejected.extend(dict(file=path.name, **row) for row in skipped)
        (output / f'{version}_messages.json').write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
        (output / f'{version}_rejected.json').write_text(
            json.dumps(rejected, ensure_ascii=False, indent=2), encoding='utf-8')
        write_csv(output / f'{version}_messages.csv',
                  [{k: row[k] for k in ('file', 'id', 'text', 'text_offset', 'text_bytes')} for row in rows],
                  ['file', 'id', 'text', 'text_offset', 'text_bytes'])
        versions[version] = rows
        summary[version] = {'records': len(rows), 'files': len(set(row['file'] for row in rows)),
                            'rejected_references': len(rejected)}
        executable = ROOT / 'extracted' / version / 'disc' / (
            'SLPS_256.06' if version == 'jp' else 'SLUS_215.01')
        candidates = []
        for path in [executable, *sorted(folder.glob('*.BIN'))]:
            candidates.extend(text_candidates(path))
        write_csv(output / f'{version}_text_candidates.csv', candidates,
                  ['file', 'offset', 'bytes', 'text', 'pointer_offsets', 'status'])
        summary[version]['heuristic_candidates'] = len(candidates)
        print(version, summary[version])
    indexes = {}
    for version, rows in versions.items():
        index = defaultdict(list)
        for row in rows:
            index[(row['file'], row['id'])].append(row)
        indexes[version] = index
    paired, counts = [], Counter()
    for file, ident in sorted(indexes['jp'].keys() | indexes['undub'].keys()):
        jp, en = (indexes[v].get((file, ident), []) for v in ('jp', 'undub'))
        status = 'unique_id_pair' if len(jp) == len(en) == 1 else (
            'undub_only' if not jp else 'jp_only' if not en else 'ambiguous')
        counts[status] += 1
        paired.append({'file': file, 'id': ident, 'jp_count': len(jp), 'en_count': len(en),
                       'jp': jp[0]['text'] if len(jp) == 1 else '',
                       'en': en[0]['text'] if len(en) == 1 else '',
                       'target_en': '', 'status': status})
    write_csv(output / 'message_pairs.csv', paired,
              ['file', 'id', 'jp_count', 'en_count', 'jp', 'en', 'target_en', 'status'])
    summary['pairing'] = dict(counts)
    (output / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print('Pairing:', dict(counts))


if __name__ == '__main__':
    main()
