"""S12 author package, no shared sources/builds/ISO writes."""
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
551:('Goggles','High-quality goggles that help maintain\nvisibility in blizzards.','Восстановлены качество и назначение видимости в метели; хороший US сохранён по смыслу.'),
229:('Dam Brochure','A tourist guide to Okutomi Dam.','Хорошее имя US соответствует контексту описания; Okutomi вместо Cascade.'),
428:('Dam Compass','A compass modeled after Okutomi Dam\nand the surrounding terrain.','JP включает саму дамбу, не только местность US. Okutomi вместо Cascade.'),
}
def main():
    q=read('analysis/segmentation/segments/S12.json');jc={(x['file'],x['id']):x for x in read('analysis/text/jp_messages.json')};uc={(x['file'],x['id']):x for x in read('analysis/text/undub_messages.json')}
    assert len(MES)==len(q['mes'])==102
    assert len(UNMARKED)==len(q['unmarked'])==56
    groups=[]
    for name,start,end in [('disc_discovery_letter_and_reactions',0,24),('aoyama_betrayal_and_negishi_revelation',24,52),('resistance_and_counterattack_choices',52,66),('pleas_accusations_and_revenge',66,84),('spare_or_abandon_reasons_and_outcomes',84,102)]:
        rows=[]
        for i in range(start,end):
            x=q['mes'][i];j=jc[x['file'],x['id']];u=uc.get((x['file'],x['id']))
            rows.append(dict(id=x['id'],file=x['file'],jp=x['jp'],source_en=u['text'] if u else None,target_en=MES[i],reason=REASONS.get(i,'Смысл JP сверён автором; хороший US сохранён, обращения/паузы/команды приведены к JP.'),speaker='unknown',branch_status='thematic_group_not_execution_order',questions=[],meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',jp_record=j,source_en_record=u,source_en_pair_status='unique_file_and_full_mes_id_compared_by_author',build_status='not_integrated',runtime_verified=False))
        groups.append(dict(key=name,entries=rows))
    write('scene.json',dict(scene_id='S12_dam_disc_betrayal_and_revenge',segment='S12',source_file='M2_08_00.BIN',source_jp_file='extracted/jp/archives/ROOT/OVERLAY/DISC/M2_08_00.BIN',source_en_file='extracted/undub/archives/ROOT/OVERLAY/DISC/M2_08_00.BIN',status='draft',layout_status='unwrapped_full_text_not_in_build',runtime_verified=False,groups=groups,
        context_notes=['Thematic order is not execution proof.', 'Aoyama/Negishi names only where JP reveals them; prior black-clothed man remains unnamed.', 'Cruel sexual/violent/absurd choices and all reactions retained without US additions or softening.', 'PIL remains PIL; exact JP command order retained.', 'Real sibling vocative Big bro follows current glossary; unrelated child-to-stranger address is not generalized.']))
    audit=audit_file('M2_08_00.BIN');opts={o['record_offset'] for c in audit['resolved'] for o in c['options']};ur=[]
    for i,x in enumerate(q['unmarked']):
        y=dict(x);y.update(target_en=UNMARKED[i],source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',reason='Прямой перевод JP с авторской сверкой всех вариантов/реакций. US-пара не установлена.',classification='choice_option' if x['record_offset'] in opts else ('choice_option_candidate' if x['record_flags']==0x102ffff else 'look_or_dialogue_or_interaction_candidate'),meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',consistency_status='author_context_pass',build_status='not_integrated',runtime_verified=False,questions=[])
        ur.append(y)
    write('unmarked.json',dict(segment='S12',source_file='M2_08_00.BIN',status='draft',layout_status='unwrapped_full_text_not_in_build',entries=ur,choice_groups=[dict(file=c['file'],call_offset=c['call_offset'],option_keys=[f"{c['file']}:record@0x{o['record_offset']:08X}" for o in c['options']],proof=c['proof'],runtime_verified=False) for c in audit['resolved']],unresolved_choice_calls=audit['unresolved']))
    write('choice_audit.json',audit)
    items=[]
    for x in read('analysis/items/global_catalog.json')['items']:
        if x['item_id'] not in ITEM_DRAFTS:continue
        a,b,reason=ITEM_DRAFTS[x['item_id']]
        items.append(dict(key=x['key'],item_id=x['item_id'],global_table_index=x['jp']['index'],category=x['jp']['category'],model=x['jp']['model']['text'],source_path='extracted/jp/disc/SLPS_256.06',record_offset=x['jp']['record_offset'],jp={f:x['jp'][f]['text'] for f in ('name','description')},source_en={f:x['source_en'][f]['text'] for f in ('name','description')},source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=x['source_en']['record_offset'],fields={f:dict(offset=x['jp'][f]['offset'],pointer_offset=x['jp'][f]['pointer_offset'],source_en_offset=x['source_en'][f]['offset'],source_en_pointer_offset=x['source_en'][f]['pointer_offset'],jp_raw_hex=x['jp'][f]['raw_hex'],source_en_raw_hex=x['source_en'][f]['raw_hex']) for f in ('name','description')},source_bindings=x,target_en=dict(name=a,description=b),reason=reason,availability_status='model_candidate',model_files=['M2_08_00.BIN'],meaning_status='draft',field_meaning_status=dict(name='draft',description='draft'),author_check_status='jp_compared_by_author_not_independent',build_status='not_integrated',runtime_verified=False,open_checks=['Model presence is not pickup/use proof.', 'Actual list/equipment/description window metrics unknown.']))
    docs=[]
    for x in read('analysis/segmentation/segments/G01.json')['elf_records']:
        if x['record_offset'] not in DOCUMENTS:continue
        item,t,reason=DOCUMENTS[x['record_offset']]
        docs.append(dict(key=f'ITEM_{item:04d}:read',item_id=item,source_path='extracted/jp/disc/SLPS_256.06',source_record_key=x['key'],record_offset=x['record_offset'],offset=x['offset'],pointer_offsets=x['pointer_offsets'],jp=x['jp'],jp_raw_hex=x['jp_raw_hex'],record_flags=x['record_flags'],target_en=t,source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',reason=reason,item_binding_status='matching_content_and_title_needs_read_dispatch_confirmation',meaning_status='draft',author_check_status='jp_compared_by_author_not_independent',build_status='not_integrated',layout_status='unwrapped_full_text_needs_native_paging',runtime_verified=False))
    external=[dict(key='ITEM_0504',source='translation/segments/S04/items.json',availability_status='model_candidate',binding_status='grant_use_unconfirmed'),dict(key='ITEM_0145',source='translation/segments/S07/items.json',availability_status='model_candidate',binding_status='grant_use_unconfirmed')]
    write('items.json',dict(schema_version=1,segment='S12',scope='Three new model candidates,sixfields; two existing item dependencies and two related read candidates.',items=items,documents=docs,external_item_dependencies=external))
    src=[f'extracted/{ed}/archives/ROOT/OVERLAY/DISC/M2_08_00.BIN' for ed in ('jp','undub')]+['extracted/jp/disc/SLPS_256.06','extracted/undub/disc/SLUS_215.01'];hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in src}
    write('manifest.json',dict(segment='S12',scene_sources=['translation/segments/S12/scene.json'],unmarked_sources=['translation/segments/S12/unmarked.json'],item_source='translation/segments/S12/items.json',status='draft_author_complete_independent_review_pending',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_sha256=hashes,required_item_keys=[x['key'] for x in items],required_document_keys=[x['key'] for x in docs],external_item_dependencies=external,counts=dict(mes=102,unmarked=56,item_candidates=3,item_fields=6,documents=2),open_checks=['Independent complete JP-first review and separate English editorial pass.', 'Item pickup/use/read dispatch and the actual disc/letter relation.', 'Document wrapping/native page parser/419byte buffer and actual windows.', 'All actual branch/speaker execution and dynamic names.', 'Diabolical research preserves JP metaphor without positing a literal supernatural agent; context needs reviewer.', 'ISO2067 defaults_only_v1 is separate work; S12 not integrated or runtime-verified.']))
if __name__=='__main__':main()
