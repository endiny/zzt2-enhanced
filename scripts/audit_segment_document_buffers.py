"""Run original paging on unwrapped candidates; detect buffer blockers, not layout approval."""
import argparse
import hashlib
import json
import sys

from check_segment_sources import ROOT, read, source

sys.path.insert(0, str(ROOT / 'tests'))
from news_mips import Machine, DELTA


def machine(data, row):
    m = Machine(data)
    m.put_string(0x850000, row['target_en'].encode('cp932'))
    m.write(row['pointer_offsets'][0] + DELTA, 0x850000)
    return m


def audit(segment):
    manifest = read(f'translation/segments/{segment}/manifest.json')
    path = manifest['item_source']
    data = source('jp', 'disc/SLPS_256.06')
    result = dict(segment=segment, target_source=path,
        target_sha256=hashlib.sha256((ROOT / path).read_bytes()).hexdigest(),
        method='Original JP MIPS paging code with candidate text injected into isolated runner memory.',
        input_stage='full_unwrapped_author_or_editorial_text', buffer_capacity=419,
        documents=[], layout_checked=False, build_checked=False, runtime_verified=False, iso_written=False)
    for row in read(path)['documents']:
        record_va = row['record_offset'] + DELTA
        m = machine(data, row)
        m.r[4] = record_va
        m.run(0x208B80 - DELTA, limit=2000000)
        count = m.r[2]
        pages = []
        for page in range(count):
            m = machine(data, row)
            m.write(0x800000, 0x810000)
            m.write(0x800004, 0x820000)
            m.r[4:7] = [0x800000, record_va, page]
            m.run(0x208840 - DELTA, limit=2000000)
            raw = m.string(0x820000)
            pages.append(dict(page=page, bytes_with_nul=len(raw) + 1,
                exceeds_419=len(raw) + 1 > 419, logical_lines=raw.count(b'\n') + 1))
        result['documents'].append(dict(key=row['key'], pages=pages,
            raw_buffer_blocker=any(page['exceeds_419'] for page in pages),
            dynamic_expansion_budget_pending='[PI' in row['target_en'] or '[PL' in row['target_en'],
            actual_window_width_and_wrapping_pending=True))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segments', nargs='+')
    args = parser.parse_args()
    for segment in args.segments:
        report = audit(segment)
        (ROOT / f'analysis/segmentation/{segment}_document_buffers.json').write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(dict(segment=segment, documents=report['documents']), ensure_ascii=False))
