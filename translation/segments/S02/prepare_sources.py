"""Reproduce S02 draft sources from immutable catalogues and reviewed author targets."""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from catalog_choice_menus import audit_file

HERE = Path(__file__).resolve().parent
def read(p): return json.loads((ROOT / p).read_text(encoding='utf-8'))
def save(p, value): (HERE / p).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

# Full targets; \n in this table denotes an intended explicit line break,
# not an assertion that the unmeasured window can display that layout.
MES = r'''221|Mmm...
222|[PL]...? Where are we...?
439|[PL]...? Where are we...?
223|We're on a bus.\nWe're heading toward the West Interchange.
224|I see...\nI'm sorry for all the trouble...
277|Ah!
278|A-are you scared?
283|It's okay. Do you dislike thunder?
284|Y-yes. I'm so sorry.\nThank you.
285|A grown woman, afraid of thunder?\nHow pathetic.
286|I... I'm sorry...
287|Oh, I'm sorry.\nIt startled me...
288|Oh, no, it's fine. Don't worry.
289|Erika, what a good girl.
290|Ahahahaha!
291|A mother...
292|A mother?
293|I... don't have a mother.
297|I shouldn't have asked.
298|No, it's okay. Don't worry.
299|My mother... died\nwhen I was in junior high school...
300|I see...\nSo after that, it was just you and your father...?
301|No, my father remarried soon afterward,\nand then... a lot happened...
302|The woman he married seems to be\nat Tsubaki Care Center now...
303|What do you mean, you don't have a mother?
304|I thought the person at the Care Center\nwas your mother.
306|Haruka, let me introduce you.\nThis is Yoshie, your new mother.
307|It's nice to meet you, Haruka.
308|Haruka! Say hello to her!
309|It hadn't been long since my mother died...
310|Being told all of a sudden that she was my mother...
311|...But even so,\nshe was very kind to me.
312|But... I...\nI was always cold to her, always lashing out...
313|I wonder what was wrong with me back then...
317|You couldn't help it. You were in junior high, right?\nIt's understandable that you felt that way.
318|...Do you think so...?
319|Fujimiya... That's childish.
320|...I suppose it was...
321|She came right after your mother died, didn't she?\nWhat a shameless woman.
322|Your father and that woman\nwere far too indifferent to your feelings.
323|Y-you think so...?\nThat's how I felt at the time, but...
324|We're almost there!
031|Excuse me!\nWhen does the next helicopter arrive?
032|Very soon, according to the rescue team.\nBut nobody knows exactly when.
033|There's no point getting impatient.\nAll we can do now is wait here.
325|Fujimiya.
330|It looks like we're finally going to be rescued.
331|The helicopter still isn't here...
332|Is something on your mind?
333|Oh! I want to get out of this place\nas soon as I can!
334|Yes, I know... But...
335|Honestly, I'm not sure\nI should leave the city now.
336|Whether it's right for me to just escape\nand leave her behind.
337|You mean your stepmother\nat Tsubaki Care Center?
338|...Yes.
343|I'm worried, so I'll go\nto the Care Center with you.
344|Thank you, [PL].\n...But I don't know.
440|Thank you, [PL].\n...But I don't know.
345|I was so awful to her...\nI don't know if I should see her...
346|If you're that worried about her, you should go!
347|I'm sure she's safe.\nLet's leave her and escape.
348|Can I really... just escape...\nwithout seeing her...?
349|After I did something so awful to her...
350|I see. Then you'll be going alone.
351|What...? Yes, I suppose...\nBut...
352|What exactly did you do?
353|My dress is gone! My dress is gone!
354|What are you making such a fuss about?
355|The dress I kept to remember Mother is gone!
356|What! I had no idea\nthat dress meant so much to you...!
357|I'm sorry, Haruka.
358|You threw it away! Give it back!\nGive me back Mother's dress!
359|Haruka... It can't be helped.\nShe didn't mean any harm.
360|No! I won't forgive you!\nI won't...!
361|Looking back, I think\nI was immature... But...
367|If you were in junior high, you couldn't help it.
368|Do you think so...? But...
369|She threw away a precious keepsake.\nYou couldn't help it.
370|Oh... Do you think so...? But...
371|That's terrible!\nThere's a limit to how immature you can be!
372|...Yes.\nI thought you'd feel that way...
373|I would never forgive her if I were you!
374|What!? D-do you think so...?
375|Throwing away something so important\nis unforgivable.
376|Yes... I thought so...
377|What? Does any of that matter anymore?\nLet's escape together.
378|B-but...
379|Your own life is more important\nthan someone like her, isn't it?
380|That... is true...
381|Hey, look!\nThe helicopter is here!
382|Oh my goodness!
383|Aah!
384|Was that... the head chef's voice...!?
385|H-help me...\nMy... hands...
389|Aaaaaah!
391|The head chef and that young man fell too!
392|[PL]! Chef!
437|[PL]! Chef!
433|The rescue helicopter is completely wrecked!
434|We're done for...
435|There's no hope for the helicopter or those two.
436|What's going to happen to us?
393|Rescue helicopters should still be\narriving at the East Interchange!
394|Then let's go there right away!
395|Wait!\nMy boyfriend is still down there!
396|Wait!\nMy friend is still down there!
397|Wait!\nSomeone I know is still down there!
398|What are you talking about!\nHey! Get that girl onto the bus!
399|Don't dawdle! Come on!
400|N-no!
401|Come on, let's go!
402|Chef! Chef!
403|I'm sorry... [PL].\nI got you caught up in this too...
438|I'm sorry... [PL].\nI got you caught up in this too...
407|Chef, hang in there!
408|Don't worry about me...\nGo, hurry...!
409|Don't talk. You need to rest!
410|Honestly! What a pain you've been!
411|I'm sorry... I have no excuse...
412|Damn... If I'd known...\nI would've spent more time with my son...
413|Guh... Gah...
414|The bus... has gone...
419|The East Interchange...
420|Fujimiya...
421|I'm all alone...
422|Like hell I'm going to die here!'''

UNMARKED = r'''I'd better not go any farther.
There's no need to go back.
Hey, give me a hand too.
Help.
Don't help.
Oh! It's ready!
Mmm! Delicious!!!\nI could eat any amount of this!
Hm...?\nWell, as long as it's hot, it'll taste fine.
Ugh... Wh-what is this...?\nIt's a masterpiece of bad cooking...
Reassure her: "It's okay. Don't worry."
Mock her: "A grown woman, afraid of thunder?"
Stay quiet because I want things to stay this way.
Slip an arm around her shoulders in the confusion.
I shouldn't have asked.
What do you mean, you don't have a mother?
I thought the person at the Care Center was your mother.
Comfort her: "You couldn't help it."
Mock her: "That's childish."
That woman is shameless.
It looks like we're finally going to be rescued.
The helicopter still isn't here...
Is something on your mind?
Oh! I want to get out of this place as soon as I can!
I'm worried, so I'll go to the Care Center with you.
If you're that worried about her, you should go!
Let's leave her and escape!
I see. Then you'll be going alone.
If you were in junior high, you couldn't help it.
She threw away a keepsake. You couldn't help it.
That's terrible! There's a limit to how immature you can be!
I would never forgive her if I were you!
Let it go. Let's escape together.
Reach out and pull him up.
Grin.
Take the chef's hat.
Chef, hang in there!
Don't talk. You need to rest!
Honestly! What a pain you've been!
The East Interchange...
Fujimiya...
I'm all alone...
Like hell I'm going to die here!
Looks like we're going to make it somehow.
Colds spread fast in conditions like these.\nI'd better make sure I don't catch one.
I can't understand anyone not escaping at a time like this.\nIf the overpass has collapsed along the way, they're done for.
I'm so hungry I'm dizzy.\nI wish the food would be ready soon...
I wish the rescue helicopter would hurry up...
Why should I have to wait?\nThis is absolutely ridiculous!
S-someone, please help that person...
I got separated from my family.\nI hope they're all safe...
I wonder if my family is safe...\nWe got separated...
They say it'll be a while before the next helicopter.\nYou should have something to eat to warm yourself up.
Is this it...?\nIs no one going to make it...?
Ah... What a delicious smell...
H-hurry up and let me eat!
The helicopter seems to be running a little late.\nPlease be patient a little longer.
I-I know we have to rescue him, but...
M-my legs have gone weak...\nI can't move...
There's a TV here.
Oh... This is terrible...
A man dressed as a chef\nis about to fall up ahead!
S-someone has to go and help...
I-I'd love to help, but...\nI'd only get in the way...
What matters most is that my daughter's safe.
This is fun, like a school trip.
You know,\nthe cook fell down.
[PL]... What should I do?
The next helicopter is the last one?\nWho knows if it'll even come...
The helicopter crashed too...\nWe're all finished...
Don't talk to me.\nI don't want to talk to anyone right now...
ZZZ...
To think the house I stretched myself to buy is flooded...
It contains the food I cooked.\nIt smells delicious.
...It just echoes emptily...
There's no point going back...
The door seems to be warped.\nIt won't open easily.
It says "Shutter Control."\nThere's a hole to insert something into.
The shutter is already open.\nI don't need to worry about it.
I can see inside the vehicle.
There seems to be something inside the vehicle.
Earth and debris are blocking the road.
It's an emergency telephone.
Make a call?
All right, I'll try calling!
No, it won't connect anyway.
Damn it, it won't connect...
No good... It still won't connect.
I'll leave it. It won't connect anyway...
There are lots of drinks\nI haven't seen much before.
There's a selection of specialty coffees.
It's a soft drink vending machine.
It's a coffee vending machine.
Only greasy residue remains in the food warmer.
It's a machine for making soft serve ice cream.
This service area's recommended meal is...
...I have absolutely no idea which one.
There's a phone booth.
It's a terminal displaying expressway information.
...There's nothing on the display now.
It's a tourist map of Tomisaka.
If I keep heading east along the expressway...\nit looks like I'll reach [C,7]Tomisaka East Interchange[C,15].
There's an ashtray.
...The news is still on.
My voice won't reach anyone...
There's no way they could hear me...
"← Restrooms to the west"
"→ Dining Area"
"Close the door after opening it!"'''

ITEMS = {
41: ('Energy Drink','An invigorating nutritional drink that prevents BT from dropping for a short time.','Сохранён смысл US; явно передано 栄養, BT по решению пользователя.'),
54: ('Cheese','Melting cheese used as a topping on cooked food.','US добавляет rich/tasty; оставлены とろける и назначение.'),
55: ('Butter','Rich butter used as a topping on cooked food.','Сохранено 濃厚な味わい и назначение; creamy не добавлено.'),
56: ('Egg','A highly nutritious egg used as a topping on cooked food.','US соответствует JP; естественно добавлен артикль.'),
57: ('Garlic','Pungent garlic used as a topping on cooked food.','刺激の強い передано pungent без US works well.'),
176: ('Wakame Soup','A mineral-rich soup that requires cooking. Slowly restores a little BT for a while.','US Herbal Soup/vitamins заменяют ワカメ/minerals; восстановлены малая величина и непрерывное восстановление.'),
179: ('Oden','Oden with thoroughly absorbed flavor. Requires cooking and prevents BT from dropping for a long time.','US Vegetable Stew не передаёт おでん; восстановлено よく味がしみた.'),
540: ("Chef's Hat",'A dazzling white hat worn by cooks, emphasizing cleanliness.','JP подчёркивает видимую чистоту и ослепительную белизну; US large/sanitary purposes меняет акценты.'),
547: ('Riding Jacket','A jacket prized by motorcycle riders that offers excellent insulation.','Сохранён соответствующий JP английский US, убран только исходный перенос.'),
605: ('Fur Cape',"A cute women's cape made with generous amounts of fur.",'Восстановлены 女性用/上着 и форма ケープ, animal не добавлено.'),
518: ("Men's Jersey","A comfortable men's jersey that lets you move easily.",'US опускает удобство и свободу движения.'),
525: ('Sweat Pants',"Comfortable men's jersey pants that let you move easily.",'Имя US сохранено; восстановлены удобство движения и материал/тип ジャージ.'),
514: ('Ear Muffs','Protects your ears from the biting cold.','US опускает 身を切るような寒さ; восстановлено.'),
534: ('Wading Pants','Plastic pants that keep you dry from the waist down.','Сохранено 腰から下; US описание неполно.'),
134: ('Waist Pouch','A pouch worn at the waist, perfect for storing small items.','Имя отражает ウエスト; easy-to-access отсутствует в JP.'),
35: ('Crowbar','A tool that uses leverage to pry things open.','US добавляет nails/broken doors, JP объясняет принцип рычага.'),
407: ('Trot Vehicle Compass','A compass shaped like a walking vehicle created in the same era as the automobile.','Восстановлено описание JP вместо US heroic video game character; Trot Vehicle — проектное написание катаканы, не официальное утверждение.'),
408: ('Fisherman Compass','A compass shaped like a fisherman seen upstream on the Haneshiro River, which flows through the Tomisaka Plain.','US опускает географию; восстановлены JP места с проектными чтениями словаря.'),
409: ('Jet Ski Compass','A dynamic figurine of a jet skier that doubles as a compass.','US обобщает до popular water activity; восстановлены фигурка и двойное назначение.')}

REASONS = {
224:'JP извиняется за причинённые хлопоты, US выдумывает засыпание.',
277:'JP короткий вскрик, US заменяет его многоточиями.',
278:'JP спрашивает о страхе без названия молнии; thunder уточняется только в следующей ветви.',
283:'Восстановлен вопрос о雷, US заменяет его обещанием безопасности рядом с героем.',
284:'JP содержит и извинение, и благодарность; US сокращает до Okay.',
285:'Сохранено грубое みっともない; US добавляет смех/Scaredy Cat.',
287:'JP говорит об испуге сейчас, US превращает в общее dislike lightning.',
289:'Эрика → Erika по names.csv вместо Beth; обращение без добавления родства.',
291:'Короткое お母さんか… не утверждает совместное нахождение с матерью, как US.',
292:'Короткий переспрос お母さん? сохранён без добавленного US what about.',
293:'母がいない не раскрывает смерть до MES299; US раскрывает преждевременно.',
299:'中学生の時 означает в период junior high, US started чрезмерно уточняет.',
301:'いろいろあって оставляет события неопределёнными; US world crashed добавляет оценку.',
302:'Восстановлены повторный брак отца и название 椿ケアセンター; seems to сохраняет みたい.',
306:'Имена Haruka/Yoshie по словарю; новое родство раскрыто именно в JP этой строки.',
310:'Сохранена оборванная конструкция после 突然…言われても, без добавленного US accept.',
311:'でも…そんな私に: доброта несмотря на её поведение, не US Even though she was nice.',
312:'JP утверждает холодность/постоянные вспышки; US guess/blamed everything меняет содержание.',
313:'Сохранён вопрос о себе, US превращает его в утверждение чувства вины.',
317:'Восстановлены явное junior high и понятность чувств без безусловного US not your fault.',
319:'Сохранено прямое грубое замечание; US I had no idea добавляет удивление.',
321:'図々しい передано shameless, без смягчения US not fair.',
322:'В JP отец И новая жена безразличны к чувствам; US убирает жену и добавляет shared his feelings.',
330:'Сохранены やっと и перспектива спасения.',
331:'まだ…来ない — ещё не прибыл; US сомневается, что вообще придёт.',
335:'Восстановлено 今この街, вопрос о праве/решении уходить сейчас.',
336:'JP вопрос, допустимо ли бросить человека, US добавляет сомнение в её присутствии.',
343:'JP 心配だから сохраняется; US adds not leave you alone.',
345:'JP сомневается, вправе ли встречаться с ней; US обобщает до what to do.',
346:'JP условие сильной обеспокоенности сохранено; US see if okay уточняет цель.',
347:'助かってる — в безопасности, а не доказанно эвакуировалась как в US.',
348:'Восстановлены неувиденная встреча и бегство без неё; US обобщает.',
349:'JP напоминает о своём жестоком поступке, US меняет на опасение оставления.',
350:'Сохранено холодное предложение идти одной; US пожелание удачи отсутствует в JP.',
353:'JP ещё не называет платье матери в этой строке; это раскрывается MES355.',
355:'形見 — вещь на память об умершей; US favorite не подтверждено.',
357:'US добавляет donation/box без JP основания, удалено.',
358:'捨てた — выбросила; US give away меняет событие.',
359:'Сохранены 仕方ない и отсутствие злого умысла.',
360:'US I hate you / hope you DIE полностью отсутствует в JP; сохранён повтор не прощу.',
361:'JP оценивает незрелость задним числом; US сообщает только о злости в прошлом.',
367:'Восстановлено условие junior high без добавленного US hardship.',
371:'大人げない — незрелость, US selfish меняет упрёк.',
372:'JP предвидела такую реакцию собеседника, US only cared about myself добавляет самооценку.',
375:'Сохранено 捨てて, удалены добавленные US replace/giving away.',
379:'Сохранён прямой приоритет собственной жизни над человеком; US заменяет на вопрос выбора.',
384:'JP узнаёт именно голос, US спрашивает о самом человеке.',
385:'Сохранено оборванное 手が без дописанной полноценной фразы из US.',
391:'Сохранено も (тоже) и 料理長.',
395:'彼 — boyfriend; следующая ветвь friend, затем acquaintance, степень близости не объединяется.',
396:'友達 — friend; US best добавляет степень близости.',
397:'知り合い — someone I know; US friend усиливает отношения.',
408:'Восстановлен приказ скорей уходить, отсутствующий в US.',
409:'JP запрещает говорить и требует покоя; US заменяет на не двигаться.',
411:'返す言葉もない — нет оправдания/ответа; US сокращает до извинения.',
412:'Восстановлены ругань, условное сожаление и разговорный тон.',
413:'В JP звуки, US добавляет режиссёрское coughing agonizingly; сохранены вокализации, интонация требует прослушивания.',
419:'JP только East Interchange без US I think they went.',
422:'くたばってたまるか — резкий отказ сдаваться; сохранена грубость.'}

def main():
    q = read('analysis/segmentation/segments/S02.json')
    jp = {(r['file'],r['id']):r for r in read('analysis/text/jp_messages.json')}
    us = {(r['file'],r['id']):r for r in read('analysis/text/undub_messages.json')}
    targets = {k:v.replace('\\n','\n') for k,v in (s.split('|',1) for s in MES.splitlines())}
    groups = {k:[] for k in ['bus_waking_and_thunder','mother_and_remarriage','evacuation_wait','dress_memory_and_choices','helicopter_accident','chef_and_departure']}
    def group(n):
        if n in [31,32,33] or 324<=n<=352 or n in [440]: return 'evacuation_wait'
        if 289<=n<=323: return 'mother_and_remarriage'
        if 353<=n<=380:return 'dress_memory_and_choices'
        if 381<=n<=401 or n in [433,434,435,436,437]:return 'helicopter_accident'
        if 402<=n<=422 or n==438:return 'chef_and_departure'
        return 'bus_waking_and_thunder'
    for r in q['mes']:
        key=r['file'],r['id']; n=r['id'].split('_')[-2]; t=targets[n]
        a,b=jp[key],us.get(key)
        reason = REASONS.get(int(n), 'US сохранён: смысл и тон соответствуют JP.' if b and t==b['text'] else 'Смысл JP сохранён; естественная редактура английского и проектные имена вместо локализованных US, без нового события или мотива.')
        groups[group(int(n))].append(dict(file=r['file'],id=r['id'],jp=r['jp'],source_en=b['text'] if b else None,target_en=t,reason=reason,
            speaker='unknown_unless_explicit_in_context_card',branch_status='thematic_group_not_execution_order',questions=[],meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_pass_only',jp_record=a,source_en_record=b,build_status='not_integrated',runtime_verified=False))
    save('scene.json',dict(scene_id='S02_bus_evacuation',segment='S02',source_file='M1_03_00.BIN',source_jp_file='extracted/jp/archives/ROOT/OVERLAY/DISC/M1_03_00.BIN',source_en_file='extracted/undub/archives/ROOT/OVERLAY/DISC/M1_03_00.BIN',status='draft',layout_status='unwrapped_full_text_needs_window_binding',runtime_verified=False,context_notes=['Полные тематические группы: порядок байтов не доказывает исполнение. См. context.md.','Все цели draft до независимой рецензии; авторская JP-сверка не является независимым одобрением.'],groups=[dict(key=k,entries=v) for k,v in groups.items()]))
    audits=[audit_file(f) for f in q['files']]
    save('choice-evidence.json',dict(files=audits,runtime_verified=False))
    choices={f"{a['file']}:record@0x{o['record_offset']:08X}" for a in audits for c in a['resolved'] for o in c['options']}
    uts=[s.replace('\\n','\n') for s in UNMARKED.splitlines()]
    assert len(uts)==len(q['unmarked']), (len(uts),len(q['unmarked']))
    un=[]
    for r,t in zip(q['unmarked'],uts):
        un.append(dict(r,source_file=r['file'],source_en=None,source_en_pair_status='not_mapped_no_same_offset_assumption',target_en=t,reason='Прямой перевод JP; US-пара не установлена, смещение не используется как основание.',classification='choice_option' if r['key'] in choices else 'dialogue_or_inspection_structural_candidate',meaning_status='draft',author_meaning_status='checked_against_JP_in_context',consistency_status='author_pass_only',build_status='not_integrated',runtime_verified=False,questions=[]))
    save('unmarked.json',dict(segment='S02',source_files=q['files'],status='draft',layout_status='unwrapped_full_text_needs_window_binding',entries=un,choice_groups=[dict(file=a['file'],call_offset=c['call_offset'],option_keys=[f"{a['file']}:record@0x{o['record_offset']:08X}" for o in c['options']],proof=c['proof']) for a in audits for c in a['resolved']],unresolved_calls=[c for a in audits for c in a['unresolved']]))
    hashes=[]
    for edition in ['jp','undub']:
        for f in q['files']:
            p=f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{f}'
            hashes.append(dict(path=p,sha256=hashlib.sha256((ROOT/p).read_bytes()).hexdigest()))
        f='SLPS_256.06' if edition=='jp' else 'SLUS_215.01';p=f'extracted/{edition}/disc/{f}'
        hashes.append(dict(path=p,sha256=hashlib.sha256((ROOT/p).read_bytes()).hexdigest()))
    save('source-hashes.json',hashes)
    catalog=read('analysis/items/global_catalog.json')['items']
    prepared=read('translation/chapter1/resource_item_candidates.json')['items']
    itemrows=[]
    for r in catalog:
        if r['item_id'] not in ITEMS:continue
        a,b=r['jp'],r['source_en'];name,desc,reason=ITEMS[r['item_id']]
        files=[f for f in q['files'] if a['model']['text'].lower().encode('ascii') in (ROOT/f'extracted/jp/archives/ROOT/OVERLAY/DISC/{f}').read_bytes().lower()]
        itemrows.append(dict(key=r['key'],item_id=r['item_id'],global_table_index=a['index'],category=a['category'],model=a['model']['text'],model_source_files=files,source_path='extracted/jp/disc/SLPS_256.06',record_offset=a['record_offset'],jp={f:a[f]['text'] for f in ['name','description']},source_en={f:b[f]['text'] for f in ['name','description']},jp_record=a,source_en_record=b,source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=b['record_offset'],fields={f:dict(offset=a[f]['offset'],pointer_offset=a[f]['pointer_offset'],source_en_offset=b[f]['offset'],source_en_pointer_offset=b[f]['pointer_offset']) for f in ['name','description']},target_en=dict(name=name,description=desc),reason=reason,availability_status='model_candidate',meaning_status='draft',author_meaning_status='checked_against_JP',field_meaning_status=dict(name='draft',description='draft'),build_status='not_integrated',runtime_verified=False))
    deps=[dict(key=r['key'],source='translation/chapter1/resource_item_candidates.json',target_en=r['target_en'],availability_status='model_candidate_in_S02_no_pickup_proof') for r in prepared if r['item_id'] in [51,178,512,189,59]]
    assert len(deps)==5
    save('items.json',dict(schema_version=1,segment='S02',scope='19 remaining model candidates; five model candidates already translated in initial packet are external dependencies. No pickup proof.',items=itemrows,documents=[],external_item_dependencies=deps,open_questions=['Получение, применение и доступность кандидатов требуют привязки к игровым ID.','Для cooking общих ELF prompts см. common-dependencies.json; предметы с общей drink model не доказаны доступными.','Среди назначенных19 кандидатов нет читаемого документа; это не доказательство отсутствия других документов в сцене.']))
    dep_records=read('analysis/segmentation/segments/G03.json')['elf_records']
    common=[]
    for r in dep_records:
        if r['record_offset'] in [0x344570,0x344590,0x344610]:common.append(dict(r,target_en={0x344570:'Add.',0x344590:'Cancel.',0x344610:'Cook.'}[r['record_offset']],source_en=None,source_en_pair_status='not_mapped',meaning_status='draft',reason='Общий выбор cooking, вызывается из S02; JP прямой перевод.',build_status='not_integrated',runtime_verified=False))
    itemdoc=json.loads((HERE/'items.json').read_text(encoding='utf8'))
    itemdoc['inventory_ui']=[dict(r,source_path='extracted/jp/disc/SLPS_256.06') for r in common]
    save('items.json',itemdoc)
    save('common-dependencies.json',dict(segment='S02',owner_segment='G03',entries=common,proof='Direct S02 calls argument VAs 0x4434F0/0x443510 and0x443590/0x443510 minus ELF base0xFEF80. See choice-evidence.json; catalog_choice_menus supports overlay records only.',needs_coordinator_integration=True))
    save('manifest.json',dict(segment='S02',scene_sources=['translation/segments/S02/scene.json'],unmarked_sources=['translation/segments/S02/unmarked.json'],item_source='translation/segments/S02/items.json',status='draft',build_status='not_integrated',runtime_verified=False,active_build_manifest_changed=False,source_hashes='translation/segments/S02/source-hashes.json',open_checks=['Независимая JP-рецензия всех записей и редактура координатора.','Подтвердить pickup/use/read-dispatch по ID; модель не доказывает выдачу.','Связать реальные окна, ширину/высоту, динамические имена и буферы.','Два прямых вызова выбора используют ELF records; полный охват общих cooking prompts требует привязки.']))
    m=json.loads((HERE/'manifest.json').read_text(encoding='utf8'));m.update(required_item_keys=[r['key'] for r in itemrows],required_document_keys=[],required_inventory_ui_keys=[r['key'] for r in common],external_item_dependencies=[r['key'] for r in deps],common_source='translation/segments/S02/common-dependencies.json');save('manifest.json',m)

if __name__=='__main__':main()
