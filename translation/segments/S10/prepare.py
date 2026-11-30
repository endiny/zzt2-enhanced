"""S10 author package generation; no shared sources/builds are written."""
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from catalog_choice_menus import audit_file
from drafts import MES,UNMARKED,REASONS
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def write(p,d):(HERE/p).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
ITEM_DRAFTS={
174:('Potage Soup','A soup with tasty croutons that requires cooking.\nContinuously restores a little BT for a while.','JP potage/croutons, не US oatmeal-like porridge. Сохранены небольшое восстановление, длительность и готовка.'),
187:('Thermal Box (Empty)','A handy lunchbox for carrying hot food\nwhile keeping it warm.','Восстановлены пустота в имени и вид lunchbox; хороший смысл US сохранён.'),
501:('Afro Wig','A wig that lets you try out an afro with ease.','JP о возможности легко примерить стиль; US описывает массу кудрей вместо этой функции.'),
541:('Knitted Cap','A handmade hat\nwith plenty of care and feeling put into it.','Сохранены рукотворность, труд и чувства; US must have been не добавлено.'),
505:('Duffle Coat','A coat made from soft material.','Название JP duffle coat, не US Cloth Jacket; описание сохранено.'),
521:('Handmade Sweater',"Handmade wool clothing for men,\nwith plenty of effort and heartfelt care put into it.",'Сохранены шерсть, мужчины и труд/душевность; не просто US must have been.'),
616:("Women's Tracksuit Top",'A women\'s tracksuit top\nthat is comfortable and easy to move in.','Сохранено движение/комфорт; jersey в US может неверно считываться как игровая майка.'),
623:('Workout Pants',"Women's workout pants\nthat are comfortable and easy to move in.",'Хорошее имя US сохранено; восстановлены свойства JP.'),
515:('Nose and Mustache Glasses','A party accessory that leaves\neveryone around the wearer cold.','Восстановлены нос/усы в имени и нарочитая шутка о холоде; US life of party меняет на противоположный смысл.'),
100:('Multipurpose Pliers','Large heavy-duty pliers\nthat can easily cut even thick iron wire.','Восстановлено万能 в имени, лёгкость реза/толстая проволока; US Wire Cutters сужает универсальность.'),
183:('Tire','A standard tire used on cars.','Хороший US сохранён, хвостовой пробел имени удалён.'),
196:('Small Opal',"An opal, though it's too small\nto really tell.",'Сохранена слегка комическая констатация JP: всё же опал, хотя не разглядеть.'),
188:('Portable Gas Stove','A gas stove you can warm yourself with anywhere,\nas long as you can light it.','JP описывает необходимость зажечь и возможность согреться; US working/propane не добавлены. ガ в имени — сокращение gas, требует общей сверки стиля имён.'),
424:('Frogman Compass','An amphibious compass shaped like the\nTP-2M Frogman from R-TYPE FINAL.','Восстановлены точная модель/игра/амфибийность. TP-2M — имя модели, не сокращение температуры; BT-замена неприменима.'),
425:('Piglet Compass','A compass shaped like a friendly,\nfast-growing piglet.','Хороший US сохранён по смыслу.'),
426:('Snowflake Compass','A compass shaped like a snowflake,\na fleeting jewel of water forming a beautiful hexagon.','Восстановлены эфемерность, водяная драгоценность и шестиугольник; US сокращает их.'),
427:('Baby Compass','A baby-shaped compass\nthat keeps crawling north.','Восстановлено движение на север, опущенное US.'),
433:('Yosenabe Compass','A hot-pot compass giving off delicious-looking steam.\nThe side with the ponzu sauce points north.','Ponzu, не соевый соус US; восстановлен пар. Yosenabe — рабочее написание よせ鍋.'),
}
def main():
    q=read('analysis/segmentation/segments/S10.json');jc={(x['file'],x['id']):x for x in read('analysis/text/jp_messages.json')};uc={(x['file'],x['id']):x for x in read('analysis/text/undub_messages.json')}
    assert len(MES)==len(q['mes'])==166
    assert len(UNMARKED)==len(q['unmarked'])==126
    paths=[]
    for file,sections in [('M2_05_00.BIN',[('rescue_handoff_and_aoyama_reactions',0,25),('document_woman_and_bridge',25,33),('detective_branches',33,51),('paper_bag_woman',51,69)]),('M2_06_00.BIN',[('arrival_threat_and_lookout_choices',69,101),('music_box_and_stolen_clue',101,121),('identity_guesses_and_reactions',121,143),('clue_misremembering_puns_and_dam',143,166)])]:
        groups=[]
        for name,start,end in sections:
            rows=[]
            for i in range(start,end):
                x=q['mes'][i];j=jc[x['file'],x['id']];u=uc.get((x['file'],x['id']))
                rows.append(dict(id=x['id'],file=x['file'],jp=x['jp'],source_en=u['text'] if u else None,target_en=MES[i],reason=REASONS.get(i,'Смысл JP сверён автором; хороший US сохранён, обращения/паузы/команды приведены к JP.'),
                    speaker='unknown',branch_status='thematic_group_not_execution_order',questions=[],meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',jp_record=j,source_en_record=u,
                    source_en_pair_status='unique_file_and_full_mes_id_compared_by_author',build_status='not_integrated',runtime_verified=False))
            groups.append(dict(key=name,entries=rows))
        name='scene_bridge.json' if file=='M2_05_00.BIN' else 'scene_apartment.json';paths.append('translation/segments/S10/'+name)
        write(name,dict(scene_id='S10_'+file,segment='S10',source_file=file,source_jp_file='extracted/jp/archives/ROOT/OVERLAY/DISC/'+file,source_en_file='extracted/undub/archives/ROOT/OVERLAY/DISC/'+file,status='draft',layout_status='unwrapped_full_text_not_in_build',runtime_verified=False,groups=groups,
            context_notes=['Thematic groups are not execution proof.', 'Full JP PIL/PIF order retained, without US reordered names.', 'Aoyama follows glossary; unnamed white-coat man and paper-bag woman are not named early.',
                'MES208 leads to alternative guesses; full guesses also remain independently in unmarked choices.', 'MES240 starts an unfinished quote with alternative recollections; pun258 explained via fuku in English.']))
    audits=[audit_file(f) for f in q['files']];opts={(c['file'],o['record_offset']) for a in audits for c in a['resolved'] for o in c['options']};ur=[]
    for i,x in enumerate(q['unmarked']):
        y=dict(x);y.update(target_en=UNMARKED[i],source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',reason='Прямой перевод JP с авторской сверкой связных разговоров/ветвей. US-пара не установлена.',
            classification='choice_option' if (x['file'],x['record_offset']) in opts else ('choice_option_candidate' if x['record_flags']==0x102ffff else 'look_or_dialogue_or_interaction_candidate'),meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',build_status='not_integrated',runtime_verified=False,questions=[])
        if not x['jp'].strip():y['source_blank_intentionally_preserved']=True
        if i==91:y['questions']=['Prelude to Nameless Memories is a project translation of the displayed title, not official soundtrack metadata.']
        if i==98:y['questions']=['Riddle wording preserved; do not replace sky/bottom with a guessed gameplay solution before source context is bound.']
        ur.append(y)
    write('unmarked.json',dict(segment='S10',source_files=q['files'],status='draft',layout_status='unwrapped_full_text_not_in_build',entries=ur,
        choice_groups=[dict(file=c['file'],call_offset=c['call_offset'],option_keys=[f"{c['file']}:record@0x{o['record_offset']:08X}" for o in c['options']],proof=c['proof'],runtime_verified=False) for a in audits for c in a['resolved']],unresolved_choice_calls=[c for a in audits for c in a['unresolved']]))
    write('choice_audit.json',dict(files=audits,limitation='Static direct calls only; no runtime approval.'))
    items=[]
    for x in read('analysis/items/global_catalog.json')['items']:
        if x['item_id'] not in ITEM_DRAFTS:continue
        a,b,reason=ITEM_DRAFTS[x['item_id']]
        items.append(dict(key=x['key'],item_id=x['item_id'],global_table_index=x['jp']['index'],category=x['jp']['category'],model=x['jp']['model']['text'],source_path='extracted/jp/disc/SLPS_256.06',record_offset=x['jp']['record_offset'],
            jp={f:x['jp'][f]['text'] for f in ('name','description')},source_en={f:x['source_en'][f]['text'] for f in ('name','description')},source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=x['source_en']['record_offset'],
            fields={f:dict(offset=x['jp'][f]['offset'],pointer_offset=x['jp'][f]['pointer_offset'],source_en_offset=x['source_en'][f]['offset'],source_en_pointer_offset=x['source_en'][f]['pointer_offset'],jp_raw_hex=x['jp'][f]['raw_hex'],source_en_raw_hex=x['source_en'][f]['raw_hex']) for f in ('name','description')},
            source_bindings=x,target_en=dict(name=a,description=b),reason=reason,availability_status='model_candidate',model_files=[f for f in q['files'] if x['jp']['model']['text'].lower().encode('ascii') in (ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/f).read_bytes().lower()],
            meaning_status='draft',field_meaning_status=dict(name='draft',description='draft'),author_check_status='jp_compared_by_author_not_independent',build_status='not_integrated',runtime_verified=False,open_checks=['Model does not prove pickup/use/read ID.', 'Inventory/list/equipment/description window metrics unknown.']))
    write('items.json',dict(schema_version=1,segment='S10',scope='18new model candidates,36fields;8existing candidates and MusicBox card are external dependencies.',items=items,documents=[],document_status='MusicBox card candidate is external S08; clue paper is translated in unmarked records. No additional assigned read definitions.'))
    dep={2:[176,534],4:[180,181,182,634],6:[554],8:[66]};external=[dict(key=f'ITEM_{i:04d}',source=f'translation/segments/S{n:02d}/items.json',availability_status='model_candidate',binding_status='grant_use_unconfirmed') for n,ids in dep.items() for i in ids]
    src=[f'extracted/{ed}/archives/ROOT/OVERLAY/DISC/{f}' for ed in ('jp','undub') for f in q['files']]+['extracted/jp/disc/SLPS_256.06','extracted/undub/disc/SLUS_215.01'];hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in src}
    write('manifest.json',dict(segment='S10',scene_sources=paths,unmarked_sources=['translation/segments/S10/unmarked.json'],item_source='translation/segments/S10/items.json',status='draft_author_complete_independent_review_pending',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_sha256=hashes,
        required_item_keys=[x['key'] for x in items],required_document_keys=[],external_item_dependencies=external,external_document_dependencies=[dict(key='ITEM_0066:read',source='translation/segments/S08/items.json',binding_status='content_candidate_read_dispatch_unconfirmed')],counts=dict(mes=166,unmarked=126,item_candidates=18,item_fields=36,documents=0),
        open_checks=['Independent JP review and separate English editorial pass.', 'Actual item grants/use, fence/pliers, tire/car, stove/cooking and inventory notifications.', 'Exact window profiles, dynamic names and riddle/song-title display.', 'Fuku pun renders original wordplay explicitly; confirm tone and layout without cutting sense.', 'Shintomi Pharmaceuticals proposed with S09; new item/song-title terms need glossary acceptance.', 'External ISO2067 defaults_only_v1 does not integrate S10 or prove new runtime behavior.']))
if __name__=='__main__':main()
