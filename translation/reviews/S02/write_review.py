"""Persist completed manual S02 review; this script does not infer meaning."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import check_segment_sources

FOLDER = ROOT / 'translation/segments/S02'
OUT = Path(__file__).parent
read = lambda p: json.loads(p.read_text('utf-8'))
scene = read(FOLDER / 'scene.json')
unmarked = read(FOLDER / 'unmarked.json')
items = read(FOLDER / 'items.json')
mes = {e['id']: e for g in scene['groups'] for e in g['entries']}
unm = {e['key']: e for e in unmarked['entries']}
it = {e['key']: e for e in items['items']}

findings = []

def finding(number, keys, jp, current, suggested, reason, category='editorial', priority='medium'):
    findings.append(dict(id=f'S02-R{number:02}', keys=keys, jp=jp,
                         current_en=current, suggested_en=suggested,
                         category=category, priority=priority,
                         reason_ru=reason, status='open'))

def mkey(n): return f'MES_01_03_00_{n:03}_EVE'
def ukey(n, file='M1_03_00.BIN'): return f'{file}:record@0x{n:08X}'
def mf(num, n, suggestion, reason, extra=(), category='editorial', priority='medium'):
    e = mes[mkey(n)]
    finding(num, [mkey(n), *extra], e['jp'], e['target_en'], suggestion, reason, category, priority)
def uf(num, n, suggestion, reason, file='M1_03_00.BIN', category='editorial', priority='medium'):
    e = unm[ukey(n, file)]
    finding(num, [e['key']], e['jp'], e['target_en'], suggestion, reason, category, priority)

mf(1, 283, "It's okay. Does thunder bother you?",
   'Do you dislike thunder? грамматически верно, но звучит как анкетный вопрос после испуга. Bother естественно передаёт 雷はきらい без добавления защиты героя из US.')
mf(2, 322, 'Neither your father nor that woman gave enough thought to your feelings.',
   'Оба субъекта исходника восстановлены правильно. Far too indifferent to your feelings звучит формально в личном разговоре; новая редакция передаёт 無頓着すぎる без добавления намеренного злого умысла.', priority='low')
mf(3, 371, "That's terrible! You were being unbelievably childish!",
   'にもほどがある — возмущение чрезмерной незрелостью, а не буквальный предел допустимой незрелости. Сохранить намеренно жёсткий упрёк и синхронный вариант.', extra=[ukey(0x26770)])
mf(4, 410, 'Honestly! What a pain!',
   "What a pain you've been может звучать как жалоба на длительное поведение повара; здесь いい迷惑 — раздражение из-за нынешнего происшествия. Убрать лишний длительный аспект, сохранить грубую, неуместную жалобу вместо сочувствия.", extra=[ukey(0x26D50)])
uf(5, 0x25B30, 'Mmm! Delicious!!!\nI could eat this all day!',
   'I could eat any amount of this — калька. All day — обычная разговорная гипербола безграничного аппетита, а не сообщение о новом событии или времени. Сохранить восторженную оценку еды.', priority='low')
uf(6, 0x26FD0, "I'm so hungry I'm dizzy.\nCan't we get cooking soon...?",
   '料理できないかな выражает желание скорее иметь возможность приготовить еду. Food would be ready переносит акцент на ожидание уже готовящейся еды. Не объявлять состояние cooking-системы по этому варианту.', category='meaning_and_editorial')
uf(7, 0x27310, 'To think the house I stretched my budget to buy is flooded...',
   'Stretched myself без финансового уточнения звучит неестественно и неясно. 無理して買った в жалобе на купленный дом означает покупку с финансовым напряжением; budget делает этот смысл понятным без выдуманных долгов или ипотеки.')
uf(8, 0x30FA0, "There are lots of drinks here\nthat I don't often see.",
   "I haven't seen much before — неестественное сочетание о разновидностях напитков. Don't often see передаёт あまり見たことのない без объявления, что герой никогда их не видел.", file='M1_04_00.BIN', priority='low')
finding(9, ['ITEM_0176:description'], it['ITEM_0176']['jp']['description'],
        it['ITEM_0176']['target_en']['description'],
        'A mineral-rich soup that requires cooking. Continuously restores small amounts of BT for a while.',
        'JP 少し回復し続ける задаёт продолжающееся восстановление малыми порциями. Slowly restores a little может читаться как небольшой суммарный эффект. Явное continuously и small amounts согласуют механику с внешним ITEM0178 (большие порции); BT и необходимость готовить сохранены.', 'mechanic_wording')
finding(10, ['ITEM_0179:description'], it['ITEM_0179']['jp']['description'],
        it['ITEM_0179']['target_en']['description'],
        'Oden infused with plenty of flavor. Requires cooking and prevents BT from dropping for a long time.',
        'Thoroughly absorbed flavor — неестественная буквальная конструкция. Infused with plenty of flavor передаёт よく味がしみた без добавления конкретных ингредиентов/способа приготовления. Эффект и длительность не меняются.')
mf(11, 359, "Haruka... What's done is done.\nShe didn't mean any harm.",
   "It can't be helped — калька успокаивающего оправдания уже выброшенного платья. What's done is done естественно передаёт здесь 仕方ない; отец по-прежнему оправдывает жену отсутствием злого умысла, не отрицая её действие.", priority='low')
uf(12, 0x310C0, "It's a terminal for expressway information.",
   'Displaying может создать впечатление текущего вывода информации, тогда как соседний осмотр310E0 говорит, что сейчас ничего не отображается. For описывает назначение, как JP 表示する端末.', file='M1_04_00.BIN', priority='low')

findings_doc = dict(segment='S02', reviewer='/root/reviewer', review_date='2026-11-28',
                    status='full_manual_review_completed_corrections_pending', findings=findings,
                    context_questions=[
                        dict(keys=[ukey(0x27130), ukey(0x271B0)],
                             jp='きゅ、救助しないといけないのは\nわかっているんですが… / シェフの格好をした人が\nこの先で落ちそうに！',
                             question_ru='Him/man согласуются с поваром по соседним сценам, но точный runtime-говорящий/объект не установлен одним физическим соседством записей. Сохранить ограничение контекста, не выдавать за доказанный дефект перевода.', status='runtime_context_pending'),
                        dict(keys=['ITEM_0407:name'], jp='トロットビークルコンパス',
                             question_ru='Trot Vehicle — рабочая передача JP-названия, а не официально подтверждённый английский термин. Не переносить US Steambot автоматически; решение координатора о словаре должно сохранять этот статус.', status='proposed_term_not_official')])
(OUT / 'findings.json').write_text(json.dumps(findings_doc, ensure_ascii=False, indent=2)+'\n', 'utf-8')

by = {}
for f in findings:
    for key in f['keys']: by.setdefault(key, []).append(f['id'])
rows = []
def add(key, category, jp, en, us):
    rows.append(dict(key=key, category=category, jp=jp, reviewed_target_en=en,
                     source_en=us, manual_jp_review='completed', manual_english_read='completed',
                     finding_ids=by.get(key, []), result='correction_proposed' if key in by else 'reviewed_no_additional_finding',
                     layout_checked=False, runtime_checked=False))
for e in mes.values(): add(e['id'], 'MES', e['jp'], e['target_en'], e['source_en'])
for e in unm.values(): add(e['key'], 'unmarked', e['jp'], e['target_en'], e['source_en'])
for e in it.values():
    for field in ('name', 'description'):
        add(e['key']+':'+field, 'item_field', e['jp'][field], e['target_en'][field], e['source_en'][field])
for e in items['inventory_ui']: add(e['key'], 'inventory_ui', e['jp'], e['target_en'], e['source_en'])
assert len(rows) == len({e['key'] for e in rows}) == 275
external = read(ROOT / 'translation/chapter1/resource_item_candidates.json')
external_map = {e['key']: e for e in external['items']}
external_review = []
for dep in items['external_item_dependencies']:
    e = external_map[dep['key']]
    assert dep['target_en'] == e['target_en']
    external_review.append(dict(key=e['key'], jp=e['jp'], source_en=e['source_en'], reviewed_target_en=e['target_en'],
                                result='existing_dependency_references_match_no_additional_meaning_finding',
                                note='Saucepan omission of 高級 in name is user-approved' if e['key']=='ITEM_0059' else '',
                                availability_checked=False, runtime_checked=False))
paths = list(FOLDER.glob('*.json')) + [FOLDER/'context.md', FOLDER/'author-notes.md', FOLDER/'prepare_sources.py',
         ROOT/'translation/chapter1/resource_item_candidates.json'] + list((ROOT/'translation/glossary').glob('*'))
for edition, elf in [('jp', 'SLPS_256.06'), ('undub','SLUS_215.01')]:
    paths.append(ROOT/f'extracted/{edition}/disc/{elf}')
    for file in ('M1_03_00.BIN', 'M1_04_00.BIN'):
        paths.append(ROOT/f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{file}')
coverage = dict(segment='S02', reviewer='/root/reviewer', date='2026-11-28', independent_of_author=True,
                source_hashes={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                coverage_counts=dict(mes=126, unmarked=108, item_fields=38, inventory_ui=3, documents=0,total=275),
                external_dependencies_reviewed_separately=external_review,
                method_ru='Вручную весь JP-контекст до EN/US, затем все275ключей, меню/реакции и отдельные10полей пяти внешних зависимостей. Статус не присвоен по скрипту.',
                source_validation=check_segment_sources.check('S02'), entries=rows,
                choices=read(FOLDER/'choice-evidence.json'), meaning_review_status='completed_findings_open',
                english_editorial_status='completed_findings_open_coordinator_pass_still_required',
                layout_status='not_checked_unknown_profiles_and_arrows', build_status='not_integrated', runtime_status='not_checked')
(OUT/'coverage.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2)+'\n','utf-8')
print(f'S02: {len(rows)} reviewed keys, {len(findings)} findings, {len(external_review)} external dependencies')
