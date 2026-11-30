"""Reproduce the S05 author draft, never a build or runtime approval."""
import json
import sys
import hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from catalog_choice_menus import audit_file
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def save(p,v):(HERE/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
MES=r'''044|Ah...! That's...
045|Huh? What is it?
046|I think...\nthat's the Care Center...
050|From the look of it, there may be no point going there now...
051|What? Don't say that.\nLet's go there anyway.
052|We won't know until we get there.\nLet's at least try!
091|Yes! [PIF,1]!
053|Yes! [PL]!
086|Yes! [PL]!
087|Yes! [PIF,1]!
054|We'd better get there quickly.\nLet's hurry!
092|Yes, [PIF,1].
055|Yes, [PL].
088|Yes, [PL].
089|Yes, [PIF,1].
093|But, [PIF,1],\nhow are we going to get over there...?
056|But, [PL],\nhow are we going to get over there...?
082|But, [PL],\nhow are we going to get over there...?
083|But, [PIF,1],\nhow are we going to get over there...?
057|If only we could cross the water...\nIsn't there something we could use...?
060|All right, let's look together\nfor a way to get there.
061|Okay!
062|All right, let's split up\nand look for a way to get there.
063|Okay! I'll search the south area.
018|Hello!\nIs anyone here?
064|Please! Someone! Is anyone here?!
094|[PIF,1], th-this notice says...
065|[PL], th-this notice says...
084|[PL], th-this notice says...
085|[PIF,1], th-this notice says...
066|It says the patients and staff of Tsubaki Care Center\nhave evacuated to Tomisaka Civic Park...!
067|Let's go to Tomisaka Civic Park!
068|Yes, but I... What should I do when I see her...?
072|Go and apologize to her.
073|But how...?
074|Don't worry.\nShe'll understand how you feel.
075|I hope so...
076|She ruined your memories of your mother, didn't she?\nAnd the accident wasn't your fault either.
077|Go and let her have it!\nTell her everything you've been bottling up!
078|That... may be true, but...
079|Anyway, you'll know once you get there.
080|Do you think so...?\nBut... Maybe you're right.
081|Okay! Let's go!'''
UNMARKED=r'''From the look of it, there may be no point going there now...
We won't know until we get there.
We'd better get there quickly.
Search the area with Fujimiya.
Let's split up and search.
Go and apologize to her.
You should tell her exactly what you think.
Anyway, you'll know once you get there.
A boat! I found a boat!
I found a boat, but...
To think it's in a place like that...
That boat... It looks like we could use it...
All right, I should be able to get up now.
Climb up?
Yes.
No.
This is no time to turn back.
We can't get to the Care Center this way.
I don't think I can carry any more.
It's a public restroom.\nI don't need to use it right now.
There's a map of the city posted here.
"Neighborhood Gateball Tournament: Christmas Eve Special"\n"On the 24th at 4 p.m. in the park in front of the community center."
"Let's all keep our town a close-knit community"\n"Take an active part in the neighborhood association!"
"Park in Front of the Community Center"
It's locked.\nIt doesn't look like it'll open.
The curtains are closed.\nI can't see much inside the room.
...I can't just go on alone...'''
REASONS={
44:'JP「あれが…」обрывается, US добавляет команду Look/over there.',
46:'JP говорит Care Center без Mission; сохранена неуверенность と思う/けど.',
50:'JP говорит о возможной бесполезности похода, не утверждает, что кто-то погиб; US too late двусмысленно.',
51:'US adds see what is happening, JP требует всё же пойти.',
52:'Сохранены обе части JP: не узнаем до похода и надо хотя бы попробовать; US adds it does not look good.',
54:'Сохранены совет идти скорее и отдельный призыв hurry.',
57:'US fastest добавляет оценку пути; JP только желает возможности перейти по воде.',
60:'何か方法 — способ, а не только предмет US something we can use.',
62:'Сохранено разделение поисков и поиск способа.',
64:'JP просьба откликнуться; US We need help добавляет явное объяснение.',
66:'Восстановлено название Tsubaki Care Center; 富坂市民公園 предложено как Tomisaka Civic Park, не US Inner Park.',
67:'Проектное название 富坂市民公園 вместо локализованного Del Ray Inner Park.',
68:'JP не знает, как поступить при встрече, US сомневается в самом желании увидеться.',
72:'Сохранены встреча и извинение, US только Apologize.',
73:'どうすれば — как мне поступить, а не US What will she say.',
74:'君の気持ちは伝わる — дойдут её чувства; US understand не уточняет объект.',
76:'JP говорит о разрушенных воспоминаниях о матери, US подменяет это конкретным платьем; accident сохранён без домысла.',
77:'全部ぶちまけてやれ — резкий призыв высказать всё; US смягчает и добавляет for all these years.',
78:'Сохранена неуверенная уступка そうかもしれない, не просто US Yeah.',
79:'行けば — когда дойдёшь туда; US see her заранее гарантирует встречу.',
80:'Сохранены вопрос и осторожное согласие без утвердительного US Yeah.'}
NEW_ITEMS={
542:("Nurse's Cap",'A thin fabric cap worn by female nurses.','US опускает ткань/женский тип; восстановлены JP признаки.'),
613:("Nurse's Uniform",'A clean-looking dress worn by female nurses.','US опускает 清潔なイメージ и женский тип; JP говорит об опрятном впечатлении.'),
524:('Jeans',"Well-worn men's jeans faded to just the right shade.",'US vintage передаёт стиль, JP はき古して прямо говорит о ношении; сохранён удачный оттенок.'),
630:('Lace-up Boots',"Women's tall boots with a wild lace-up design.",'US опускает 野性的な編み上げデザイン; восстановлено.'),
412:('Snow Rabbit Compass','A compass made from a rabbit sculpted out of snow. It might melt if you warm it too much.','US furry friend опускает снег и шутку о таянии; восстановлены обе части.')}

def main():
    q=read('analysis/segmentation/segments/S05.json');file=q['files'][0]
    jp={(r['file'],r['id']):r for r in read('analysis/text/jp_messages.json')}
    us={(r['file'],r['id']):r for r in read('analysis/text/undub_messages.json')}
    targets={k:v.replace('\\n','\n') for k,v in [r.split('|',1) for r in MES.splitlines()]}
    groups={k:[] for k in ['care_center_sighting_and_route','search_for_crossing','evacuation_notice','reunion_choices']}
    for r in q['mes']:
        n=int(r['id'].split('_')[-2]);t=targets[f'{n:03}'];a=jp[file,r['id']];b=us.get((file,r['id']))
        g='care_center_sighting_and_route'
        if n in [60,61,62,63]:g='search_for_crossing'
        elif n in [18,64,65,66,67,68,84,85,94]:g='evacuation_notice'
        elif 72<=n<=81:g='reunion_choices'
        reason=REASONS.get(n,'US сохранён: смысл и тон соответствуют JP.' if b and t==b['text'] else 'Сохранены JP ответ/тон и точная подстановка PL/PIF; US приказ let us go не переносится в простое はい.')
        groups[g].append(dict(file=file,id=r['id'],jp=r['jp'],source_en=b['text'] if b else None,source_en_record=b,jp_record=a,target_en=t,reason=reason,speaker='unknown_unless_context_explicit',branch_status='thematic_group_not_execution_order',meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_only',questions=['Уточнить контекст accident в предшествующем S04; не дописано в цель.'] if n==76 else [],build_status='not_integrated',runtime_verified=False))
    save('scene.json',dict(scene_id='S05_care_center_route',segment='S05',source_file=file,source_jp_file=f'extracted/jp/archives/ROOT/OVERLAY/DISC/{file}',source_en_file=f'extracted/undub/archives/ROOT/OVERLAY/DISC/{file}',status='draft',layout_status='unwrapped_full_text_needs_window_binding',runtime_verified=False,context_notes=['См. context.md; тематическая группировка не является доказательством порядка выполнения.'],groups=[dict(key=k,entries=v) for k,v in groups.items()]))
    audit=audit_file(file);save('choice-evidence.json',audit)
    choice_keys={f"{file}:record@0x{o['record_offset']:08X}" for c in audit['resolved'] for o in c['options']}
    uts=[r.replace('\\n','\n') for r in UNMARKED.splitlines()];assert len(uts)==len(q['unmarked'])==27
    un=[dict(r,source_file=file,source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',target_en=t,reason='Прямой перевод JP; US-пара не установлена. Полная формулировка сохранена без сокращения ради размера.',classification='choice_option' if r['key'] in choice_keys else 'dialogue_or_inspection_structural_candidate',meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_only',questions=[],build_status='not_integrated',runtime_verified=False) for r,t in zip(q['unmarked'],uts)]
    save('unmarked.json',dict(segment='S05',source_file=file,status='draft',layout_status='unwrapped_full_text_needs_window_binding',entries=un,choice_groups=[dict(file=file,call_offset=c['call_offset'],option_keys=[f"{file}:record@0x{o['record_offset']:08X}" for o in c['options']],proof=c['proof']) for c in audit['resolved']],unresolved_calls=audit['unresolved']))
    catalog=read('analysis/items/global_catalog.json')['items'];itemrows=[]
    for r in catalog:
        if r['item_id'] not in NEW_ITEMS:continue
        a,b=r['jp'],r['source_en'];name,desc,reason=NEW_ITEMS[r['item_id']]
        itemrows.append(dict(key=r['key'],item_id=r['item_id'],global_table_index=a['index'],category=a['category'],model=a['model']['text'],model_source_files=[file],source_path='extracted/jp/disc/SLPS_256.06',record_offset=a['record_offset'],jp={f:a[f]['text'] for f in ['name','description']},source_en={f:b[f]['text'] for f in ['name','description']},jp_record=a,source_en_record=b,source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=b['record_offset'],fields={f:dict(offset=a[f]['offset'],pointer_offset=a[f]['pointer_offset'],source_en_offset=b[f]['offset'],source_en_pointer_offset=b[f]['pointer_offset']) for f in ['name','description']},target_en=dict(name=name,description=desc),reason=reason,availability_status='model_candidate',meaning_status='draft',field_meaning_status=dict(name='draft',description='draft'),author_meaning_status='checked_against_JP',build_status='not_integrated',runtime_verified=False))
    deps=[]
    for src,ids in [('translation/segments/S02/items.json',[41,54,55,56,57]),('translation/chapter1/resource_item_candidates.json',[51,63,15])]:
        for r in read(src)['items']:
            if r['item_id'] in ids:deps.append(dict(key=r['key'],source=src,target_en=r['target_en'],source_review_status=r.get('meaning_status','unknown'),availability_status='model_candidate_in_S05_no_pickup_proof'))
    assert len(deps)==8
    save('items.json',dict(schema_version=1,segment='S05',items=itemrows,documents=[],inventory_ui=[],external_item_dependencies=deps,scope='Five new model candidates, five S02 model candidates and three initial-packet model candidates. No spawn/grant proof.',open_questions=['Подтвердить получение/использование по игровым ID. Общая drink model не подтверждает ингредиенты.','Связать реальные окна инвентаря и осмотра.','Среди назначенных моделей нет документа; неизвестные прочие документы не исключены.']))
    hashes=[]
    for e in ['jp','undub']:
        for p in [f'extracted/{e}/archives/ROOT/OVERLAY/DISC/{file}',f'extracted/{e}/disc/'+('SLPS_256.06' if e=='jp' else 'SLUS_215.01')]:hashes.append(dict(path=p,sha256=hashlib.sha256((ROOT/p).read_bytes()).hexdigest()))
    save('source-hashes.json',hashes)
    save('manifest.json',dict(segment='S05',scene_sources=['translation/segments/S05/scene.json'],unmarked_sources=['translation/segments/S05/unmarked.json'],item_source='translation/segments/S05/items.json',required_item_keys=[r['key'] for r in itemrows],required_document_keys=[],required_inventory_ui_keys=[],expected_queue_item_keys=[f'ITEM_{n:04}' for n in q['item_candidates']],external_item_dependencies=[r['key'] for r in deps],status='draft',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_hashes='translation/segments/S05/source-hashes.json',open_checks=['Независимая полная JP-рецензия и редактура координатора.','Подтвердить контекст accident с S04; Care Center -> Civic Park переход с S06.','Получение/применение/документы по игровым ID; реальные окна и динамические подстановки.']))

if __name__=='__main__':main()
