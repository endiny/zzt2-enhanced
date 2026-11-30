"""Reproduce the S03 author package from immutable catalogs and explicit drafts."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from catalog_choice_menus import audit_file

HERE = Path(__file__).resolve().parent
def read(p):
    return json.loads((ROOT / p).read_text(encoding='utf-8'))
def write(p, d):
    (HERE / p).write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

MES = [
"Erika...! My daughter is in trouble!",
"And the young woman who tried to help her...\nPlease! Help them!",
"Fujimiya!",
"[PL]! You're safe!",
"[PL]! You're safe!",
"Erika... Please take care of her!",
"Come on! You too, Fujimiya!",
"Aaaah!!",
"Erikaaaa!",
"Mommy!\nI was so scared!",
"Thank goodness...\nIt's all right now...!",
"Thank you very much.\nBut that young woman is still...",
"[PL]...",
"Let's go!",
"It's dangerous here!\nLet's get up higher for now!",
"[PL]...",
"Why are you crying?",
"[PL]... You're safe...\nI'm so glad...",
"[PL]... You're safe...\nI'm so glad...",
"I'm so glad... to see you again...",
"...I wanted to see you too...",
"No number of lives would be enough\nif I kept getting mixed up with you...",
"I'm sorry... But...\nI'm glad you're safe, [PL]...",
"I'm sorry... But...\nI'm glad you're safe, [PL]...",
"I'm the one who feels like crying...",
"I'm sorry... But...\nI'm glad you're safe, [PL]...",
"I'm sorry... But...\nI'm glad you're safe, [PL]...",
"Why were you in a place like that?",
"Well... I was...\ntrying to help Erika...",
"Heeey, miss!",
"It looks like you're both safe...\nThank goodness...",
"Thank you so much.\nIf you hadn't been here, Erika would be...",
"Come on, the rescue team is waiting.\nLet's get out of here together.",
"Shall we go, then?",
"Um, please wait a moment.",
"I've decided...\nI'm going to Tsubaki Care Center...!",
"What are you going to do\nat the Care Center?",
"...There's something I want to tell that person.",
"If I don't see them now,\nI think I'll regret it...!",
"Do you mean your stepmother?",
"Yes... My stepmother.",
"Who are you talking about?",
"My... stepmother.",
"Then I'll go with you.",
"Really!?",
"Yeah! I'll go to the Care Center with you!",
"Oh, thank you.\nI was actually worried about going alone...",
"Are you two leaving?",
"I'm sorry, Erika...",
"Thank you so much...!",
"Let's go.",
"No, let me think about it a little longer.",
"Oh... Yes, I understand...",
"I'm sorry, but\nI'll take the helicopter on my own.",
"I see, [PL]...\nI understand.",
"I see, [PL]...\nI understand.",
"If you don't take the helicopter here,\nyou might not get another chance to escape.",
"I understand, [PL]...\nTake care...",
"I understand, [PL]...\nTake care...",
"Aren't you coming with us?",
"I'm sorry, Erika...",
"Wait, let me think about it a little longer.",
"...I understand.",
"Come on, let's get out of here together.",
"B-but...",
"You call her your mother,\nbut she's a complete stranger.",
"Besides, she might not even be\nat Tsubaki Care Center anymore...",
"What...? That's...\nThat's a horrible thing to say...",
"She's the kind of person who moved in\nright after your real mother died, you know?",
"And she was cruel enough to throw away\nthe dress your mother left you!",
"I feel sorry for your real mother!\nI don't want you going to see that woman!",
"Come on! Get on the helicopter with me!",
"...All right.\nI'll get on the helicopter with you, [PL]...!",
"...All right.\nI'll get on the helicopter with you, [PL]...!",
"Yay! You're coming with us!",
"I went too far. I'm sorry.\nLet me think about it a little longer.",
]

UNMARKED = [
"......... Whew...",
"Please! Help them!",
"Please! Erika...!",
"I can't abandon Fujimiya.",
"Let's leave right away.",
"I can't abandon Fujimiya.\nShe's in danger!",
"I'm sorry, but we can't endanger everyone else\nfor the sake of one person.",
"You should make your decision quickly.",
"You're right. It looks dangerous here too.\nLet's leave quickly.",
"I see. Please hurry, then.",
"Wait, please.",
"I'll get on right away.",
"I'm sorry. Please wait a little longer.",
"[PL]...",
"Why are you crying?",
"I'm so glad to see you again...",
"No number of lives would be enough if I kept getting mixed up with you...",
"I'm the one who feels like crying...",
"Why were you in a place like that?",
"Gaze at her without saying a word.",
"Seize the moment and hug her.",
"What are you going to do at the Care Center?",
"Then I'll go with you.",
"I'll take the helicopter on my own.",
"Come on, let's get out of here together.",
"Do you mean your stepmother?",
"Who are you talking about?",
"Yeah! I'll go to the Care Center with you!",
"No, let me think about it a little longer.",
"I've decided to escape on my own!",
"Think about it a little longer.",
"Keep trying to talk Fujimiya into it.",
"Apologize and reconsider.",
"Please!\nHelp my daughter and that young woman!",
"That young woman will be all right, won't she?",
"Has something happened?",
"I'd like your help.",
"Let's give up.",
"It's nothing.",
"Um, could you give me a hand?",
"Oh, yes! Of course!",
"Come on, let's hurry.",
"Let's give up.\nIt's impossible in these conditions.",
"No...\nBut she climbed up there for my daughter...",
"Sorry, it's nothing.",
"I see...",
"See? It's all right now, okay?",
"Uhh... *sob* *sob*...",
"If you're here,\nthat lady will be all right too, won't she?",
"It looks like I can follow the rope from here.",
"Grab the rope.",
"Do nothing.",
"The door won't open...",
"Fujimiya and a little girl are there...\nThey don't seem to have noticed me.",
"A sign has fallen here.",
"Move the sign.",
"Do nothing.",
"No good... It looks like I can't do it alone...",
"Move the sign together.",
"The sign has been moved.",
"Fujimiya is stranded on top of the toll booth.",
"There's no need to come back this way.\nI'd better hurry on.",
"Oh, are you all right?\nIt looks like you can't get through here. Come around the other way.",
]

REASONS = {
0: 'Восстановлено имя Эрики перед 娘; US его опускает.',
1: 'JP оставляет участь девушки недосказанной; US добавляет stuck on it.',
2: 'Восстановлена фамилия JP; US Stephanie и вопросительный знак не перенесены.',
5: 'Восстановлено обращение к Эрике и передача ребёнка; US Beth заменено по JP.',
6: 'Восстановлена фамилия; さあ передано как Come on без добавления очереди.',
7: 'キャー — крик; отрицание No в US не выражено словом в JP.',
8: 'Восстановлено имя Эрики.',
10: '良かった передано Thank goodness; религиозная формула US не обязательна.',
11: 'Сохранена недосказанность まだ; US дописывает положение девушки.',
14: 'Восстановлено とにかく и направление 上; это не просто рекомендация US.',
17: 'Сохранены паузы и степень 本当に; safe соответствует 無事.',
18: 'Тот же JP, что 288; синхронизировано без изменения PL.',
20: '会いたかった означает хотела увидеть; US So am I теряет это.',
21: 'US содержит опечатку и заменяет намеренно резкую метафору обвинением. Восстановлена метафора нескольких жизней.',
22: 'Восстановлено でも и радость о безопасности PL, опущенные US.',
23: 'Тот же JP, что 292; синхронизировано.',
24: 'US добавляет радость встречи; JP только сравнивает желание плакать.',
25: 'Восстановлено извинение и でも; US начинает с Yes.',
26: 'Тот же JP, что 294; синхронизировано.',
28: 'US дописывает ended up stuck there; JP обрывается после попытки помочь Эрике.',
29: 'おねえちゃん — обращение ребёнка к девушке, не имя и не доказательство родства. Heeey, miss сохраняет оклик.',
31: 'Восстановлены имя Эрики и незавершённое условие; my princess — добавление US.',
34: 'JP просит подождать, US заранее утверждает невозможность уйти.',
35: 'Восстановлены 椿 и やっぱり; название по словарю, решение выражено I\'ve decided.',
36: 'Сохранён Care Center в вопросе.',
37: 'Не раскрыто имя/родство/пол あの人 прежде JP.',
38: 'Сохранено предположение と思う; нейтральное them до раскрытия.',
40: 'JP явно повторяет 義母, US только Yes.',
45: 'Восстановлен Care Center и энтузиазм ああ！.',
48: 'US добавляет невозможность сопровождения; JP лишь извиняется, назвав Эрику.',
49: 'JP благодарит, US заменяет благодарность радостью.',
51: 'Сохранены отрицательный ответ и просьба о дополнительном времени.',
53: 'Сохранено 一人で; US его опускает.',
54: 'US добавляет If that\'s what you want; JP сообщает принятие решения.',
55: 'Тот же JP, что 330; синхронизировано.',
57: 'お元気で — прощание Take care; US I gotta go теряет обращение и смысл.',
58: 'Тот же JP, что 334; синхронизировано.',
60: 'Имя Эрики вместо Beth.',
61: 'Восстановлена просьба ещё подумать, опущенная US.',
63: 'US Just forget it сильнее эксплицирует; JP убеждает уйти вместе.',
65: '赤の他人 — намеренно грубое complete stranger; US смягчает до not your real mother.',
66: 'US добавляет смерть; JP только допускает отсутствие в Care Center.',
67: 'Восстановлена оценка ひどい, не просто вопрос US.',
68: 'Сохранён упрёк ような人 и вопросительная подача.',
69: '捨てた — threw away, не US gave away; 形見 — оставшееся на память платье, не favorite.',
70: 'JP выражает жалость к матери и собственное противодействие; US добавляет disgrace и обвинительный вопрос.',
71: 'US добавляет fly far away; JP повелительное приглашение в вертолёт.',
72: '分かりました — согласие, не утверждение правоты US You\'re right.',
73: 'Тот же JP, что 351; синхронизировано.',
75: 'Восстановлено признание 言い過ぎた; US отрицает намерение быть злым, которого JP не обсуждает.',
}

def main():
    queue = read('analysis/segmentation/segments/S03.json')
    jp_catalog = {(x['file'], x['id']): x for x in read('analysis/text/jp_messages.json')}
    us_catalog = {(x['file'], x['id']): x for x in read('analysis/text/undub_messages.json')}
    assert len(MES) == len(queue['mes']) == 76
    assert len(UNMARKED) == len(queue['unmarked']) == 63
    groups = []
    for name, start, end in [('rescue_and_reunion', 0, 33), ('care_center_decision', 33, 63), ('pressure_to_leave', 63, 76)]:
        entries = []
        for i in range(start, end):
            x = queue['mes'][i]
            j, u = jp_catalog[x['file'], x['id']], us_catalog.get((x['file'], x['id']))
            entries.append(dict(id=x['id'], file=x['file'], jp=x['jp'], source_en=u['text'] if u else None,
                target_en=MES[i], reason=REASONS.get(i, 'Смысл JP проверен автором; хороший US сохранён либо пунктуация/паузы приведены к JP.'),
                speaker='unknown', branch_status='thematic_group_not_execution_order', questions=[],
                meaning_status='draft', author_check_status='jp_compared_by_author_not_independent', consistency_status='author_context_pass',
                jp_record=j, source_en_record=u, source_en_pair_status='unique_file_and_full_mes_id_compared_by_author',
                build_status='not_integrated', runtime_verified=False))
        groups.append(dict(key=name, entries=entries))
    write('scene.json', dict(scene_id='S03_toll_booth_rescue_and_departure', segment='S03', source_file='M1_05_00.BIN',
        source_jp_file='extracted/jp/archives/ROOT/OVERLAY/DISC/M1_05_00.BIN', source_en_file='extracted/undub/archives/ROOT/OVERLAY/DISC/M1_05_00.BIN',
        status='draft', layout_status='unwrapped_full_text_not_in_build', runtime_verified=False,
        context_notes=['Тематический порядок не доказывает исполнение.', 'Родство 義母 раскрывается в MES313–316; до этого сохранено нейтральное that person/them.',
        'Ветвь 339–351 намеренно жестока; давление и оскорбления не смягчены.', 'おねえちゃん/お兄ちゃん — обращения ребёнка; родство не добавлено.'], groups=groups))
    audit = audit_file('M1_05_00.BIN')
    options = {o['record_offset'] for c in audit['resolved'] for o in c['options']}
    rows=[]
    for i,x in enumerate(queue['unmarked']):
        y=dict(x)
        y.update(target_en=UNMARKED[i], source_en=None, source_en_pair_status='not_mapped_no_same_offset_assumption',
            reason='Прямой перевод JP с авторской сверкой соседних MES/реакций; US-пара немаркированной записи не установлена.',
            classification='choice_option' if x['record_offset'] in options else ('choice_option_candidate' if x['record_flags']==0x102ffff else 'dialogue_or_interaction_candidate'),
            meaning_status='draft', author_check_status='jp_compared_by_author_not_independent', consistency_status='author_context_pass',
            build_status='not_integrated', runtime_verified=False, questions=[])
        rows.append(y)
    choice_groups=[dict(file=c['file'],call_offset=c['call_offset'], option_keys=[f"{c['file']}:record@0x{o['record_offset']:08X}" for o in c['options']],
        proof=c['proof'],runtime_verified=False) for c in audit['resolved']]
    write('unmarked.json',dict(segment='S03',source_file='M1_05_00.BIN',status='draft',layout_status='unwrapped_full_text_not_in_build',entries=rows,
        choice_groups=choice_groups,unresolved_choice_calls=audit['unresolved']))
    write('choice_audit.json',audit)
    catalog=read('analysis/items/global_catalog.json')['items']
    drafts={537:("Kindergarten Hat","A hat worn by kindergarten children.\nIt stands out even in dark places.", 'US добавляет glow-in-the-dark; JP утверждает лишь заметность в темноте.'),
        520:("Driver's Shirt","A shirt worn by male taxi drivers.\nIt gives a neat, clean impression.", 'Восстановлены 男性 и 清潔なイメージ; US опускает вторую характеристику.'),
        529:("Rubber Boots","Men's rubber boots that let you move\nthrough areas with electrical leakage.", 'Восстановлены 男性用 и 漏電 вместо расплывчатого high electricity areas. Формулировка leakage требует общей редакторской сверки.'),
        209:("Satchel","A leather school satchel\nadvertised as sturdy and long-lasting.", 'Сохранено 売り文句: заявленное достоинство, не безусловный авторский факт.'),
        121:("Umbrella","A basic-design umbrella\nthat keeps the rain off.", 'Восстановлена функция 雨を防ぐ; US generic-looking передаёт только дизайн.'),
        410:("Rain Cloud Compass","A mysterious compass that accompanies\nsomeone long known for bringing rain.", 'Восстановлена игра с 雨男; US описание imagination and creativity не соответствует JP.')}
    items=[]
    for x in catalog:
        if x['item_id'] not in drafts: continue
        a,b,reason=drafts[x['item_id']]
        items.append(dict(key=x['key'], item_id=x['item_id'],global_table_index=x['jp']['index'], category=x['jp']['category'],
            model=x['jp']['model']['text'], source_path='extracted/jp/disc/SLPS_256.06',record_offset=x['jp']['record_offset'],
            jp={f:x['jp'][f]['text'] for f in ('name','description')},source_en={f:x['source_en'][f]['text'] for f in ('name','description')},
            source_en_path='extracted/undub/disc/SLUS_215.01',source_en_record_offset=x['source_en']['record_offset'],
            fields={f:dict(offset=x['jp'][f]['offset'],pointer_offset=x['jp'][f]['pointer_offset'],source_en_offset=x['source_en'][f]['offset'],source_en_pointer_offset=x['source_en'][f]['pointer_offset'],jp_raw_hex=x['jp'][f]['raw_hex'],source_en_raw_hex=x['source_en'][f]['raw_hex']) for f in ('name','description')},
            source_bindings=x,target_en=dict(name=a,description=b),reason=reason,availability_status='model_candidate',
            model_files=['M1_05_00.BIN'],meaning_status='draft',field_meaning_status=dict(name='draft',description='draft'),
            author_check_status='jp_compared_by_author_not_independent',build_status='not_integrated',runtime_verified=False,
            open_checks=['Точная выдача/use ID не подтверждена; ресурс модели не доказывает доступность.', 'Фактические окна списка/описания/экипировки не проверены.']))
    write('items.json',dict(schema_version=1,segment='S03',scope='Six model candidates, twelve fields; availability is unconfirmed.',items=items,documents=[],
        document_status='No assigned document definitions or read text in the segment queue; no claim of exhaustive runtime discovery.'))
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ['extracted/jp/archives/ROOT/OVERLAY/DISC/M1_05_00.BIN','extracted/undub/archives/ROOT/OVERLAY/DISC/M1_05_00.BIN','extracted/jp/disc/SLPS_256.06','extracted/undub/disc/SLUS_215.01']}
    write('manifest.json',dict(segment='S03',scene_sources=['translation/segments/S03/scene.json'],unmarked_sources=['translation/segments/S03/unmarked.json'],
        item_source='translation/segments/S03/items.json',status='draft_author_complete_independent_review_pending',build_status='not_integrated',runtime_verified=False,
        active_build_manifest_changed=False,source_sha256=hashes,required_item_keys=[x['key'] for x in items],required_document_keys=[],
        external_item_dependencies=[dict(key=f'ITEM_{i:04d}',source='translation/chapter1/resource_item_candidates.json',availability_status='model_candidate',binding_status='grant_use_unconfirmed') for i in [4,51,131]],
        counts=dict(mes=76,unmarked=63,item_candidates=6,item_fields=12,documents=0),
        open_checks=['Полная независимая JP-рецензия и отдельная редактура EN.', 'Выдачи/использование шести item ID.', 'Один direct choice call 0x6E74 имеет stack arguments, не разрешён текущим аудитором.', 'Реальные профили окон/буферы/динамическая ширина.', 'Открытый общий риск PIL state/save; константной подмены нет.']))

if __name__ == '__main__':
    main()
