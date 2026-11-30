"""Reproduce S06 author drafts from immutable source catalogs."""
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
559:("Hunting Boots","Warm men's boots\nmade from animal hide.",'Сохранён animal hide поJP; US sturdy/thick не добавлены.'),
554:('Ski Gloves','A pair of thick gloves worn by skiers\nto protect fingers from the cold.','Хороший US сохранён; добавлен необходимый английский артикль.'),
413:('Clown Compass','A compass given as an admission souvenir at Mineoka Circus.\nThe clown was the most popular act in the circus...','Восстановлены 峰岡/входной сувенир/популярность. Mineoka — рабочее чтение, не официальное написание; US Del Ray не использовано.'),
414:('LOVE Compass','Warm feelings for one another\nhave become a compass...','Восстановлены название LOVE и образ превращения чувств; US добавляет commitment/couples, которых JP не уточняет.'),
}
def main():
    q=read('analysis/segmentation/segments/S06.json')
    jc={(x['file'],x['id']):x for x in read('analysis/text/jp_messages.json')}
    uc={(x['file'],x['id']):x for x in read('analysis/text/undub_messages.json')}
    assert len(MES)==len(q['mes'])==213
    assert len(UNMARKED)==len(q['unmarked'])==71
    groups=[]
    for name,start,end in [('shelter_and_advice_before_visit',0,53),('mother_reunion_and_confrontation_branches',53,104),('after_visit_reactions',104,142),('helicopter_father_and_landmark_choices',142,163),('stretcher_soup_rescue',163,188),('circus_losses_and_future',188,213)]:
        entries=[]
        for i in range(start,end):
            x=q['mes'][i];j=jc[x['file'],x['id']];u=uc.get((x['file'],x['id']))
            row=dict(id=x['id'],file=x['file'],jp=x['jp'],source_en=u['text'] if u else None,target_en=MES[i],
                reason=REASONS.get(i,'Смысл JP сверён автором; хороший US сохранён, имена/паузы/команды приведены к JP.'),
                speaker='unknown',branch_status='thematic_group_not_execution_order',questions=[],meaning_status='draft',
                author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',jp_record=j,source_en_record=u,
                source_en_pair_status='unique_file_and_full_mes_id_compared_by_author',build_status='not_integrated',runtime_verified=False)
            if not x['jp'].strip():row['source_blank_intentionally_preserved']=True
            entries.append(row)
        groups.append(dict(key=name,entries=entries))
    write('scene.json',dict(scene_id='S06_circus_shelter_family_and_rescue',segment='S06',source_file='M1_06_00.BIN',
        source_jp_file='extracted/jp/archives/ROOT/OVERLAY/DISC/M1_06_00.BIN',source_en_file='extracted/undub/archives/ROOT/OVERLAY/DISC/M1_06_00.BIN',status='draft',
        layout_status='unwrapped_full_text_not_in_build',runtime_verified=False,groups=groups,
        context_notes=['Порядок тематических групп не доказывает исполнение.', 'Fujimiya/Haruka and exact PIL/PIF variants remain separate.',
            'MES554 is whitespace in both editions; no invented dialogue fills it.', 'Cruel revenge advice and clown/circus grief kept to JP, without softer US rewrites.',
            'No confirmed patient sex in stretcher/soup JP lines; singular they used until source establishes more.']))
    audit=audit_file('M1_06_00.BIN');opts={o['record_offset'] for c in audit['resolved'] for o in c['options']}
    ur=[]
    for i,x in enumerate(q['unmarked']):
        y=dict(x);y.update(target_en=UNMARKED[i],source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',
            reason='Прямой перевод JP с авторской сверкой полных разговоров и реакций. US-пара не установлена.',
            classification='choice_option' if x['record_offset'] in opts else ('choice_option_candidate' if x['record_flags']==0x102ffff else 'look_or_dialogue_or_interaction_candidate'),
            meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',build_status='not_integrated',runtime_verified=False,questions=[])
        if i==51:y['questions']=['剣差し: sword-act prop; exact visual object/function unconfirmed. Do not assert a swallowing act or cabinet.']
        if i==65:y['questions']=['ウィリー: Willie is proposed spelling; no official Latin asset checked.']
        ur.append(y)
    write('unmarked.json',dict(segment='S06',source_file='M1_06_00.BIN',status='draft',layout_status='unwrapped_full_text_not_in_build',entries=ur,
        choice_groups=[dict(file=c['file'],call_offset=c['call_offset'],option_keys=[f"{c['file']}:record@0x{o['record_offset']:08X}" for o in c['options']],proof=c['proof'],runtime_verified=False) for c in audit['resolved']],unresolved_choice_calls=audit['unresolved']))
    write('choice_audit.json',audit)
    items=[]
    for x in read('analysis/items/global_catalog.json')['items']:
        if x['item_id'] not in ITEM_DRAFTS:continue
        a,b,reason=ITEM_DRAFTS[x['item_id']]
        items.append(dict(key=x['key'],item_id=x['item_id'],global_table_index=x['jp']['index'],category=x['jp']['category'],model=x['jp']['model']['text'],
            source_path='extracted/jp/disc/SLPS_256.06',record_offset=x['jp']['record_offset'],jp={f:x['jp'][f]['text'] for f in ('name','description')},
            source_en={f:x['source_en'][f]['text'] for f in ('name','description')},source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=x['source_en']['record_offset'],
            fields={f:dict(offset=x['jp'][f]['offset'],pointer_offset=x['jp'][f]['pointer_offset'],source_en_offset=x['source_en'][f]['offset'],source_en_pointer_offset=x['source_en'][f]['pointer_offset'],jp_raw_hex=x['jp'][f]['raw_hex'],source_en_raw_hex=x['source_en'][f]['raw_hex']) for f in ('name','description')},
            source_bindings=x,target_en=dict(name=a,description=b),reason=reason,availability_status='model_candidate',model_files=['M1_06_00.BIN'],
            meaning_status='draft',field_meaning_status=dict(name='draft',description='draft'),author_check_status='jp_compared_by_author_not_independent',build_status='not_integrated',runtime_verified=False,
            open_checks=['Model resource is not grant/use proof.', 'Confirm actual list/equipment/description width and buffer.', 'Link circus reward dialogue and soup transport to actual item/interaction IDs.']))
    write('items.json',dict(schema_version=1,segment='S06',scope='Four model candidates,eightfields; availability unconfirmed.',items=items,documents=[],
        document_status='No assigned document definitions/read text in queue; runtime completeness not proven.'))
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ['extracted/jp/archives/ROOT/OVERLAY/DISC/M1_06_00.BIN','extracted/undub/archives/ROOT/OVERLAY/DISC/M1_06_00.BIN','extracted/jp/disc/SLPS_256.06','extracted/undub/disc/SLUS_215.01']}
    write('manifest.json',dict(segment='S06',scene_sources=['translation/segments/S06/scene.json'],unmarked_sources=['translation/segments/S06/unmarked.json'],item_source='translation/segments/S06/items.json',
        status='draft_author_complete_independent_review_pending',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_sha256=hashes,
        required_item_keys=[x['key'] for x in items],required_document_keys=[],external_item_dependencies=[],counts=dict(mes=213,unmarked=71,item_candidates=4,item_fields=8,documents=0),
        open_checks=['Independent complete JP review and English editorial pass.', 'Actual item grant/use IDs, circus reward hat, soup interaction and common inventory notifications.', 'Window profiles, dynamic PIL/PIF width and actual branches.', 'New proposed terms Mineoka Circus/Willie/Tomisaka Citizens Park/Okutomi Dam are not official verified readings.', 'External ISO2067 defaults_only_v1 is separate engine work; no S06 integration/runtime claim.']))
    write('binding_questions.json',dict(segment='S06',questions=[
        dict(key='MES_01_06_00_499_EVE',jp='じゃあ、これをあげるよ\nうちのピエロの帽子だ',status='reward_item_id_unresolved',
            evidence='Dialogue names a clown hat, but global catalog has no item explicitly named ピエロ帽. Do not invent a hat definition or equate to Compass413 just by neighboring resource.',next_step='Trace actual grant call in branch and confirm ID and definition.'),
        dict(key='MES_01_06_00_463_EVE',jp='テントの裏のトレーラーに\nスープがあるはずです',status='soup_transport_interaction_unresolved',
            evidence='Dialogue requires hot soup and later tracks spilled quantity; queue has no soup item definition. Existing CupSoup131 is not established as this object.',next_step='Trace soup interact/quantity and delivery; bind UI/notifications and item ID if applicable.')]))
if __name__=='__main__':main()
