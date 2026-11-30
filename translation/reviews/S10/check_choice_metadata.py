"""Read-only independent source verification of corrected choice proof labels."""
import hashlib
import json
import struct
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
import check_segment_sources
from find_text import cstring
read=lambda p:json.loads(p.read_text('utf-8'))
cache={};paths=[];calls=[];targets=[]
def raw(file):
 if file not in cache:
  relative='disc/'+file if file.startswith('SLPS') else 'archives/ROOT/OVERLAY/DISC/'+file
  cache[file]=check_segment_sources.source('jp',relative)
 return cache[file]
for segment in ('S02','S03','S04','S10'):
 folder=ROOT/'translation/segments'/segment;review=ROOT/'translation/reviews'/segment
 path=folder/'coordinator-choice-evidence.json';paths.append(path)
 evidence=read(path)
 for e in evidence['extended_resolved']:
  slots=e['stack_slots_including_terminator'];proof=e['proof']
  assert ('stack' in proof)==bool(slots) and ('callee' in proof)==bool(slots)
  assert 'each indicated overlay or ELF source file' in proof
  assert e['option_count']==len(e['options'])
  assert e['argument_values'][e['option_count']]==0
  assert slots==max(0,e['option_count']+1-6)
  checked=[]
  for option,value in zip(e['options'],e['argument_values']):
   file=option['file'];data=raw(file)
   base=0xFEF80 if file.startswith('SLPS') else struct.unpack_from('<I',data,8)[0]
   assert value-base==option['record_offset']
   assert option['key']==f"{file}:record@0x{option['record_offset']:08X}"
   offset=struct.unpack_from('<I',data,option['pointer_offset'])[0]-base
   text,encoded=cstring(data,offset)
   assert offset==option['text_offset'] and text==option['jp'] and encoded.hex()==option['raw_hex']
   checked.append(dict(key=option['key'],kind='ELF' if file.startswith('SLPS') else 'overlay',argument_va=value,record_offset=option['record_offset'],pointer_offset=option['pointer_offset'],JP_bytes_and_pointer_verified=True))
  calls.append(dict(segment=segment,caller_file=e['file'],call_offset=e['call_offset'],proof=proof,stack_slots_including_terminator=slots,options=checked,result='correct_source_namespace_and_stack_claims',runtime_checked=False))
 # Independently compare current JP/targets with the complete manual review plus accepted edits.
 baseline=read(review/'coverage.json')
 expected={r['key']:(r['jp'],r['reviewed_target_en']) for r in baseline['entries']}
 for name in ('recheck.json','grammar_recheck.json'):
  p=review/name
  if p.exists():
   for e in read(p)['entries']:expected[e['key']]=(e['jp'],e['target_en'])
 mf=read(folder/'manifest.json');now={}
 for source in mf['scene_sources']:
  for g in read(ROOT/source)['groups']:
   for e in g['entries']:now[e['id']]=(e['jp'],e['target_en'])
 for source in mf['unmarked_sources']:
  for e in read(ROOT/source)['entries']:now[e['key']]=(e['jp'],e['target_en'])
 items=read(ROOT/mf['item_source'])
 for e in items['items']:
  for field in ('name','description'):now[e['key']+':'+field]=(e['jp'][field],e['target_en'][field])
 for e in items.get('documents',[])+items.get('inventory_ui',[]):now[e['key']]=(e['jp'],e['target_en'])
 if 'global_dependency_source' in mf:
  for e in read(ROOT/mf['global_dependency_source'])['entries']:now[e['key']]=(e['jp'],e['target_en'])
 assert now==expected,segment
 targets.append(dict(segment=segment,reviewed_key_count=len(now),JP_and_targets_match_completed_manual_review_and_accepted_rechecks=True,current_pair_digest=hashlib.sha256(json.dumps(now,ensure_ascii=False,sort_keys=True).encode('utf-8')).hexdigest()))
assert len(calls)==6 and sum(len(e['options']) for e in calls)==23
source_hashes={file:hashlib.sha256(data).hexdigest() for file,data in cache.items()}
report=dict(reviewer='/root/reviewer',date='2026-11-28',scope='Corrected proof wording only; six calls/23arguments across S02/S03/S04/S10',sidecar_hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},source_hashes=source_hashes,calls=calls,target_integrity=targets,limitations=['Current options.file/key/VA/pointer/JPbytes and stack-versus-register wording checked independently.','Coordinator before/after non_proof_fields_unchanged claim recorded in separate coordinator journal; reviewer did not possess all prior sidecars to independently repeat that exact diff.','No callee execution repeated here, no runtime checks or ISO changes.'],result='metadata_correction_independently_confirmed')
out=Path(__file__).parent/'metadata_recheck.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8')
print('Sixcalls/23options:namespace/pointers/bytes/stacklabelschecked;allcompletedtargetreviewsunchanged')
