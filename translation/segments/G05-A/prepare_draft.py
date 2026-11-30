"""Historical G05-A draft preparation. Refuses to overwrite manual targets."""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from extract_names import read_table

OUT = Path(__file__).parent
assert not (OUT / 'names.json').exists(), 'Never overwrite reviewed targets.'
jp, us = read_table('jp'), read_table('undub')
targets = {
    127: ('Man', 'Drunk Male Guest', 'Drunk Male Guest'),
    128: ('Woman', 'Female Guest Who Lost Something', 'Female Guest Who Lost Something'),
    129: ('Man', 'Male Guest Looking Around the Venue', 'Male Guest Looking Around the Venue'),
    130: ('Woman', 'Female Guest Looking Around the Venue', 'Female Guest Looking Around the Venue'),
    131: ('Man', 'Male Guest with His Family', 'Male Guest with His Family'),
    132: ('Woman', 'Female Guest with Her Family', 'Female Guest with Her Family'),
    133: ('Kid', 'Child with Their Family', 'Child with Their Family'),
    134: ('Woman', 'Flustered Female Guest', 'Flustered Female Guest'),
    135: ('Cook', 'Cook', 'Cook'),
    136: ('Cook', 'Apprentice Cook', 'Apprentice Cook'),
    137: ('Officer', 'Anxious Police Officer', 'Officer'),
    138: ('Officer', 'Rookie Police Officer', 'Officer'),
    139: ('Officer', 'Calm Police Officer', 'Officer'),
}
fields = ('display', 'surname', 'given')
data = {v: (ROOT / 'extracted' / v / 'disc' / name).read_bytes()
        for v, name in [('jp', 'SLPS_256.06'), ('undub', 'SLUS_215.01')]}

def binding(version, row, index):
    field = fields[index]
    pointer_offset = row['table_offset'] + 8 + index * 4
    return dict(table_offset=row['table_offset'], flags=row['flags'],
                pointer_offset=pointer_offset,
                pointer_va=struct.unpack_from('<I', data[version], pointer_offset)[0],
                offset=row['string_offsets'][index], text=row[field],
                raw_hex=row[field].encode('cp932').hex(),
                table_record_hex=data[version][row['table_offset']:row['table_offset']+20].hex())

entries = []
for ident, values in targets.items():
    for index, field in enumerate(fields):
        j, u = binding('jp', jp[ident], index), binding('undub', us[ident], index)
        target = values[index]
        entries.append(dict(key=f'CHAR_{ident:03}.{field}', character_id=ident,
                            field=field, jp=j, source_en=u, target_en=target,
                            us_decision='retained' if target == u['text'] else 'JP_role_detail_restored',
                            reason='Preserve JP display-role granularity; restore omitted descriptive role only in its original field. Guest follows banquet context rather than US Customer. No new proper names.',
                            status='draft', timing='manual_candidate_runtime_unverified'))

def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

save('names.json', dict(segment='G05-A', parent='G05', entries=entries))
save('manifest.json', dict(segment='G05-A', parent='G05', source='translation/segments/G05-A/names.json',
    character_ids=list(targets), required_keys=[r['key'] for r in entries],
    original_sha256={v: hashlib.sha256(b).hexdigest() for v, b in data.items()},
    stage='draft', build_status='not_integrated', runtime_verified=False,
    scope_note='13 complete role-table records; includes screenshot target128. Shared field use in Give not proven by static table alone.',
    open_checks=['Independent JP/US review, connected English editorial, changed-field JP recheck.',
                 'Actual Give consumer field selection and availability; shared role uses elsewhere.',
                 'Real widths, dynamic buffers and pointer alias compatibility before integration.']))
print('Draft G05-A: 13 complete records / 39 fields; no game files changed.')
