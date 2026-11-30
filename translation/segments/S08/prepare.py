"""S08 multi-file author package. Writes only this segment directory."""
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from catalog_choice_menus import audit_file
from drafts import MES,UNMARKED,REASONS
from documents import DOCUMENTS
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def write(p,d):(HERE/p).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
ITEM_DRAFTS={
543:("Policewoman's Cap",'A small cap worn by female police officers.','Восстановлены размер и пол/роль; US обобщает Officer\'s Cap.'),
604:('Custom Jacket','A made-to-order jacket from a brand\nthat is very popular with women.','JP бренд популярен среди женщин; US ошибочно превращает его в женщину-дизайнера.'),
614:("Policewoman's Uniform",'A practical uniform worn by female police officers.','Сохранено функциональное назначение服 и женская форма; US теряет機能的.'),
626:("Policewoman's Skirt",'A practical skirt worn by female police officers.','Сохранено機能的 и женская роль; US теряет функциональность.'),
208:('Shoulder Bag','A stylish shoulder bag\nfor carrying everyday things with ease.','Хороший US сохранён по смыслу; everyday отражает身近な.'),
337:('Key Ring','All the keys needed for the basement facilities\nof Nirasawa Police Station, kept together.','Восстановлены地下施設 и все ключи; USGeo заменёнNirasawa.'),
69:('Towel Bar','A long, thin rod\nwith a hook-shaped tip.','先がフック singular tip; US plural ends/hook не копируются.'),
76:("Brother's Photo",'A photo of my brother.','JP не называет David/Amber; восстановлена родственная привязка без US имён.'),
338:('Tomisaka Crime File','Tomisaka City crime file\nfor the second half of 2010.','Tomisaka вместоUSDelRay; USall incidents не добавлено.'),
339:('Investigation Report','A report on the murder of a man\nin an apartment in Umekawa Ward.','Umekawa — рабочее чтение梅川, неUSUnion; объект сохранён.'),
417:('Katsudon Compass','A compass served when an interrogation stalls.\nEat it and you might let something slip...','US IceCream полностью другой объект. JP шутит о кацудоне на допросе; оборванность сохранена.'),
418:('Frozen Compass','An icy-cold compass that gives off an intense chill\nand is always covered in ice.','Восстановлены冷気/常に氷/холод; US essenceofwinter теряет конкретику.'),
423:('Music Box Compass','A compass shaped like an antique-style music box.','Хороший US сохранён по смыслу; 調 — стилизация, не доказанный антиквариат.'),
432:('Gen-san Compass','A compass depicting Gen-san when he was a carpenter.\nHis real name is Genzo Tamura. He later changes jobs repeatedly.','JP конкретный Gen-san/плотник/полноеимя/сменаработ; USanime всё опускает. Написания рабочие, не официальные.'),
66:('Music Box','A beautifully decorated music box that\nproduces gentle melodies when opened.','Хороший US сохранён; хвостовой пробел имени удалён.'),
}
def main():
    q=read('analysis/segmentation/segments/S08.json')
    jc={(x['file'],x['id']):x for x in read('analysis/text/jp_messages.json')}
    uc={(x['file'],x['id']):x for x in read('analysis/text/undub_messages.json')}
    assert len(MES)==len(q['mes'])==112
    assert len(UNMARKED)==len(q['unmarked'])==94
    paths=[]
    for file,sections in [('M2_01_00.BIN',[('arrival_man_and_identity_choices',0,20),('music_box_card_and_police',20,34)]),('M2_02_00.BIN',[('detention_and_guard_rescue',34,75),('accusations_and_escape',75,100),('police_conversation_and_gate',100,112)])]:
        groups=[]
        for name,start,end in sections:
            rows=[]
            for i in range(start,end):
                x=q['mes'][i];j=jc[x['file'],x['id']];u=uc.get((x['file'],x['id']))
                rows.append(dict(id=x['id'],file=x['file'],jp=x['jp'],source_en=u['text'] if u else None,target_en=MES[i],
                    reason=REASONS.get(i,'Смысл JP сверён автором; хороший US сохранён, паузы/имена/команды приведены к JP.'),speaker='unknown',
                    branch_status='thematic_group_not_execution_order',questions=['Natural English for addressing an elder brother without adding his name before JP reveals it.'] if i in [1,2,15,16,17] else [],
                    meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',jp_record=j,source_en_record=u,
                    source_en_pair_status='unique_file_and_full_mes_id_compared_by_author',build_status='not_integrated',runtime_verified=False))
            groups.append(dict(key=name,entries=rows))
        name='scene_apartment.json' if file=='M2_01_00.BIN' else 'scene_detention.json'
        paths.append('translation/segments/S08/'+name)
        write(name,dict(scene_id='S08_'+file,segment='S08',source_file=file,source_jp_file='extracted/jp/archives/ROOT/OVERLAY/DISC/'+file,
            source_en_file='extracted/undub/archives/ROOT/OVERLAY/DISC/'+file,status='draft',layout_status='unwrapped_full_text_not_in_build',runtime_verified=False,groups=groups,
            context_notes=['Thematic groups do not prove execution/speaker.', 'Brother names and PL/PIL/PIF follow JP; David is not carried over.',
                'Rude police accusations are kept without adding US motives/threats.', 'Full sibling address remains an English editorial question; no JP name invented.']))
    audits=[audit_file(f) for f in q['files']];opts={o['record_offset'] for a in audits for c in a['resolved'] for o in c['options']}
    ur=[]
    for i,x in enumerate(q['unmarked']):
        y=dict(x);y.update(target_en=UNMARKED[i],source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',
            reason='Прямой перевод JP с авторской сверкой связных разговоров и реакций. US-пара не установлена.',
            classification='choice_option' if x['record_offset'] in opts else ('choice_option_candidate' if x['record_flags']==0x102ffff else 'look_or_dialogue_or_interaction_candidate'),
            meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',build_status='not_integrated',runtime_verified=False,questions=[])
        ur.append(y)
    write('unmarked.json',dict(segment='S08',source_files=q['files'],status='draft',layout_status='unwrapped_full_text_not_in_build',entries=ur,
        choice_groups=[dict(file=c['file'],call_offset=c['call_offset'],option_keys=[f"{c['file']}:record@0x{o['record_offset']:08X}" for o in c['options']],proof=c['proof'],runtime_verified=False) for a in audits for c in a['resolved']],
        unresolved_choice_calls=[c for a in audits for c in a['unresolved']]))
    write('choice_audit.json',dict(files=audits,limitation='Static direct calls only; no runtime claim.'))
    items=[]
    for x in read('analysis/items/global_catalog.json')['items']:
        if x['item_id'] not in ITEM_DRAFTS:continue
        a,b,reason=ITEM_DRAFTS[x['item_id']]
        items.append(dict(key=x['key'],item_id=x['item_id'],global_table_index=x['jp']['index'],category=x['jp']['category'],model=x['jp']['model']['text'],source_path='extracted/jp/disc/SLPS_256.06',record_offset=x['jp']['record_offset'],
            jp={f:x['jp'][f]['text'] for f in ('name','description')},source_en={f:x['source_en'][f]['text'] for f in ('name','description')},source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=x['source_en']['record_offset'],
            fields={f:dict(offset=x['jp'][f]['offset'],pointer_offset=x['jp'][f]['pointer_offset'],source_en_offset=x['source_en'][f]['offset'],source_en_pointer_offset=x['source_en'][f]['pointer_offset'],jp_raw_hex=x['jp'][f]['raw_hex'],source_en_raw_hex=x['source_en'][f]['raw_hex']) for f in ('name','description')},
            source_bindings=x,target_en=dict(name=a,description=b),reason=reason,availability_status='model_candidate',
            model_files=[f for f in q['files'] if x['jp']['model']['text'].lower().encode('ascii') in (ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/f).read_bytes().lower()],
            meaning_status='draft',field_meaning_status=dict(name='draft',description='draft'),author_check_status='jp_compared_by_author_not_independent',build_status='not_integrated',runtime_verified=False,
            open_checks=['Model is not grant/use proof.', 'Bind actual pickup/use/read dispatch and inventory window metrics.']))
    docs=[]
    for x in read('analysis/segmentation/segments/G01.json')['elf_records']:
        if x['record_offset'] not in DOCUMENTS:continue
        item,t,reason=DOCUMENTS[x['record_offset']]
        docs.append(dict(key=f'ITEM_{item:04d}:read',item_id=item,source_path='extracted/jp/disc/SLPS_256.06',source_record_key=x['key'],record_offset=x['record_offset'],offset=x['offset'],pointer_offsets=x['pointer_offsets'],
            jp=x['jp'],jp_raw_hex=x['jp_raw_hex'],record_flags=x['record_flags'],target_en=t,source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',reason=reason,
            item_binding_status='matching_content_and_title_needs_read_dispatch_confirmation',meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',build_status='not_integrated',layout_status='unwrapped_full_text_needs_native_paging',runtime_verified=False))
    write('items.json',dict(schema_version=1,segment='S08',scope='15 new model candidates,30fields,4related document candidates; availability and read dispatch unconfirmed.',items=items,documents=docs))
    dep={2:[41,54,55,56,57,176,179],4:[249],5:[630]}
    external=[dict(key=f'ITEM_{i:04d}',source=f'translation/segments/S{n:02d}/items.json',availability_status='model_candidate',binding_status='grant_use_unconfirmed') for n,ids in dep.items() for i in ids]
    src=[f'extracted/{ed}/archives/ROOT/OVERLAY/DISC/{f}' for ed in ('jp','undub') for f in q['files']]+['extracted/jp/disc/SLPS_256.06','extracted/undub/disc/SLUS_215.01']
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in src}
    write('manifest.json',dict(segment='S08',scene_sources=paths,unmarked_sources=['translation/segments/S08/unmarked.json'],item_source='translation/segments/S08/items.json',status='draft_author_complete_independent_review_pending',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_sha256=hashes,
        required_item_keys=[x['key'] for x in items],required_document_keys=[x['key'] for x in docs],external_item_dependencies=external,counts=dict(mes=112,unmarked=94,item_candidates=15,item_fields=30,documents=4),
        open_checks=['Independent complete JP review and separate English editorial pass.', 'Elder-brother direct address Brother is faithful but may require natural English contextual editing without adding a name.', 'Item grant/use/read dispatch and document page parsing/419byte buffer.', 'All actual window profiles, dynamic names, speaker/branch execution.', 'Proposed Satoshi/Umekawa/Chuo/Gen-san/Genzo Tamura/Michinori Yamamoto spellings and rank terminology need glossary review.', 'External ISO2067 defaults_only_v1 is separate work and does not integrate S08.']))
if __name__=='__main__':main()
