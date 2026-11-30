"""Read-only EN segmentation inventory; no ISO or existing translations edited."""
import hashlib
import json
import struct
from collections import Counter,defaultdict
from pathlib import Path

from check_unmarked_text import structural_records
from find_text import cstring

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'analysis/segmentation'


def read(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8'))


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    plan=read('translation/plan/segments.json');definitions=plan['segments']
    segments={d['id']:dict(d,mes=[],unmarked=[],elf_records=[],item_candidates=[],item_definitions=[],name_fields=[],context_links=[]) for d in definitions}
    owners={}
    for d in definitions:
        for file in d['files']:
            if file in owners:raise ValueError(f'Duplicate file scope: {file}')
            owners[file]=d['id']
    jp=read('analysis/text/jp_messages.json');us=defaultdict(list)
    for row in read('analysis/text/undub_messages.json'):us[row['file'],row['id']].append(row)
    prepared=read('analysis/chapter1/prepared_mes.json')
    covered_mes={(r['file'],r['id']) for r in prepared}
    spec=read('build/build_spec.json')
    covered_refs={(e['file'],ref) for e in [*spec['entries'],*spec['executable_entries']] for ref in e['pointer_offsets']}
    for key in covered_mes:
        if key not in {(r['file'],r['id']) for r in jp}:raise ValueError('Prepared MES outside original catalog')
    for row in jp:
        key=row['file'],row['id']
        if key in covered_mes:continue
        if row['file'] not in owners:raise ValueError(f'MES has no segment: {key}')
        counterpart=us.get(key,[])
        segments[owners[row['file']]]['mes'].append(dict(row,jp=row['text'],
            source_en=counterpart[0]['text'] if len(counterpart)==1 else None,
            source_en_pair_status='unique_file_and_id_candidate_not_reviewed' if len(counterpart)==1 else 'missing_or_ambiguous'))
    manifest=read('manifests/jp.json');hashes={r['path']:r['sha256'] for r in manifest['archives']['ROOT']}
    source_data={};unmarked=[]
    folder=ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'
    for path in sorted(folder.glob('*.BIN')):
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=hashes['OVERLAY/DISC/'+path.name]:raise ValueError(f'Source hash differs: {path.name}')
        source_data[path.name]=data
        if data[:4]!=b'MWo3':continue
        for row in structural_records(data,path.name):
            row['classification_status']='structural_record_candidate_not_runtime_proof'
            row['source_cstring_boundary']=row['offset']>0 and data[row['offset']-1]==0
            unmarked.append(row)
            if (path.name,row['record_offset']+4) in covered_refs:continue
            if path.name not in owners:raise ValueError(f'Unmarked candidate has no segment: {path.name}')
            segments[owners[path.name]]['unmarked'].append(row)
    elf_path=ROOT/'extracted/jp/disc/SLPS_256.06';elf=elf_path.read_bytes()
    expected=next(r['sha256'] for r in manifest['disc'] if r['path']=='SLPS_256.06')
    if hashlib.sha256(elf).hexdigest()!=expected:raise ValueError('Original ELF differs')
    elf_records=[]
    for record in range(0x2c0000,len(elf)-31,4):
        flags,pointer,ident=struct.unpack_from('<III',elf,record)
        if flags&0xff000000!=0x01000000 or ident:continue
        offset=pointer-0xfef80
        try:text,raw=cstring(elf,offset)
        except (ValueError,UnicodeError):continue
        if not text or any(ord(c)<32 and c!='\n' for c in text):continue
        row=dict(file='SLPS_256.06',key=f'SLPS_256.06:record@0x{record:08X}',record_offset=record,
                 offset=offset,pointer_offsets=[record+4],jp=text,jp_raw_hex=raw.hex(),record_flags=flags,
                 classification_status='candidate_includes_possible_debug_placeholders_or_false_positives',
                 source_cstring_boundary=offset>0 and elf[offset-1]==0)
        elf_records.append(row)
        if ('SLPS_256.06',record+4) in covered_refs:continue
        segment='G03'
        for d in definitions:
            if any(a<=record<b for a,b in d.get('elf_record_ranges',[])):
                segment=d['id'];break
        segments[segment]['elf_records'].append(row)
    # Item model occurrence is evidence for triage, never a grant/unlock proof.
    all_items=read('analysis/items/global_catalog.json')['items']
    covered_ids={e['id'] for e in spec['executable_entries']}
    lower_data={file:data.lower() for file,data in source_data.items() if file.startswith(('M1_','M2_','M3_','M4_','M5_','M6_','AREA'))}
    model_ids=defaultdict(list)
    for item in all_items:model_ids[item['jp']['model']['text'].casefold()].append(item['item_id'])
    for item in all_items:
        missing=[field for field in ('name','description') if f'{item["key"]}.{field}' not in covered_ids]
        if not missing:continue
        model=item['jp']['model']['text'];evidence=[]
        if model and model.isascii():
            needle=model.lower().encode('ascii')
            for file,data in lower_data.items():
                offset=data.find(needle)
                if offset>=0:
                    evidence.append(dict(file=file,offset=offset,segment=owners.get(file,'CURRENT'),
                                         evidence_type='model_string_presence_only_not_item_availability'))
        segments['G04']['item_definitions'].append(dict(key=item['key'],item_id=item['item_id'],remaining_fields=missing,
            model=model,jp={f:item['jp'][f]['text'] for f in missing},resource_candidates=evidence,
            shared_model_item_ids=model_ids[model.casefold()],routing_status='requires_item_ID_and_scene_binding'))
        for ident in {r['segment'] for r in evidence}:
            if ident in segments and segments[ident]['category']=='story':
                segments[ident]['item_candidates'].append(item['item_id'])
    for character in read('analysis/names/character_tables.json'):
        row=character.get('jp')
        if not row:continue
        for index,field in enumerate(('display','surname','given')):
            ident=f'CHAR_{character["id"]:03d}.{field}'
            if ident in covered_ids:continue
            segments['G05']['name_fields'].append(dict(id=ident,character_id=character['id'],field=field,jp=row[field],
                offset=row['string_offsets'][index],pointer_offset=row['table_offset']+8+index*4,
                status='needs_role_or_name_review_preserve_disclosure'))
    # Same ID in several files may be an intersecting scene. Do not merge it
    # mechanically: JP text and runtime context can differ.
    aliases=defaultdict(list)
    for row in jp:aliases[row['id']].append(row)
    links=[]
    for ident,rows in aliases.items():
        if len(rows)<2:continue
        groups=sorted({owners.get(r['file'],'CURRENT') for r in rows})
        if len(groups)<2:continue
        link=dict(id=ident,segments=groups,files=[r['file'] for r in rows],jp_identical=len({r['text'] for r in rows})==1)
        links.append(link)
        for group in groups:
            if group in segments:segments[group]['context_links'].append(link)
    summary=[]
    for ident,segment in segments.items():
        segment['item_candidates']=sorted(set(segment['item_candidates']))
        counts=dict(mes=len(segment['mes']),unmarked_candidates=len(segment['unmarked']),elf_candidates=len(segment['elf_records']),
                    item_definitions=len(segment['item_definitions']),item_fields=sum(len(r['remaining_fields']) for r in segment['item_definitions']),
                    name_fields=len(segment['name_fields']),resource_item_candidates=len(segment['item_candidates']))
        segment['counts']=counts
        segment['ordering_note']='Source offsets/IDs are lookup order, not dialogue order; group complete conversations before translation.'
        save(OUT/'segments'/f'{ident}.json',segment)
        summary.append(dict(id=ident,title=segment['title'],category=segment['category'],files=segment['files'],**counts))
    mes_keys=[(r['file'],r['id']) for s in segments.values() for r in s['mes']]
    expected_keys={(r['file'],r['id']) for r in jp}-covered_mes
    if len(mes_keys)!=len(set(mes_keys)) or set(mes_keys)!=expected_keys:raise ValueError('Remaining MES coverage differs')
    total=Counter()
    for row in summary:
        for field in ('mes','unmarked_candidates','elf_candidates','item_definitions','item_fields','name_fields'):total[field]+=row[field]
    expected_unmarked=sum((r['file'],r['record_offset']+4) not in covered_refs for r in unmarked)
    expected_elf=sum(('SLPS_256.06',r['record_offset']+4) not in covered_refs for r in elf_records)
    if total['unmarked_candidates']!=expected_unmarked or total['elf_candidates']!=expected_elf:raise ValueError('Candidate coverage differs')
    result=dict(language='en',segments=summary,totals=dict(total),source_mes=len(jp),prepared_mes=len(covered_mes),
                structural_unmarked_total=len(unmarked),structural_unmarked_in_current_build=len(unmarked)-expected_unmarked,
                unique_source_hashes={file:hashlib.sha256(data).hexdigest() for file,data in source_data.items()},
                limitations=['Structural candidates require classification; include possible unused/debug records.',
                             'Global ELF records, item fields and name fields are different inventories; totals must not be added as unique physical strings.',
                             'Model presence is not runtime availability; items are routed into their scene segment before its build.',
                             'Other formats and textures are not covered by these counts; textures remain deferred.'],
                coverage_verified=True,iso_written=False)
    save(OUT/'summary.json',result);save(OUT/'shared_mes_ids.json',links)
    save(OUT/'unmarked_inventory.json',unmarked);save(OUT/'elf_unmarked_inventory.json',elf_records)
    print(json.dumps(dict(segments=len(summary),story_segments=sum(s['category']=='story' for s in summary),totals=dict(total),cross_segment_links=len(links),coverage_verified=True,iso_written=False)))


if __name__=='__main__':main()
