"""S07 source-only author draft. Does not write ISO or build files."""
import json
import hashlib
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from catalog_choice_menus import audit_file
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def save(p,v):(HERE/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
M07=r'''011|Wait for me!
014|Ah!
015|Come on, let's go.
017|Fujimiya!!
018|Haruka!'''
M09=r'''001|(Fujimiya... She seems tired...)
002|(Haruka... She seems tired...)
006|We're almost there! \nHang in there!
007|Y... yes.
008|Tch. You're such a burden...
009|Y... yes... I'm sorry...
010|Fujimiya, let's go!
011|Haruka, let's go!
012|Y... yes...
013|Dad...
014|Haruka!
015|Dad, Mom... Mom!
016|Did you go and see your mother?
017|Thank you, Haruka. Don't cry anymore.
018|I'm sorry I put you through all this.
019|It's all right... It's all right now, Haruka.
020|...Dad!
021|Let's go home, Haruka!
022|Who's he...?
023|This is [PL].\nHe brought me all the way here.
062|This is [PL].\nHe brought me all the way here.
061|This is [PL].\nHe brought me all the way here.
024|I see. Thank you\nfor helping my daughter.
025|It was thanks to him\nthat I got to see Mom...
026|Wh-what's wrong, Haruka!?
027|She has a high fever!
028|N-no! I can't get over there!\nRun!
055|Shinohara!
056|Kazuya!
030|Hey... You there, son...
031|Sorry, but... take this with you...
032|Wh-what is this...?
033|With this disc, we can wipe out the virus\nthat's spreading through the city...
034|A virus...!?
035|It's a vicious virus... But if you can make this disc\npublic, son, you'll be the savior of the world.
036|Please... You're the only one, son...
040|All right! Leave it to me!
041|Good, I'm glad you understand.\nI'm counting on you.
042|What! Me!?
043|Yes, you. You've been making your way\nthrough this city too, haven't you?
044|Then you must be infected.
045|If you don't take this disc,\nyou won't survive even if you escape...
046|You understand now, don't you? Here, take it!
047|What! Don't tell me Fujimiya's infected too...?
048|What! Don't tell me Haruka's infected too...?
049|Haruka? Your girlfriend, son?\nShe's probably already fallen ill.
057|Your girlfriend, son?\nShe's probably already fallen ill.
050|If you don't take this disc,\nshe won't survive either.
051|You understand now, don't you? Here, take it!
052|Go on ahead.\nI'll rest here a little longer.
053|Hah... Hah...
054|Higher...!
059|Fujimiya!!
060|Haruka!
063|Hey!'''
UNMARKED=r'''The tracks end here.
Some kind of device stands quietly here.
There are files labeled\n"Hasuno Building Management Records."
There are files labeled\n"Hasuno Building Management Records."
It looks like some kind of control panel.
There are rows of lights labeled with facility names.\nI don't know what the device is for.
A train is embedded in the building.
There are notices written on the whiteboard.
This is no time to look at the ladder.
I can't just leave Fujimiya.
I can't just leave Haruka.
We're almost there! Hang in there!
You're such a burden...
I can't worry about that! We have to hurry!
All right! Leave it to me!
What! Me!?
What! Don't tell me Fujimiya's infected too...?
What! Don't tell me Haruka's infected too...?
Go on ahead, son.\nI'll follow after I've rested a little longer...
But I'm worried about you going alone.\nTake this too.'''
REASONS={
('07',15):'JP не содержит обращения Steph; оставлен только призыв идти.',
('09',8):'足でまとい — резкое унижение обузы; US Hurry смягчает и меняет смысл.',
('09',15):'JP обрывает сообщение о матери; US Mom is dead дописывает смерть.',
('09',16):'JP спрашивает о встрече с матерью, US talk добавляет разговор.',
('09',17):'JP благодарит и просит не плакать; US did right thing/honey отсутствуют.',
('09',19):'Не добавлено US обещание будущего Everything will be okay; Haruka сохранено.',
('09',21):'JP Haruka вместо US princess.',
('09',22):'JP короткий вопрос о нём; US young добавляет возраст.',
('09',23):'JP привёл сюда, а не обобщённое US taken care.',
('09',61):'Параллель023: сохранена приведённость сюда.',
('09',62):'Параллель023: сохранена приведённость сюда.',
('09',25):'JP говорит о возможности встречи благодаря герою; US before she died отсутствует.',
('09',28):'В JP говорящий не может добраться туда; US wrong way добавляет оценку маршрута.',
('09',30):'Сохранено покровительственное ぼうや как son; персонажи не объявляются родственниками.',
('09',33):'JP утверждает возможность уничтожить вирус в городе, US information обобщает и опускает место/текущее распространение.',
('09',35):'Восстановлены публичное раскрытие диска и savior of world вместо US take disc/hero.',
('09',36):'Сохранено ぼうやしかいない без добавления надежды как отдельной темы.',
('09',40):'Сохранены согласие и поручение себе 任せて.',
('09',41):'Восстановлены благодарность за понятливость и поручение 頼んだ; US только thanks.',
('09',42):'JP удивляется выбору себя, US Why me добавляет вопрос о причине.',
('09',43):'Восстановлены ответ Yes и も/путь через город, не просто US all over.',
('09',44):'きっと — сильная уверенность персонажа; US good chance ослабляет.',
('09',45):'Восстановлено даже после побега; US обобщает до не выживет.',
('09',47):'Сохранены удивление/まさか и Fujimiya, не US question Do you think.',
('09',48):'Вариант Haruka сохранён отдельно от фамилии47.',
('09',49):'たぶん発病 — вероятно уже заболела; US конкретизирует симптомы без основания.',
('09',57):'Вариант49 без произнесённого личного имени, не раскрывать имя дополнительно.',
('09',50):'Не добавлены US slowly/die from virus, сохранено не выживет тоже.',
('09',53):'JP содержит дыхательные звуки, US режиссёрская ремарка не переносится в речь.',
('09',54):'JP требует выше, US almost there меняет информацию.',
('09',55):'JP прямо называет Shinohara вместо US Over here.',
('09',56):'JP прямо называет Kazuya вместо US Over here.',
('09',63):'JP оклик, US Over here добавляет местонахождение.'}
ITEMS={
53:('Geo Noodles','A souvenir celebrating the completion of Geo City. Requires cooking and continuously restores BT for a while.','JP именно Noodle/完成記念, US Treat/gift/открытие изменяют название/повод.'),
181:('Beef Stew','A melt-in-your-mouth stew that requires cooking and prevents BT from dropping for a long time.','Сохраненыとろけるうまさ и long BT prevention; US succulent соответствует общему вкусу, но передан конкретный образ JP.'),
510:('Rubber Gloves','A pair of rubber gloves for\nkeeping your fingers dry.','US соответствует JP, сохранён полностью.'),
415:('Locomotive Compass','Heave-ho, heave-ho, heave-ho, heave-ho!\nA nostalgic yet powerful compass.','US полностью заменяет JP на детское удивление; восстановлены ритмический возглас и ностальгическая сила.'),
416:('Media Tower Compass','A compass of Media Tower, the landmark tower of Tomisaka.','Восстановлен Tomisaka; US to honor не подтверждено.'),
461:('Fake Carton-kun Compass',"At first glance, it looks like the familiar Carton-kun, but something's different!?",'Восстановлены Нисэ/fake и странность знакомого персонажа; Carton-kun — проектное написание, не официальное.'),
463:('King Crab Compass','A compass shaped like a king crab, a winter delicacy delicious both boiled and as sashimi.','US опускает зиму и оба способа подачи, восстановлено.'),
464:('Zettai Zetsumei Toshi 3 Compass','A mysterious compass with nothing but "Zettai Zetsumei Toshi 3" written on its surface.','US Survivor/mysterious опускает название и загадку маркировки; латинская передача исходного названия, не новое официальное издание.'),
145:('Data Disk','A disc containing the data left behind by Satoshi [PIL,2].','JP聡 передано предлагаемым Satoshi, PIL сохранён; US David/research не подтверждаются JP. Точный ID выдаваемого диска ещё не доказан.')}

def main():
    q=read('analysis/segmentation/segments/S07.json');files=q['files']
    jp={(r['file'],r['id']):r for r in read('analysis/text/jp_messages.json')};us={(r['file'],r['id']):r for r in read('analysis/text/undub_messages.json')}
    targets={f:{k:v.replace('\\n','\n') for k,v in [s.split('|',1) for s in txt.splitlines()]} for f,txt in zip(files,[M07,M09])}
    groups={k:[] for k in ['M1_07_transition','M1_09_fatigue','M1_09_father_reunion','M1_09_disc_and_virus','M1_09_climb_and_calls']}
    for r in q['mes']:
        f=r['file'];part='07' if f==files[0] else '09';n=int(r['id'].split('_')[-2]);a=jp[f,r['id']];b=us.get((f,r['id']));t=targets[f][f'{n:03}']
        g='M1_07_transition' if part=='07' else 'M1_09_fatigue' if n<=12 else 'M1_09_father_reunion' if n<=28 or n in [55,56,61,62] else 'M1_09_climb_and_calls' if n>=53 and n!=57 else 'M1_09_disc_and_virus'
        reason=REASONS.get((part,n),'US сохранён: смысл/тон соответствуют JP.' if b and t==b['text'] else 'JP смысл/тон сохранены; восстановлены исходные имена/обращения и естественный английский без добавленного мотива.')
        groups[g].append(dict(file=f,id=r['id'],jp=r['jp'],source_en=b['text'] if b else None,source_en_record=b,jp_record=a,target_en=t,reason=reason,speaker='unknown_unless_context_explicit',branch_status='thematic_group_not_execution_order',meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_only',questions=[],build_status='not_integrated',runtime_verified=False))
    save('scene.json',dict(scene_id='S07_late_M1',segment='S07',source_files=files,status='draft',layout_status='unwrapped_full_text_needs_window_binding',runtime_verified=False,context_notes=['Оба файла разделены по группам/entry.file; номера не доказывают скриптовый порядок. См. context.md.'],groups=[dict(key=k,entries=v) for k,v in groups.items()]))
    audits=[audit_file(f) for f in files];save('choice-evidence.json',dict(files=audits))
    uts=[s.replace('\\n','\n') for s in UNMARKED.splitlines()];assert len(uts)==len(q['unmarked'])==20
    un=[dict(r,source_file=r['file'],source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',target_en=t,reason='Прямой перевод JP без предположения о US-паре по смещению.',classification='choice_or_dialogue_candidate' if r['file']==files[1] and r['record_offset']<0x385A0 else 'dialogue_or_inspection_structural_candidate',meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_only',questions=[],build_status='not_integrated',runtime_verified=False) for r,t in zip(q['unmarked'],uts)]
    save('unmarked.json',dict(segment='S07',source_files=files,status='draft',entries=un,choice_groups=[],unresolved_calls=[],menu_status='No direct JAL calls found by bounded auditor; text suggests options but composition not proven.'))
    itemrows=[];catalog=read('analysis/items/global_catalog.json')['items']
    for r in catalog:
        if r['item_id'] not in ITEMS:continue
        a,b=r['jp'],r['source_en'];name,desc,reason=ITEMS[r['item_id']];model_files=[f for f in files if a['model']['text'].lower().encode('ascii') in (ROOT/f'extracted/jp/archives/ROOT/OVERLAY/DISC/{f}').read_bytes().lower()]
        row=dict(key=r['key'],item_id=r['item_id'],global_table_index=a['index'],category=a['category'],model=a['model']['text'],model_source_files=model_files,source_path='extracted/jp/disc/SLPS_256.06',record_offset=a['record_offset'],jp={f:a[f]['text'] for f in ['name','description']},source_en={f:b[f]['text'] for f in ['name','description']},jp_record=a,source_en_record=b,source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=b['record_offset'],fields={f:dict(offset=a[f]['offset'],pointer_offset=a[f]['pointer_offset'],source_en_offset=b[f]['offset'],source_en_pointer_offset=b[f]['pointer_offset']) for f in ['name','description']},target_en=dict(name=name,description=desc),reason=reason,availability_status='model_candidate',meaning_status='draft',field_meaning_status=dict(name='draft',description='draft'),author_meaning_status='checked_against_JP',build_status='not_integrated',runtime_verified=False)
        if r['item_id']==145:row.update(availability_status='textual_candidate',model_status='absent_textual_candidate',source_mes_keys=[x['id'] for x in q['mes'] if x['file']==files[1] and int(x['id'].split('_')[-2]) in [33,35,45,46,50,51]],item_binding_questions=['Точный ID диска, выдаваемого в сцене, не подтверждён кодом;0145 — кандидат по имени/описанию.','Модель0145 отсутствует в обоих оверлеях; attachment IDs273/279 отдельны и не объявляются инвентарной выдачей.','Путь просмотра/использования/передачи диска и имя聡/PIL,2 требуют контекста/проверки.'])
        itemrows.append(row)
    deps=[dict(key=r['key'],source='translation/chapter1/resource_item_candidates.json',target_en=r['target_en'],availability_status='model_candidate_in_S07_no_pickup_proof') for r in read('translation/chapter1/resource_item_candidates.json')['items'] if r['item_id'] in [4,51,189]];assert len(deps)==3
    save('items.json',dict(schema_version=1,segment='S07',items=itemrows,documents=[],inventory_ui=[],external_item_dependencies=deps,scope='Eight queue model candidates, an additional unbound disc textual candidate, three initial dependencies. Not grant proof.',open_questions=['Exact item grant/use IDs and actual inventory windows remain unverified.','No readable document among assigned models; management records seen on shelves are not proof of item read dispatch.']))
    hashes=[]
    for e in ['jp','undub']:
        for p in [*[f'extracted/{e}/archives/ROOT/OVERLAY/DISC/{f}' for f in files],f'extracted/{e}/disc/'+('SLPS_256.06' if e=='jp' else 'SLUS_215.01')]:hashes.append(dict(path=p,sha256=hashlib.sha256((ROOT/p).read_bytes()).hexdigest()))
    save('source-hashes.json',hashes)
    save('manifest.json',dict(segment='S07',scene_sources=['translation/segments/S07/scene.json'],unmarked_sources=['translation/segments/S07/unmarked.json'],item_source='translation/segments/S07/items.json',required_item_keys=[r['key'] for r in itemrows],required_document_keys=[],required_inventory_ui_keys=[],expected_queue_item_keys=[f'ITEM_{i:04}' for i in q['item_candidates']],external_item_dependencies=[r['key'] for r in deps],source_files=files,status='draft',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_hashes='translation/segments/S07/source-hashes.json',open_checks=['Independent full JP review and coordinator English edit.','Resolve script/branch order and source speakers; direct menu audit finds no calls.','Bind pickup/use/read dispatch and exact disc item ID.','Actual windows, buffers and dynamic names; no universal39 limit.','Proposed Hasuno/Carton-kun/Satoshi and title spelling require coordinator consistency review.']))

if __name__=='__main__':main()
