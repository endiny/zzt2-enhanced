"""Historical draft preparation; never overwrite reviewed targets."""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from extract_names import read_table

OUT = Path(__file__).parent
assert not (OUT / 'names.json').exists(), 'Never overwrite manual targets.'
jp, us = read_table('jp'), read_table('undub')
ids = [35, 36, *range(38, 49)]
changes = {
    (39, 'surname'): ('Part-Time Waiter', 'JPアルバイト distinguishes part-time employment; US generic Waiter omits it.'),
    (40, 'surname'): ('Senior Waiter', 'JP主任 is the supervisory role; preserve distinction from generic Waiter and CHAR38 chief/head waiter. Actual rank relationship not inferred.'),
    (42, 'surname'): ('Senior Waitress', 'JP主任 role retained only in its original surname field, parallel to CHAR40.'),
    (43, 'surname'): ('Part-Time Waitress', 'JPパート distinguishes part-time employment; US generic Waitress omits it.'),
    (45, 'surname'): ('Trainee Waitress', 'JP見習い distinguishes trainee status; US generic Waitress omits it.'),
}
fields = ('display', 'surname', 'given')
data = {v: (ROOT / 'extracted' / v / 'disc' / filename).read_bytes()
        for v, filename in [('jp', 'SLPS_256.06'), ('undub', 'SLUS_215.01')]}

def binding(version, row, index):
    pointer = row['table_offset'] + 8 + index * 4
    text = row[fields[index]]
    return dict(table_offset=row['table_offset'], flags=row['flags'], pointer_offset=pointer,
                pointer_va=struct.unpack_from('<I', data[version], pointer)[0],
                offset=row['string_offsets'][index], text=text, raw_hex=text.encode('cp932').hex(),
                table_record_hex=data[version][row['table_offset']:row['table_offset']+20].hex())

entries = []
for ident in ids:
    for index, field in enumerate(fields):
        j, u = binding('jp', jp[ident], index), binding('undub', us[ident], index)
        text, reason = changes.get((ident, field), (u['text'], 'US matches JP role in this exact field; retained. No rank or descriptor promoted into generic display/given.'))
        entries.append(dict(key=f'CHAR_{ident:03}.{field}', character_id=ident, field=field,
                            jp=j, source_en=u, target_en=text, reason=reason,
                            us_decision='retained' if text == u['text'] else 'JP_role_detail_restored',
                            status='draft', timing='manual_candidate_runtime_unverified'))

def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

save('names.json', dict(segment='G05-B', parent='G05', entries=entries))
save('manifest.json', dict(segment='G05-B', parent='G05', source='translation/segments/G05-B/names.json',
    character_ids=ids, required_keys=[r['key'] for r in entries],
    original_sha256={v: hashlib.sha256(raw).hexdigest() for v, raw in data.items()},
    stage='draft', build_status='not_integrated', runtime_verified=False,
    scope_note='13 complete role-table records,39fields; consumer field and availability not established by table.',
    open_checks=['Full independent JP/US/EN review and JP recheck of edits.',
                 'Actual Give and other role consumer widths, field selection, buffers, global aliases.',
                 'User will report layout issues during play; this does not constitute current layout approval.']))
print('G05-B draft:13complete records,39fields;34US retained,5JP descriptors restored.')
