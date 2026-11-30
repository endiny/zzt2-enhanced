"""Read-only source/target audit; output stays in S04. No semantic approval."""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from check_segment_sources import source, target
from check_unmarked_text import structural_records
from find_text import cstring

def read(name):
    return json.loads((HERE/name).read_text(encoding='utf-8'))

manifest=read('manifest.json')
raws={ed:source(ed,'archives/ROOT/OVERLAY/DISC/M1_05_01.BIN') for ed in ('jp','undub')}
elfs={'jp':source('jp','disc/SLPS_256.06'),'source_en':source('undub','disc/SLUS_215.01')}
expected={x['id']:x for x in json.loads((ROOT/'analysis/text/jp_messages.json').read_text(encoding='utf-8')) if x['file']=='M1_05_01.BIN'}
scene=read('scene.json')
rows=[x for g in scene['groups'] for x in g['entries']]
assert len({x['id'] for x in rows})==len(rows)==148
assert {x['id'] for x in rows}==set(expected)
for x in rows:
    assert x['jp_record']==expected[x['id']]
    for ed,field in [('jp','jp_record'),('undub','source_en_record')]:
        b=x[field]; raw=raws[ed]; base=struct.unpack_from('<I',raw,8)[0]
        offset=struct.unpack_from('<I',raw,b['text_pointer_offset'])[0]-base
        text,encoded=cstring(raw,offset)
        assert offset==b['text_offset'] and text==b['text'] and encoded.hex()==b['raw_hex']
        idoff=struct.unpack_from('<I',raw,b['id_pointer_offset'])[0]-base
        assert idoff==b['id_offset'] and cstring(raw,idoff)[0]==b['id']
        assert struct.unpack_from('<I',raw,b['text_pointer_offset']-4)[0]==b['metadata_before_pointer']
    assert x['jp']==x['jp_record']['text'] and x['source_en']==x['source_en_record']['text']
    target(x['jp'],x['target_en'],x['id'])
expected_unmarked={x['key']:x for x in structural_records(raws['jp'],'M1_05_01.BIN')}
unmarked=read('unmarked.json')['entries']
assert len({x['key'] for x in unmarked})==len(unmarked)==139
assert {x['key'] for x in unmarked}==set(expected_unmarked)
for x in unmarked:
    assert all(x[k]==v for k,v in expected_unmarked[x['key']].items())
    target(x['jp'],x['target_en'],x['key'])
items=read('items.json')['items']
assert {x['key'] for x in items}==set(manifest['required_item_keys'])
assert len(items)==22 and manifest['required_document_keys']==[]
for x in items:
    assert x['availability_status']=='model_candidate'
    assert x['model'].lower().encode('ascii') in raws['jp'].lower()
    for f in ('name','description'):
        for ed in ('jp','source_en'):
            b=x['source_bindings'][ed][f];raw=elfs[ed]
            offset=struct.unpack_from('<I',raw,b['pointer_offset'])[0]-0xfef80
            text,encoded=cstring(raw,offset)
            assert offset==b['offset'] and text==x[ed][f] and encoded.hex()==b['raw_hex']
        target(x['jp'][f],x['target_en'][f],x['key']+'.'+f)
for dependency in manifest['external_item_dependencies']:
    external=json.loads((ROOT/dependency['source']).read_text(encoding='utf-8'))['items']
    assert dependency['key'] in {x['key'] for x in external}
queue=json.loads((ROOT/'analysis/segmentation/segments/S04.json').read_text(encoding='utf-8'))
assert {x['item_id'] for x in items} | {int(x['key'][5:]) for x in manifest['external_item_dependencies']} == set(queue['item_candidates'])
global_rows=read('global_dependencies.json')['entries']
assert len(global_rows)==9 and {x['key'] for x in global_rows}==set(manifest['required_global_keys'])
for x in global_rows:
    raw=elfs['jp']
    assert struct.unpack_from('<I',raw,x['record_offset'])[0]==x['record_flags']
    for pointer in x['pointer_offsets']:
        offset=struct.unpack_from('<I',raw,pointer)[0]-0xfef80
        text,encoded=cstring(raw,offset)
        assert offset==x['offset'] and text==x['jp'] and encoded.hex()==x['jp_raw_hex']
    target(x['jp'],x['target_en'],x['key'])
report=dict(segment='S04',mes=148,unmarked=139,items=22,item_fields=44,documents=0,global_dependencies=9,
    exact_original_hashes_pointers_bytes_metadata_and_id_checked=True,coverage_and_commands_checked=True,
    source_validated=True,independent_meaning_review=False,layout_checked=False,build_checked=False,runtime_verified=False,iso_written=False,
    snapshot_sha256={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in ['scene.json','unmarked.json','items.json','manifest.json','global_dependencies.json']},
    limitations=['This is an author file audit, not independent semantic review.', 'Choice evidence is static; execution, speakers and reactions require further binding.', 'Item grants/use, window metrics, dynamic PL/PIL/PIF width remain open. External ISO2067 defaults_only_v1 does not integrate S04 or prove its runtime.'])
(HERE/'author_source_check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))

