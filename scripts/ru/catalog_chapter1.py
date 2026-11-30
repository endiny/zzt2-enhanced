"""Freeze RU addresses against immutable JP; English prose is never a build input."""
import argparse,collections,hashlib,json,struct
from pathlib import Path
from prepare_russian_chapter1 import ROOT,load,dump

def catalog():
 frozen=load(ROOT/'translation/ru/chapter1_sources.json');cache={};binary={}
 mes={(e['file'],e['id']):e for e in load(ROOT/'analysis/text/jp_messages.json')}
 members={Path(x['path']).name:x for x in load(ROOT/'manifests/jp.json')['archives']['ROOT']}
 def source(path):
  if path not in cache:cache[path]=load(ROOT/path)
  return cache[path]
 def data(file):
  if file not in binary:
   p=ROOT/'extracted/jp/disc/SLPS_256.06' if file=='SLPS_256.06' else ROOT/'extracted/jp/archives/ROOT'/members[file]['path']
   binary[file]=p.read_bytes()
  return binary[file]
 def number(x):return int(x,0) if isinstance(x,str) else x
 entries={};unresolved=[];drift=[];metadata=[]
 for r in frozen['records']:
  assert hashlib.sha256((r['jp']+'\0'+r['target_en']).encode()).hexdigest()==r['pair_sha256']
  for ref in r['references']:
   spec=source(ref['source']);parts=ref['json_pointer'].strip('/').split('/');at=parts.index('target_en');node=spec;anc=[spec]
   for part in parts[:at]:node=node[int(part)] if isinstance(node,list) else node[part];anc.append(node)
   file=next((x.get('file',x.get('source_file',Path(x.get('source_path','')).name)) for x in reversed(anc) if isinstance(x,dict) and (x.get('file') or x.get('source_file') or x.get('source_path'))),None)
   ident=node.get('id',node.get('key',ref['key']));field=parts[at+1] if len(parts)>at+1 else None
   jp=node.get('jp',node.get('expected_jp',node.get('original_ja')))
   en=node['target_en']
   if field:jp=jp[field];en=en[field]
   if en!=r['target_en']:drift.append({'ru_id':r['id'],'source':ref['source'],'key':ref['key'],'type':'english_changed_reference_only'})
   if jp!=r['jp']:raise ValueError(('JP metadata changed',r['id'],ref))
   kind='message';offset=None;refs=[]
   if field and 'fields' in node:
    record=node['fields'][field];offset=record['offset'];refs=[record['pointer_offset']];ident=f'{node["key"]}.{field}';kind='item_'+field
   elif str(ident).startswith('MES_') and (file,ident) in mes:
    record=mes[file,ident];offset=record['text_offset'];refs=[record['text_pointer_offset']]
   elif 'pointer_offsets' in node and 'offset' in node:
    offset=node['offset'];refs=node['pointer_offsets'];kind='document' if 'documents' in parts else 'inventory_help' if file=='IMENU.BIN' else 'inventory_message' if file=='SLPS_256.06' else 'unmarked'
   elif 'jp_offset' in node and 'pointer_offset' in node:
    offset=node['jp_offset'];refs=[node['pointer_offset']];ident=f'MCMENU_CARD_{node["index"]:02d}';kind='memory_card'
   elif ref['source']=='translation/scenes/news_bulletins.json':
    offset=number(node['offset']);refs=[0x2dc044+32*spec['entries'].index(node)];kind=node['kind']
   elif any(part in parts for part in ('proposed_place_terms','proposed_terms','name_proposals')):
    metadata.append({'ru_id':r['id'],'source':ref['source'],'key':ident,'reason':'lexicon_context_only; not an independent game record'});continue
   elif 'related_translated_record' in node:
    metadata.append({'ru_id':r['id'],'source':ref['source'],'key':ident,'reason':'context_only_world_prop; no proven pointer field'});continue
   else:
    unresolved.append({'ru_id':r['id'],'source':ref['source'],'json_pointer':ref['json_pointer'],'key':ident,'file':file,'node_keys':list(node)});continue
   offset=number(offset);refs=[number(x) for x in refs];raw=data(file);expected=r['jp'].encode('cp932')+b'\0'
   if raw[offset:offset+len(expected)]!=expected:raise ValueError(('JP string differs at resource',r['id'],file,hex(offset)))
   base=0xfef80 if file=='SLPS_256.06' else struct.unpack_from('<I',raw,8)[0]
   for pointer in refs:
    if pointer%4 or struct.unpack_from('<I',raw,pointer)[0]!=base+offset:raise ValueError(('Invalid pointer field',file,hex(pointer),r['id']))
   if file=='MCMENU.BIN':kind='memory_card'
   key=(file,offset,tuple(refs),r['id'])
   if key not in entries:entries[key]={'file':file,'id':str(ident),'offset':offset,'pointer_offsets':refs,'expected_jp':r['jp'],'ru_source_id':r['id'],'kind':kind,'provenance':[]}
   entry=entries[key]
   if kind!='message':entry['kind']=kind
   entry['provenance'].append({'source':ref['source'],'json_pointer':ref['json_pointer']})
 result={'schema_version':1,'language':'ru','scope':'Prepared banquet/initial escape source package, including associated items/shared UI candidates; availability not inferred from byte order.','source_catalog_sha256':hashlib.sha256((ROOT/'translation/ru/chapter1_sources.json').read_bytes()).hexdigest(),'entries':list(entries.values()),'source_hashes':{file:hashlib.sha256(raw).hexdigest() for file,raw in binary.items()}}
 report={'addressed_entries':len(entries),'represented_ru_ids':len({x['ru_source_id'] for x in entries.values()}),'by_file':dict(collections.Counter(x['file'] for x in entries.values())),'by_kind':dict(collections.Counter(x['kind'] for x in entries.values())),'unresolved':unresolved,'context_only':metadata,'english_drift':drift}
 return result,report

def main():
 p=argparse.ArgumentParser();p.add_argument('--freeze',action='store_true');args=p.parse_args();result,report=catalog()
 dump(ROOT/'analysis/ru/chapter1_address_audit.json',report)
 if args.freeze:
  out=ROOT/'translation/ru/chapter1_source_records.json'
  if out.exists():raise ValueError('Frozen RU addresses already exist; review before replacing')
  if report['unresolved']:raise ValueError('Unresolved address provenance; inspect audit first')
  dump(out,result)
 print(json.dumps({k:v for k,v in report.items() if k not in ('unresolved','english_drift','context_only')},ensure_ascii=False))
 print('Unresolved:',len(report['unresolved']),'context only:',len(report['context_only']),'EN drift:',len(report['english_drift']))
if __name__=='__main__':main()
