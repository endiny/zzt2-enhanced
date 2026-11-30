"""Read-only audit of both S10 overlays and related ELF fields; no build mutation."""
import hashlib
import json
import struct
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from check_segment_sources import source,target
from check_unmarked_text import structural_records
from find_text import cstring
from catalog_choice_menus import audit_file
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def local(p):return json.loads((HERE/p).read_text(encoding='utf-8'))
m=local('manifest.json');q=read('analysis/segmentation/segments/S10.json')
raws={(ed,f):source(ed,'archives/ROOT/OVERLAY/DISC/'+f) for ed in ('jp','undub') for f in q['files']}
elfs={'jp':source('jp','disc/SLPS_256.06'),'source_en':source('undub','disc/SLUS_215.01')}
jc={(x['file'],x['id']):x for x in read('analysis/text/jp_messages.json') if x['file'] in q['files']}
uc={(x['file'],x['id']):x for x in read('analysis/text/undub_messages.json') if x['file'] in q['files']}
rows=[x for p in m['scene_sources'] for g in read(p)['groups'] for x in g['entries']]
assert len(rows)==len({(x['file'],x['id']) for x in rows})==166
assert {(x['file'],x['id']) for x in rows}==set(jc)
for x in rows:
    key=x['file'],x['id']
    assert x['jp_record']==jc[key] and x['source_en_record']==uc[key]
    for ed,field in [('jp','jp_record'),('undub','source_en_record')]:
        b=x[field];raw=raws[ed,x['file']];base=struct.unpack_from('<I',raw,8)[0]
        off=struct.unpack_from('<I',raw,b['text_pointer_offset'])[0]-base
        text,encoded=cstring(raw,off)
        assert off==b['text_offset'] and text==b['text'] and encoded.hex()==b['raw_hex']
        ident=struct.unpack_from('<I',raw,b['id_pointer_offset'])[0]-base
        assert ident==b['id_offset'] and cstring(raw,ident)[0]==x['id']
        assert struct.unpack_from('<I',raw,b['text_pointer_offset']-4)[0]==b['metadata_before_pointer']
    assert x['jp']==x['jp_record']['text'] and x['source_en']==x['source_en_record']['text']
    target(x['jp'],x['target_en'],key)
expected={x['key']:x for f in q['files'] for x in structural_records(raws['jp',f],f)}
um=local('unmarked.json')
assert len(um['entries'])==len({x['key'] for x in um['entries']})==126
assert {x['key'] for x in um['entries']}==set(expected)
for x in um['entries']:
    assert all(x[k]==v for k,v in expected[x['key']].items())
    if x.get('source_blank_intentionally_preserved'):
        assert x['key']=='M2_06_00.BIN:record@0x00049740' and x['jp']=='\n' and x['target_en']=='\n'
    else:
        target(x['jp'],x['target_en'],x['key'])
audits=[audit_file(f) for f in q['files']]
assert [(c['file'],c['call_offset'],[o['record_offset'] for o in c['options']]) for a in audits for c in a['resolved']]==[(c['file'],c['call_offset'],[int(k.rsplit('0x',1)[1],16) for k in c['option_keys']]) for c in um['choice_groups']]
it=local('items.json');assert len(it['items'])==18 and len(it['documents'])==0
assert {x['key'] for x in it['items']}==set(m['required_item_keys'])
assert {x['key'] for x in it['documents']}==set(m['required_document_keys'])
for x in it['items']:
    assert x['availability_status']=='model_candidate'
    assert x['model_files'] and all(x['model'].lower().encode('ascii') in raws['jp',f].lower() for f in x['model_files'])
    for f in ('name','description'):
        for ed in ('jp','source_en'):
            b=x['source_bindings'][ed][f];raw=elfs[ed]
            off=struct.unpack_from('<I',raw,b['pointer_offset'])[0]-0xfef80
            text,encoded=cstring(raw,off)
            assert off==b['offset'] and text==x[ed][f] and encoded.hex()==b['raw_hex']
        target(x['jp'][f],x['target_en'][f],x['key']+'.'+f)
for x in it['documents']:
    raw=elfs['jp'];assert struct.unpack_from('<I',raw,x['record_offset'])[0]==x['record_flags']
    for pointer in x['pointer_offsets']:
        off=struct.unpack_from('<I',raw,pointer)[0]-0xfef80
        text,encoded=cstring(raw,off)
        assert off==x['offset'] and text==x['jp'] and encoded.hex()==x['jp_raw_hex']
    target(x['jp'],x['target_en'],x['key'])
for x in m['external_item_dependencies']:
    assert x['key'] in {y['key'] for y in read(x['source'])['items']}
for x in m['external_document_dependencies']:
    assert x['key'] in {y['key'] for y in read(x['source'])['documents']}
assert {x['item_id'] for x in it['items']}|{int(x['key'][5:]) for x in m['external_item_dependencies']}==set(q['item_candidates'])
report=dict(segment='S10',mes=166,unmarked=126,items=18,item_fields=36,external_item_dependencies=8,documents=0,
    source_hashes_pointers_bytes_metadata_ids_and_commands_checked=True,coverage_checked=True,source_validated=True,
    resolved_choice_calls=sum(len(a['resolved']) for a in audits),unresolved_choice_calls=sum(len(a['unresolved']) for a in audits),
    source_meaning_check='author_only_independent_review_pending',layout_checked=False,build_checked=False,runtime_verified=False,iso_written=False,
    snapshot_sha256={p:hashlib.sha256((HERE/p).read_bytes()).hexdigest() for p in ['scene_bridge.json','scene_apartment.json','unmarked.json','items.json','manifest.json']},
    limitations=['External MusicBox card S08 remains unpaginated/read dispatch unconfirmed.', 'Item grants/use/read dispatch and actual window profiles unknown.', 'All targets draft; fuku pun, riddle wording, proposed terminology and linked branches require independent JP and English editorial review.'])
(HERE/'author_source_check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))

