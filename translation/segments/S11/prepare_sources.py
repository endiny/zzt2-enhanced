"""Prepare S11 drafts and exact-JP reuse evidence; no ISO writes."""
import json,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'));sys.path.insert(0,str(HERE))
from catalog_choice_menus import audit_file
from drafts import MES,UNMARKED,REASONS
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def save(p,v):(HERE/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def group(n):
    if n<=67 or n==197:return 'car_repair_and_search_branches'
    if n<=100:return 'person_search_and_direction_branches'
    if n<=128 or n==195:return 'reporter_research_and_key'
    if n<=156:return 'reporter_and_Aoyama_governor_connection'
    return 'Aoyama_secretary_conversation'
def main():
    q=read('analysis/segmentation/segments/S11.json');file=q['files'][0]
    jp={(r['file'],r['id']):r for r in read('analysis/text/jp_messages.json')};us={(r['file'],r['id']):r for r in read('analysis/text/undub_messages.json')}
    ts={k:v.replace('\\n','\n') for k,v in [r.split('|',1) for r in MES.splitlines()]};groups={}
    for r in q['mes']:
        n=int(r['id'].split('_')[-2]);a=jp[file,r['id']];b=us.get((file,r['id']));t=ts[f'{n:03}']
        reason=REASONS.get(n,'US сохранён: смысл и тон совпадают сJP.' if b and t==b['text'] else 'Сохранены JP смысл/тон/неуверенность, исходные имена и команды; разговорный английский без нового события.')
        groups.setdefault(group(n),[]).append(dict(file=file,id=r['id'],jp=r['jp'],source_en=b['text'] if b else None,jp_record=a,source_en_record=b,target_en=t,reason=reason,meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_only',speaker='unknown_unless_context_explicit',branch_status='thematic_group_not_execution_order',questions=['Пол/изображение искомого человека проверить; нейтральный they не добавляетUShe.'] if n in [76,82,84,87,89,91,93,96] else ['Агент повреждения машины не установлен; конкретного виновного без анимации не добавлено.'] if n==51 else [],build_status='not_integrated',runtime_verified=False))
    assert sum(map(len,groups.values()))==105
    save('scene.json',dict(scene_id='S11_restaurant_and_secretary',segment='S11',source_file=file,source_jp_file=f'extracted/jp/archives/ROOT/OVERLAY/DISC/{file}',source_en_file=f'extracted/undub/archives/ROOT/OVERLAY/DISC/{file}',status='draft',layout_status='unwrapped_full_text_needs_window_binding',runtime_verified=False,groups=[dict(key=k,entries=v) for k,v in groups.items()],context_notes=['См. context.md; тематическая группировка не доказывает исполнение/говорящих.','Переиспользование81точногоJP-дубляS04не заменяет независимую рецензиюS11.']))
    audit=audit_file(file);save('choice-evidence.json',audit)
    choice_keys={f"{file}:record@0x{o['record_offset']:08X}" for c in audit['resolved'] for o in c['options']}
    manual={int(k,16):v.replace('\\n','\n') for k,v in [s.split('|',1) for s in UNMARKED.splitlines()]}
    old_path='translation/segments/S04/unmarked.json';old=read(old_path);old_sha=hashlib.sha256((ROOT/old_path).read_bytes()).hexdigest();byjp={}
    for r in old['entries']:byjp.setdefault(r['jp'],[]).append(r)
    rows=[];reuse=[]
    for r in q['unmarked']:
        previous=byjp.get(r['jp'],[])
        if previous:
            assert len({x['target_en'] for x in previous})==1,'Conflicting EN on identical JP'
            o=previous[0];t=o['target_en'];reason='Переиспользован принятый EN точного JP-дубля S04; новые M2байты/flags/указатели остаются собственными.'
            evidence=dict(source=old_path,source_sha256=old_sha,source_key=o['key'],source_jp=o['jp'],source_target_en=o['target_en'])
            if r['record_offset']==0x2A2F0 and t=='What foods did I used to like...?':
                t='What foods did I use to like...?';reason='ТочныйJP-дубльS04, но исправлена грамматика did I use to вместо did I used to. Координатор уведомлён.'
            evidence['exact_target_reused']=t==o['target_en'];reuse.append(dict(key=r['key'],**evidence))
        else:t=manual[r['record_offset']];evidence=None;reason='Прямой полный перевод JP, связанные варианты/реакции сверены; US-пара не угадывается по смещению.'
        rows.append(dict(r,source_file=file,source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',target_en=t,reason=reason,reuse_evidence=evidence,classification='choice_option' if r['key'] in choice_keys else 'inspection_or_dialogue_structural_candidate',meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_only',questions=[],build_status='not_integrated',runtime_verified=False))
    assert len(rows)==122 and len(reuse)==81 and len(manual)==41
    save('unmarked.json',dict(segment='S11',source_file=file,status='draft',entries=rows,choice_groups=[dict(file=file,call_offset=c['call_offset'],option_keys=[f"{file}:record@0x{o['record_offset']:08X}" for o in c['options']],proof=c['proof']) for c in audit['resolved']],unresolved_calls=audit['unresolved'],layout_status='unwrapped_full_text_needs_window_binding'))
    save('reuse-evidence.json',dict(segment='S11',scope='81exactJPmatches toS04; allM2bindings retained; grammar corrections explicit.',entries=reuse))
    raw=(ROOT/f'extracted/jp/archives/ROOT/OVERLAY/DISC/{file}').read_bytes().lower();catalog=read('analysis/items/global_catalog.json')['items'];models={r['key']:r for r in catalog if r['jp']['model']['text'].lower().encode('ascii') in raw};deps=[]
    for src in ['translation/chapter1/resource_item_candidates.json','translation/segments/S01/items.json','translation/segments/S02/items.json','translation/segments/S04/items.json']:
        for r in read(src)['items']:
            if r['key'] in models:deps.append(dict(key=r['key'],source=src,target_en=r['target_en'],model_source_files=[file],model=models[r['key']]['jp']['model']['text'],availability_status='model_candidate_in_S11_no_pickup_proof'))
    assert len(deps)==len(models)==31 and len({r['key'] for r in deps})==31
    save('items.json',dict(schema_version=1,segment='S11',scope='All31model candidates are explicit external dependencies;25queue candidates included. No new definitions.',items=[],documents=[],inventory_ui=[],external_item_dependencies=deps,open_questions=['Aoyama restaurant vehicle key exactID/event binding unresolved; do not substitute brother-car keys143/207.','Shutter operation, pickups/common UI and read-dispatch unverified.']))
    hashes=[]
    for e in ['jp','undub']:
        for p in [f'extracted/{e}/archives/ROOT/OVERLAY/DISC/{file}',f'extracted/{e}/disc/'+('SLPS_256.06' if e=='jp' else 'SLUS_215.01')]:hashes.append(dict(path=p,sha256=hashlib.sha256((ROOT/p).read_bytes()).hexdigest()))
    save('source-hashes.json',hashes)
    save('manifest.json',dict(segment='S11',scene_sources=['translation/segments/S11/scene.json'],unmarked_sources=['translation/segments/S11/unmarked.json'],item_source='translation/segments/S11/items.json',required_item_keys=[],required_document_keys=[],required_inventory_ui_keys=[],expected_queue_item_keys=[f'ITEM_{n:04}' for n in q['item_candidates']],external_item_dependencies=[r['key'] for r in deps],status='draft',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_hashes='translation/segments/S11/source-hashes.json',open_checks=['Independent full JP review/English editorial pass; exactJP reuse is not automatic approval.','Person/photo gender and vehicle damage agency need source context/runtime.','Vehicle key/shutter exactID; common UI/read-dispatch/windows/buffers.','No S11integration in current2067 engine build.']))
    save('binding_questions.json',dict(segment='S11',questions=[dict(keys=['MES_02_07_00_127_EVE','MES_02_07_00_128_EVE','M2_07_00.BIN:record@0x00031A20'],status='restaurant_vehicle_key_exact_ID_pending',evidence='Key at register held by Aoyama; may be event state. Keys143/207refer to brother car, not proven same.'),dict(keys=['M2_07_00.BIN:record@0x00030780','M2_07_00.BIN:record@0x000307A0'],status='shutter_tool_exact_ID_pending',evidence='Dedicated tool implied, actual inventory ID not established.')]))
if __name__=='__main__':main()
