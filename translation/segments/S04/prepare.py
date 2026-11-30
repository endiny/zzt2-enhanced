"""S04 package generator. Targets are explicit in drafts.py; never modifies builds."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from catalog_choice_menus import audit_file
from drafts import MES, UNMARKED, REASONS

def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def write(p,d):(HERE/p).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

ITEM_DRAFTS={
53:('Geo Noodles','A Geo City completion souvenir that requires cooking.\nRestores BT continuously for a while.','US Geo Treat изменяет название; сохранены記念/調理/постепенное восстановление.'),
180:('Curry','A spicy curry that requires cooking.\nRestores large amounts of BT continuously for a while.','US добавляет beef в названии; восстановлена интенсивность回復.'),
181:('Beef Stew','A melt-in-your-mouth stew that requires cooking.\nPrevents BT loss for a long time.','Хороший смысл US сохранён; とろけるうまさ передано естественным оборотом.'),
182:('Hamburg Steak','A juicy hamburg steak that requires cooking.\nPrevents BT loss for a while.','ハンバーグ — мясная котлета/стейк; не приписан хлеб hamburger US. Рабочий термин, требуется общая сверка.'),
504:('Helmet','A helmet that cushions impacts to the head.','Сохранено смягчение удара; US sturdy не добавлено.'),
549:('Down Jacket','A light, warm jacket made with a\ngenerous amount of waterfowl feathers.','Хороший US сохранён, убран хвостовой пробел имени.'),
600:('Red Coat',"A light, warm women's coat\nmade of 100% wool.",'Восстановлен красный цвет имениJP; хороший смысл описания US сохранён.'),
607:('Leopard-Print Coat',"A wild-looking women's coat with a leopard print.\nPopular with a certain crowd.",'Восстановлены豹柄 и特定の人に好評; US стирает тип рисунка и популярность.'),
608:('Santa Outfit',"A women's top modeled after Santa Claus,\nworn to Christmas parties.",'Восстановлен образ Санты и применение; не только festive US.'),
609:('Waitress Uniform','A formal uniform worn by waitresses\nthat is easy to move in.','Восстановлено formal и動きやすい вместо одного comfortable.'),
619:('Pencil Skirt','A skirt worn by waitresses\nthat tapers toward the hem.','Tight Skirt US допускает буквальное тесный; JP описывает сужение подола. Рабочая редакция названия.'),
625:('Santa Skirt',"A women's skirt modeled after Santa Claus,\nworn to Christmas parties.",'模した — стилизация под Санту, не изображение на ткани US.'),
634:('Sneakers',"Casual women's shoes\nwith a cute, coordinated design.",'Сохранены casual иまとまった; US повторяет cute/pretty.'),
635:('Santa Boots',"Jolly-looking women's boots\nlike those worn by Santa Claus.",'JP указывает Санту и幸せそう; Mrs. Clause US не перенесено.'),
535:('Cat Ears','An adorably cute party accessory\nwith a passionate following among certain fans.','Восстановлены熱狂的ファン и萌える; good cute US сохранено как смысловая часть, не опущена фанатская характеристика.'),
132:('Jack','A tool inserted into a gap\nto force it wider.','JP описывает раздвигание щели, US даёт общее lifting heavy objects; восстановлено назначение оригинала.'),
249:('Portable Stove (Empty)','A portable stove you can warm yourself with\nonce a gas canister is fitted.','Восстановлены пустота в имени и暖まる; US добавляет конкретный propane.'),
411:('Potage Soup Compass',"A compass that conveys a dear person's heartfelt care,\nirresistible on a cold night. Help yourself!",'JP о тепле/заботе и подаче супа; US porridge неверно передаёт potage и опускает большую часть описания.'),
438:('Cucumber Compass',"Few people know that cucumbers, along with figs,\nare one of Tomisaka's local specialties.",'Восстановлены инжир, местная продукция Tomisaka и малоизвестность; US общее fruit не соответствует описанию.'),
454:('Curry Rice Compass','A compass shaped like day-old curry and rice.','Восстановлена特性二日目; US теряет второй день.'),
455:('Sea Urchin Compass','A compass shaped like a fresh purple sea urchin\nraised in the rough northern seas.','Восстановлены свежесть,ムラサキ и育った; notorious US не является характеристикой JP.'),
456:('Candle Compass','A compass that casts a romantic glow\nto set the mood on Christmas night.','Восстановлены Christmas night и実際の光を灯す; US сводит к дизайну.'),
}

def main():
    q=read('analysis/segmentation/segments/S04.json')
    jc={(x['file'],x['id']):x for x in read('analysis/text/jp_messages.json')}
    uc={(x['file'],x['id']):x for x in read('analysis/text/undub_messages.json')}
    assert len(MES)==len(q['mes'])==148,(len(MES),len(q['mes']))
    assert len(UNMARKED)==len(q['unmarked'])==139,(len(UNMARKED),len(q['unmarked']))
    groups=[]
    for name,start,end in [('first_name_permission',0,11),('fatigue_food_and_choices',11,49),('stepmother_confession_and_replies',49,104),('departure_waiting_and_return',104,116),('rubble_rescue_shared_with_S21',116,148)]:
        rows=[]
        for i in range(start,end):
            x=q['mes'][i];j=jc[x['file'],x['id']];u=uc.get((x['file'],x['id']))
            rows.append(dict(id=x['id'],file=x['file'],jp=x['jp'],source_en=u['text'] if u else None,target_en=MES[i],
                reason=REASONS.get(i,'Смысл JP сверён автором; хороший US сохранён, обращения/команды/паузы приведены к точному JP.'),
                speaker='unknown',branch_status='thematic_group_not_execution_order',questions=[],meaning_status='draft',
                author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',jp_record=j,source_en_record=u,
                source_en_pair_status='unique_file_and_full_mes_id_compared_by_author',build_status='not_integrated',runtime_verified=False))
        groups.append(dict(key=name,entries=rows))
    write('scene.json',dict(scene_id='S04_restaurant_food_confession_and_rescue',segment='S04',source_file='M1_05_01.BIN',
        source_jp_file='extracted/jp/archives/ROOT/OVERLAY/DISC/M1_05_01.BIN',source_en_file='extracted/undub/archives/ROOT/OVERLAY/DISC/M1_05_01.BIN',
        status='draft',layout_status='unwrapped_full_text_not_in_build',runtime_verified=False,groups=groups,
        context_notes=['Тематические группы не доказывают исполнение/говорящего.', 'First-name permission is explicit; Haruka variants stay distinct from Fujimiya variants.',
        'JP PL/PIL/PIF preserved per entry despite US PIF replacements.', 'Shared MES-ID with S21 retain M1_05_01 source bindings; S21 is context evidence only.']))
    audit=audit_file('M1_05_01.BIN');opts={o['record_offset'] for c in audit['resolved'] for o in c['options']};ur=[]
    s21=read('analysis/segmentation/segments/S21.json')
    shared_jp={x['jp']:[y for y in s21['unmarked'] if y['jp']==x['jp']] for x in q['unmarked']}
    for i,x in enumerate(q['unmarked']):
        y=dict(x);y.update(target_en=UNMARKED[i],source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',
            reason='Прямой перевод JP с авторской сверкой контекста. US-пара не установлена; равные смещения не используются.',
            classification='choice_option' if x['record_offset'] in opts else ('choice_option_candidate' if x['record_flags']==0x102ffff else 'look_or_dialogue_or_interaction_candidate'),
            meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',build_status='not_integrated',runtime_verified=False,questions=[],
            shared_jp_context_keys=[z['key'] for z in shared_jp[x['jp']]])
        ur.append(y)
    write('unmarked.json',dict(segment='S04',source_file='M1_05_01.BIN',status='draft',layout_status='unwrapped_full_text_not_in_build',entries=ur,
        choice_groups=[dict(file=c['file'],call_offset=c['call_offset'],option_keys=[f"{c['file']}:record@0x{o['record_offset']:08X}" for o in c['options']],proof=c['proof'],runtime_verified=False) for c in audit['resolved']],
        unresolved_choice_calls=audit['unresolved']))
    write('choice_audit.json',audit)
    items=[]
    for x in read('analysis/items/global_catalog.json')['items']:
        if x['item_id'] not in ITEM_DRAFTS:continue
        a,b,reason=ITEM_DRAFTS[x['item_id']]
        items.append(dict(key=x['key'],item_id=x['item_id'],global_table_index=x['jp']['index'],category=x['jp']['category'],model=x['jp']['model']['text'],
            source_path='extracted/jp/disc/SLPS_256.06',record_offset=x['jp']['record_offset'],jp={f:x['jp'][f]['text'] for f in ('name','description')},
            source_en={f:x['source_en'][f]['text'] for f in ('name','description')},source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=x['source_en']['record_offset'],
            fields={f:dict(offset=x['jp'][f]['offset'],pointer_offset=x['jp'][f]['pointer_offset'],source_en_offset=x['source_en'][f]['offset'],source_en_pointer_offset=x['source_en'][f]['pointer_offset'],jp_raw_hex=x['jp'][f]['raw_hex'],source_en_raw_hex=x['source_en'][f]['raw_hex']) for f in ('name','description')},
            source_bindings=x,target_en=dict(name=a,description=b),reason=reason,availability_status='model_candidate',model_files=['M1_05_01.BIN'],
            meaning_status='draft',field_meaning_status=dict(name='draft',description='draft'),author_check_status='jp_compared_by_author_not_independent',build_status='not_integrated',runtime_verified=False,
            open_checks=['Resource model does not prove spawn/grant/use ID.', 'Actual inventory/list/equipment/description window metrics unknown.']))
    write('items.json',dict(schema_version=1,segment='S04',scope='22 new model candidates,44fields; three existing candidates are external dependencies.',items=items,documents=[],
        document_status='No assigned read-document definitions in S04 queue; runtime exhaustiveness unproven.'))
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ['extracted/jp/archives/ROOT/OVERLAY/DISC/M1_05_01.BIN','extracted/undub/archives/ROOT/OVERLAY/DISC/M1_05_01.BIN','extracted/jp/disc/SLPS_256.06','extracted/undub/disc/SLUS_215.01']}
    dependencies=[dict(key='ITEM_0503',source='translation/segments/S01/items.json'),dict(key='ITEM_0514',source='translation/segments/S02/items.json'),dict(key='ITEM_0134',source='translation/segments/S02/items.json')]
    write('manifest.json',dict(segment='S04',scene_sources=['translation/segments/S04/scene.json'],unmarked_sources=['translation/segments/S04/unmarked.json'],item_source='translation/segments/S04/items.json',
        status='draft_author_complete_independent_review_pending',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_sha256=hashes,
        required_item_keys=[x['key'] for x in items],required_document_keys=[],external_item_dependencies=dependencies,counts=dict(mes=148,unmarked=139,item_candidates=22,item_fields=44,documents=0),
        global_dependency_source='translation/segments/S04/global_dependencies.json',
        required_global_keys=[f'SLPS_256.06:record@0x{o:08X}' for o in range(0x344510,0x344611,0x20)],
        open_checks=['Independent JP review and English editorial pass.', 'All item grant/use IDs and related global notifications.', 'Actual window profiles and PL/PIL/PIF width; ISO2067 defaults_only_v1 is external work, custom-name editor remains future work.', 'M1_05_01/S21 execution/speaker bindings differ despite shared IDs.', 'Food selection/use/cooking paths and shutter tool need game-code binding.']))
    # Keep complete S21 comparison evidence locally; never mutate S21 or global targets.
    shared=[]
    for x in q['mes']:
        matches=[y for y in s21['mes'] if y['id']==x['id']]
        if matches:shared.append(dict(s04_key=[x['file'],x['id']],s04_jp=x['jp'],s04_us=x['source_en'],s21_matches=matches,translation_scope='S04_only_no_global_replacement'))
    write('shared_context.json',dict(segment='S04',counterpart='S21',shared_mes=shared,context_jp_mes=[x for x in s21['mes'] if x['file']=='M5_03_00.BIN'],
        shared_unmarked=[dict(s04_key=x['key'],jp=x['jp'],s21_keys=[z['key'] for z in shared_jp[x['jp']]]) for x in q['unmarked'] if shared_jp[x['jp']]],
        limitation='Identical JP does not prove identical execution context or speaker; English targets apply only to S04.'))
    global_targets=['Start cooking now.','Choose the ingredients to use.','Add another ingredient?','Add','Leave it.',
        'The ingredients are ready.\nStart cooking?', '\"[COOK]\"\nis ready.', 'Cancel cooking.', 'Cook']
    global_rows=[]
    for x,t in zip([x for x in read('analysis/segmentation/segments/G03.json')['elf_records'] if 0x344510<=x['record_offset']<=0x344610],global_targets):
        y=dict(x);y.update(target_en=t,source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',meaning_status='draft',
            author_check_status='jp_compared_by_author_not_independent',build_status='not_integrated',runtime_verified=False,
            reason='Связный общий блок приготовления пищи. Прямые вызовы S04 подтверждают варианты Add/Leave it/Cook; соседние стадии — контекстные зависимости, runtime не проверен.',
            binding_status='source_bound_direct_call' if x['record_offset'] in [0x344570,0x344590,0x344610] else 'adjacent_cooking_context_candidate')
        global_rows.append(y)
    write('global_dependencies.json',dict(segment='S04',owner_queue='G03',status='draft',entries=global_rows,
        source_file='SLPS_256.06',source_path='extracted/jp/disc/SLPS_256.06',source_sha256=hashes['extracted/jp/disc/SLPS_256.06'],
        direct_choice_groups=[dict(file='M1_05_01.BIN',call_offset=0xA028,option_keys=['SLPS_256.06:record@0x00344570','SLPS_256.06:record@0x00344590']),
            dict(file='M1_05_01.BIN',call_offset=0xA158,option_keys=['SLPS_256.06:record@0x00344610','SLPS_256.06:record@0x00344590'])],
        limitation='Overlay auditor cannot follow ELF records. Caller constants and ELF record bytes bound locally; no global target/queue files changed.'))

if __name__=='__main__':main()
