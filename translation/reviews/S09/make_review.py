"""Save the completed independent manual review and exact snapshot coverage."""
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from check_segment_sources import check
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
folder='translation/segments/S09/'
scene=read(folder+'scene.json');um=read(folder+'unmarked.json');items=read(folder+'items.json')
mes=[x for g in scene['groups'] for x in g['entries']]
assert len(mes)==189 and len(um['entries'])==102 and len(items['items'])==4
expected={'scene.json':'5e012a0ef9a131e8921ef6629df9f62275704445f33049f615eaca74761bb364','unmarked.json':'6067cd49d58bc54cc2cf545caf239a0da873c911db7a3f459c09a0b0b0e10f1b','items.json':'c8ade2533ce546effa02d04800bcbbe9093eb9f78b3fbed8595363044d10c784'}
assert all(sha(folder+p)==h for p,h in expected.items()),'Snapshot changed during review; do not approve unseen revision.'
coverage=[]
for x in mes:
    coverage.append(dict(key=x['jp_record']['file']+':'+x['id'],category='MES',jp=x['jp'],source_us=x['source_en'],target_en_reviewed=x['target_en'],source_record=x['jp_record'],
        jp_read_independently_before_en=True,meaning_reviewed=True,english_editorial_read=True,commands_and_names_manually_compared=True))
for x in um['entries']:
    coverage.append(dict(key=x['key'],category='unmarked',jp=x['jp'],source_us=None,target_en_reviewed=x['target_en'],us_status='not_mapped_no_speculative_pairing',
        jp_read_independently_before_en=True,meaning_reviewed=True,english_editorial_read=True,commands_and_names_manually_compared=True))
for x in items['items']:
    for f in ('name','description'):
        coverage.append(dict(key=x['key']+'.'+f,category='item_field',jp=x['jp'][f],source_us=x['source_en'][f],target_en_reviewed=x['target_en'][f],
            jp_read_independently_before_en=True,meaning_reviewed=True,english_editorial_read=True))
assert len(coverage)==299 and len({x['key'] for x in coverage})==299
lookup={x['key']:x for x in coverage}
definitions=[
('S09-JP-01',2,'M2_04_00.BIN:MES_02_04_00_408_EVE','meaning',
 'В связном разговоре о найденном ноже/отпечатках 身に覚えがない — отсутствие осознания причастности/оснований обвинения. Текущее remember doing anything like that звучит как возможный поступок, который она забыла. Это меняет невиновность на вопрос памяти.',
 "But you don't know anything about it, right?",'Сохранить хороший US либо естественное But you had nothing to do with it, right? после финальной JP-сверки.'),
('S09-JP-02',2,'M2_03_00.BIN:MES_02_03_00_177_EVE','meaning',
 '射殺 прямо означает убить выстрелом. Shoot не гарантирует смертельного исхода и ослабляет циничное оправдание намеренного убийства. 殺 не следует терять, как и нарочитую холодность/оборванность.',
 'Had to shoot dead a dangerous criminal who resisted being taken in...\nWell, it happens all the time...', 'Возможно более гладкий английский: A dangerous criminal resisted being taken in. Had no choice but to shoot her dead... Well, it happens all the time... Не добавлять новые игровые реплики.'),
('S09-JP-03',2,'M2_04_00.BIN:record@0x0005E5E0','meaning',
 'いつも見る側 указывает на привычно видимую сторону/ракурс кассы. JP не говорит other side. Текущий EN утверждает противоположное положение говорящей относительно кассы без подтверждения в тексте. Точную геометрию объекта в игре не проверяли; исправление должно убрать неподтверждённое other.',
 "This is the side of a register I'm used to seeing.", 'Короткий вариант: The familiar side of a cash register. Не выдавать конкретную cashier/customer сторону за проверенную по тексту.'),
('S09-JP-04',3,'M2_03_00.BIN:MES_02_03_00_169_EVE','precision',
 '鋭利 — острый, режущий. Текущий bladed weapon передаёт класс орудия, но опускает прямо указанную характеристику из судебно-медицинского ответа. Восстановить sharp без догадки о конкретном stabbing или модели ножа.',
 'He bled to death from wounds caused by a sharp blade.', 'В текущем US есть stabbing/knife, более узкие, чем JP. Их не переносить без дополнительного основания.'),
('S09-EN-01',3,'M2_03_00.BIN:MES_02_03_00_000_EVE','editorial_candidate',
 'JP намеренно обрывает условие/надежду после того, как героиня добежала. Отсутствие главной части не является смысловой ошибкой. Но If I have made it this far звучит книжно и теряет запинку こ、ここ. Нужен отдельный редакторский выбор без добавления конкретного места укрытия или обещанной безопасности из US.',
 "N-now that I've made it this far...!", 'Это кандидат редакции, не обязательное независимое смысловое исправление. Сохранить незавершённость и затем сверить JP; If должен остаться только если редактор считает его естественным в сцене.'),
]
findings=[]
for ident,priority,key,kind,reason,proposal,note in definitions:
    x=lookup[key]
    findings.append(dict(id=ident,key=key,priority=priority,kind=kind,jp=x['jp'],source_us=x['source_us'],target_en_reviewed=x['target_en_reviewed'],reason_ru=reason,proposed_target_en=proposal,note_ru=note,
        decision='pending_coordinator',status='open'))
catalog={x['key']:x for x in read('analysis/items/global_catalog.json')['items']}
external=[]
for x in items['external_item_dependencies']:
    external.append(dict(key=x['key'],authority=x['source'],authority_sha256=sha(x['source']),jp={f:catalog[x['key']]['jp'][f]['text'] for f in ('name','description')},target_snapshot_reviewed=x['target_en'],
        status='jp_target_consistency_read_no_new_findings',availability_status='model_candidate_not_grant_proof'))
report=dict(segment='S09',reviewer='/root/author_s03',reviewer_role='independent_reviewer_not_S09_author',author='/root/author_s02',date='2026-11-28',
    procedure_ru=['Полный JP189MES/102unmarked/8новыхitem-полей прочитан самостоятельно до целевыхEN и US.', 'Затем каждая из299новых записей/полей сравнена с JP; все189MES также с US, unmarkedUS не угадывался.',
        'Полные разговоры, выборы/реакции, отрицания/условия/уверенность/причинность, грубость, PL/PIL/PIF и числа прочитаны в контексте. Затем весь связный EN прочитан отдельно.',
        'Проверены также JP/EN44поля22внешних предметных зависимостей: без новых замечаний. Это не проверка выдачи.', 'Два кандидата координатора получены до начала; они приняты только после самостоятельного полного JP-чтения и сравнения с EN. Дополнительно найдены射殺/鋭利.'],
    reviewed_snapshot_sha256=expected,additional_snapshot_sha256={p:sha(folder+p) for p in ['manifest.json','context.md','choice-evidence.json','binding_questions.json']},
    coverage_counts=dict(mes=189,unmarked=102,item_fields=8,total_new=299,external_items=22,external_fields=44),coverage=coverage,external_dependency_consistency=external,
    findings=findings,semantic_status='complete_review_with_open_findings_not_approved',english_editorial_status='full_read_with_one_additional_candidate',source_validation=check('S09'),
    accepted_context_ru=['はい после вопроса ケガはない передано No в ответ на Are you hurt: верно по связному диалогу.', 'Совет про handcuffs JP365 не дополнен boyfriend из US.',
        'Резкие coward/murderer/fooling у Aoyama сохранены; игрока не делают мягче, обвинения полицейских не объявляются фактом.', 'Пять повторов knife/blood/fingerprints/location синхронны; PIL→PIF и дубли имён сохранены.',
        'Новости сохраняют160cm,розовый свитер,наручники,4имени,CareCenter и степень критического состояния. Proposed чтения не являются official.', 'Все8новыхitem-полей и44external-поля сопоставлены сJP; новых смысловых замечаний нет. Формы/окна моделей не подтверждены.'],
    limitations_ru=['Реальные окна/пагинация/имена/ветвления/выдачи/use/read/runtime не проверялись. Файловая проверка не доказывает их.', 'Новые proposed имена/романизации/термины требуют координатора и не становятся официальными.', 'После изменения целей нужно повторно проверить изменённые ключи и сохранить новый SHA; этот review относится к точному исходному snapshot.', 'ISO/RU/build/extracted/авторские цели S09 этим рецензентом не менялись.'])
(HERE/'review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(coverage=report['coverage_counts'],findings=len(findings),source_validation=report['source_validation']),ensure_ascii=False))
