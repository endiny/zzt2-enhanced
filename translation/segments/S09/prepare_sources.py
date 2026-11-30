"""Reproduce source-only S09 drafts. Do not run after external edits without merging them."""
import json,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'));sys.path.insert(0,str(HERE))
from catalog_choice_menus import audit_file
from drafts import M03,M04,UNMARKED,REASONS
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def save(p,v):(HERE/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
ITEMS={
539:('Baseball Cap',"A cap with a popular baseball team's logo.",'US опускает人気; восстановлено, удачное имя сохранено.'),
629:('Shoes','Elegant custom-made shoes that keep your feet from tiring easily.','JPおくつ не подтверждает форму US Flat Loafers; описание сохраняет элегантность, индивидуальное изготовление и отсутствие быстрой усталости.'),
421:("Santa's Boot Compass","A compass shaped like Santa Claus's boot, filled with lots of candy gifts.",'JP именно靴, не US stocking; восстановлены форма и подарочные сладости.'),
422:('Christmas Cake Compass','A compass shaped like a Christmas shortcake made with plenty of fresh, pesticide-free strawberries.','US fruitcake/holiday treat меняет тип; восстановлены Christmas shortcake, свежие ягоды, отсутствие пестицидов и щедрое количество.')}
def group(f,n):
    if f=='M2_03_00.BIN':
        if n in [125,126,127,128,129,130,141,131,132]:return 'M2_03_passersby_recognize_fugitive'
        if n in [10,11,183,13,14,184,16,15]:return 'M2_03_police_search'
        if 142<=n<=182:return 'M2_03_interrogation_branches'
        return 'M2_03_pursuit'
    if n in [318,319,220,221,222,223,361,362,363,364,365,366,367,368,369,370,373,374,375,376,344,345]:return 'M2_04_meeting_and_water_escape'
    if n in [10,300,12,21,258,22,13,377,456,379,457,380,381,313,350,351,352,353]:return 'M2_04_police_and_introductions'
    if n in [259,260,455] or 382<=n<=432:return 'M2_04_brother_story_and_investigation'
    if n in [240,454,241,348,243,335,244,453,245,246,247,433,248,458,298,317,459,251,255,252,253,254]:return 'M2_04_hide_and_cross'
    return 'M2_04_rescue_or_surrender_branches'
def main():
    q=read('analysis/segmentation/segments/S09.json');files=q['files']
    tables={f:{k:v.replace('\\n','\n') for k,v in [s.split('|',1) for s in txt.splitlines()]} for f,txt in zip(files,[M03,M04])}
    jp={(r['file'],r['id']):r for r in read('analysis/text/jp_messages.json')};us={(r['file'],r['id']):r for r in read('analysis/text/undub_messages.json')}
    groups={}
    for r in q['mes']:
        f=r['file'];n=int(r['id'].split('_')[-2]);part='03' if f==files[0] else '04';a=jp[f,r['id']];b=us.get((f,r['id']));t=tables[f][f'{n:03}']
        reason=REASONS.get((part,n),'US сохранён: смысл/тон совпадают с JP.' if b and t==b['text'] else 'Сохранены JP смысл/тон, полные обращения и порядок команд; естественная редактура без нового события/мотива.')
        groups.setdefault(group(f,n),[]).append(dict(file=f,id=r['id'],jp=r['jp'],source_en=b['text'] if b else None,source_en_record=b,jp_record=a,target_en=t,reason=reason,speaker='unknown_unless_context_explicit',branch_status='thematic_group_not_execution_order',meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_only',questions=['Контекстお疲れさん как приветствия уточнить в сцене; рабочий вариант не универсальный шаблон.'] if part=='04' and n==352 else [],build_status='not_integrated',runtime_verified=False))
    assert sum(map(len,groups.values()))==189
    save('scene.json',dict(scene_id='S09_M2_pursuit_and_investigation',segment='S09',source_files=files,status='draft',layout_status='unwrapped_full_text_needs_window_binding',runtime_verified=False,context_notes=['Полные тематические разговоры, выборы и реакции; не доказанный порядок исполнения. См. context.md.','Оригинальные PIL/PIF идут в JP-порядке с пробелом, US перестановка не копируется.'],groups=[dict(key=k,entries=v) for k,v in groups.items()]))
    audits=[audit_file(f) for f in files];save('choice-evidence.json',dict(files=audits))
    choice_keys={f"{a['file']}:record@0x{o['record_offset']:08X}" for a in audits for c in a['resolved'] for o in c['options']}
    uts=[s.replace('\\n','\n') for s in UNMARKED.splitlines()];assert len(uts)==len(q['unmarked'])==102
    entries=[dict(r,source_file=r['file'],source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',target_en=t,reason='Прямой полный перевод JP; US-пара по одинаковому смещению не предполагается. Новости/имена сверены с проектными чтениями; скрытое сокращение ради размера не выполнялось.',classification='choice_option' if r['key'] in choice_keys else 'dialogue_news_or_inspection_structural_candidate',meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_only',questions=[],build_status='not_integrated',runtime_verified=False) for r,t in zip(q['unmarked'],uts)]
    save('unmarked.json',dict(segment='S09',source_files=files,status='draft',entries=entries,choice_groups=[dict(file=a['file'],call_offset=c['call_offset'],option_keys=[f"{a['file']}:record@0x{o['record_offset']:08X}" for o in c['options']],proof=c['proof']) for a in audits for c in a['resolved']],unresolved_calls=[c for a in audits for c in a['unresolved']],layout_status='unwrapped_full_text_needs_window_binding'))
    catalog=read('analysis/items/global_catalog.json')['items'];raws={f:(ROOT/f'extracted/jp/archives/ROOT/OVERLAY/DISC/{f}').read_bytes().lower() for f in files}
    all_ids={r['item_id'] for r in catalog if any(r['jp']['model']['text'].lower().encode('ascii') in raw for raw in raws.values())}
    new=[]
    for r in catalog:
        if r['item_id'] not in ITEMS:continue
        a,b=r['jp'],r['source_en'];name,desc,reason=ITEMS[r['item_id']]
        new.append(dict(key=r['key'],item_id=r['item_id'],global_table_index=a['index'],category=a['category'],model=a['model']['text'],model_source_files=[f for f in files if a['model']['text'].lower().encode('ascii') in raws[f]],source_path='extracted/jp/disc/SLPS_256.06',record_offset=a['record_offset'],jp={f:a[f]['text'] for f in ['name','description']},source_en={f:b[f]['text'] for f in ['name','description']},jp_record=a,source_en_record=b,source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=b['record_offset'],fields={f:dict(offset=a[f]['offset'],pointer_offset=a[f]['pointer_offset'],source_en_offset=b[f]['offset'],source_en_pointer_offset=b[f]['pointer_offset']) for f in ['name','description']},target_en=dict(name=name,description=desc),reason=reason,availability_status='model_candidate',meaning_status='draft',field_meaning_status=dict(name='draft',description='draft'),author_meaning_status='checked_against_JP',build_status='not_integrated',runtime_verified=False))
    deps=[]
    for src in ['translation/chapter1/items_catalog.json','translation/chapter1/resource_item_candidates.json','translation/segments/S02/items.json']:
        for r in read(src)['items']:
            if r['item_id'] in all_ids-ITEMS.keys():deps.append(dict(key=r['key'],source=src,target_en=r['target_en'],availability_status='model_candidate_in_S09_no_pickup_proof'))
    assert len(deps)==22 and len({r['key'] for r in deps})==22
    save('items.json',dict(schema_version=1,segment='S09',items=new,documents=[],inventory_ui=[],external_item_dependencies=deps,scope='Four new model candidates and22external definitions, including S02FurCape. Model presence is not grant proof.',open_questions=['Pocket warmer theft/gift and general notifications require exact-ID/context binding.','Shutter handle interaction, cash register and storage/common UI remain dependencies to trace.','No readable document among assigned models; other document dispatch is not excluded.']))
    hashes=[]
    for e in ['jp','undub']:
        for p in [*[f'extracted/{e}/archives/ROOT/OVERLAY/DISC/{f}' for f in files],f'extracted/{e}/disc/'+('SLPS_256.06' if e=='jp' else 'SLUS_215.01')]:hashes.append(dict(path=p,sha256=hashlib.sha256((ROOT/p).read_bytes()).hexdigest()))
    save('source-hashes.json',hashes)
    save('manifest.json',dict(segment='S09',scene_sources=['translation/segments/S09/scene.json'],unmarked_sources=['translation/segments/S09/unmarked.json'],item_source='translation/segments/S09/items.json',source_files=files,required_item_keys=[r['key'] for r in new],required_document_keys=[],required_inventory_ui_keys=[],expected_queue_item_keys=[f'ITEM_{n:04}' for n in q['item_candidates']],external_item_dependencies=[r['key'] for r in deps],status='draft',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_hashes='translation/segments/S09/source-hashes.json',open_checks=['Independent full JP review, English editorial pass and JP recheck of edits.','Shintomi Pharmaceuticals/new news name readings are project proposals.','Source/item/command checks do not prove actual windows or played branches.','Actual pickup/use/read dispatch, common theft/warming messages and documents require binding.','Current2067defaults_only_v1 belongs to another engine task; no S09 integration.']))
    save('binding_questions.json',dict(segment='S09',questions=[dict(keys=['M2_04_00.BIN:record@0x0005DCA0','M2_04_00.BIN:record@0x0005DCC0','M2_04_00.BIN:record@0x0005DD00'],status='warmer_theft_or_gift_exact_ID_pending',evidence='JP names warmer and stolen/missing object reactions. ITEM0051 model is present, but grant/steal ID not traced.'),dict(keys=['M2_04_00.BIN:record@0x0005DAE0','M2_04_00.BIN:record@0x0005DB20'],status='crank_handle_exact_ID_pending',evidence='JP names handle/opening machine; no grant/use request binding established.'),dict(keys=['M2_04_00.BIN:record@0x0005E560','M2_04_00.BIN:record@0x0005E580'],status='cash_register_branches_common_notifications_pending',evidence='Open vs conscientious refusal is in JP; inventory acquisition/general UI not traced.')]))
if __name__=='__main__':main()
