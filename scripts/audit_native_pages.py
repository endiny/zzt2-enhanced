"""Execute original document paging and IMENU_READ navigation; never write game files."""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from news_mips import Machine, DELTA

DOCUMENTS = (
    (0x361010, 0x2cd3b0, 'Письма с заголовком 今後の日程について'),
    (0x361300, 0x2cd3d0, 'Письма с заголовком クリスマスイブに関して'),
    (0x361610, 0x2cd3f0, 'Дневник, первая дата ４月２０日'),
)


def source():
    data = (ROOT / 'extracted/jp/disc/SLPS_256.06').read_bytes()
    if hashlib.sha256(data).hexdigest() != 'e2d83e6dbb649d18f2d0bfb94eee8631f3c85d54796b4a3d9198259bd9ac7964':
        raise ValueError('Unexpected original JP ELF')
    return data


def page_count(data, record):
    m = Machine(data)
    m.r[4] = record
    m.run(0x208b80 - DELTA, limit=2000000)
    return m.r[2]


def copy_page(data, record, page):
    m = Machine(data)
    m.write(0x800000, 0x810000)
    m.write(0x800004, 0x820000)
    m.r[4:7] = [0x800000, record, page]
    m.run(0x208840 - DELTA, limit=2000000)
    return m.string(0x820000)


def navigate(data, overlay, page, count, action):
    """Real navigation bytes; hooks replace pad polling only, using raw masks."""
    m = Machine(data)
    base = struct.unpack_from('<I', overlay, 8)[0]
    m.mem.update({base + i: c for i, c in enumerate(overlay)})
    obj = 0x850000
    m.write(obj + 0x9c, count)
    m.write(obj + 0xa0, page)
    m.r[4] = obj
    m.hooks[0x2da3f0] = lambda x: x.r.__setitem__(2, int(action == 'confirm'))
    m.hooks[0x2da330] = lambda x: x.r.__setitem__(2, int(
        (action == 'next' and x.r[5] == 0x202000) or
        (action == 'previous' and x.r[5] == 0x808000)))
    m.run(base + 0x370 - DELTA)
    return m.read(obj + 0xa0, 4), m.r[2]


def main():
    data = source()
    overlay = (ROOT / 'extracted/jp/archives/ROOT/OVERLAY/DISC/IMENU_READ.BIN').read_bytes()
    report = dict(source_sha256=hashlib.sha256(data).hexdigest(),
                  overlay_sha256=hashlib.sha256(overlay).hexdigest(), runtime_verified=False,
                  method='Original MIPS instruction runner; pad polls only are hooked for navigation.',
                  documents=[], navigation=[])
    for offset, record_offset, label in DOCUMENTS:
        record = record_offset + DELTA
        count = page_count(data, record)
        report['documents'].append(dict(label=label, text_offset=offset, record_offset=record_offset,
            marker_count=data[offset:data.index(0, offset)].count(b'<p>'), page_count=count,
            pages=[dict(page=i, bytes_with_nul=len(raw) + 1, text=raw.decode('cp932'))
                   for i in range(count) for raw in [copy_page(data, record, i)]]))
    for page, action in ((0, 'none'), (0, 'next'), (1, 'previous'), (0, 'previous'),
                         (5, 'next'), (0, 'confirm'), (5, 'confirm')):
        new_page, result = navigate(data, overlay, page, 6, action)
        report['navigation'].append(dict(page=page, action=action, new_page=new_page, result=result))
    output = ROOT / 'analysis/text/native_document_pages.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(documents=[dict(label=d['label'], page_count=d['page_count'])
                                    for d in report['documents']], navigation=report['navigation']),
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
