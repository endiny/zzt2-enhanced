"""Save a manually completed review snapshot; never rerun after target edits."""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import check_segment_sources
from check_unmarked_text import structural_records
from find_text import cstring

OUT = Path(__file__).parent
FOLDER = ROOT / 'translation/segments/S04'
read = lambda p: json.loads(p.read_text('utf-8'))
scene = read(FOLDER/'scene.json')
unmarked = read(FOLDER/'unmarked.json')
items = read(FOLDER/'items.json')
global_doc = read(FOLDER/'global_dependencies.json')
shared = read(FOLDER/'shared_context.json')
mes = {e['id']: e for g in scene['groups'] for e in g['entries']}
unm = {e['key']: e for e in unmarked['entries']}
it = {e['key']: e for e in items['items']}
gl = {e['key']: e for e in global_doc['entries']}
findings = []

def uk(n): return f'M1_05_01.BIN:record@0x{n:08X}'
def f(n, keys, jp, en, suggestion, reason, category='editorial', priority='low'):
    findings.append(dict(id=f'S04-R{n:02}', keys=keys, jp=jp, current_en=en,
                         suggested_en=suggestion, reason_ru=reason, category=category,
                         priority=priority, status='open'))
def uf(n, address, suggestion, reason, extra=(), category='editorial', priority='low'):
    e = unm[uk(address)]
    f(n, [e['key'], *extra], e['jp'], e['target_en'], suggestion, reason, category, priority)

uf(1, 0x3C8B0, "I'll look for food a little longer.",
   'もう少し естественно относится к продолжению поиска. A little more food превращает его в количество дополнительной еды и может предполагать уже найденную порцию. Сохранить возможность продолжить поиск, не добавляя количества.', category='meaning_and_editorial', priority='medium')
uf(2, 0x3D2C0, 'Focus on caring for Fujimiya, who looks unwell.',
   'The unwell Fujimiya/Haruka — неестественная конструкция с определённым артиклем перед личным именем. 苦しそう сохраняет наблюдаемое состояние, а 優先 — приоритет ухода. Именной вариант: Focus on caring for Haruka, who looks unwell.', extra=[uk(0x3D2E0)], priority='medium')
uf(3, 0x357C0, "Even these delicious-looking desserts\ndon't make me feel hungry.",
   "Don't give me an appetite — калька. Нужна естественная фраза об отсутствии аппетита, без усиления до отвращения/тошноты.")
uf(4, 0x35820, "I can't go rummaging around in here...\nI'd become an actual criminal...",
   'Rummage through somewhere — неестественная сочетаемость. Around in here исправляет английский и сохраняет отказ из опасения стать настоящей преступницей.')
uf(5, 0x35DC0, 'That monitor has a sharp picture.\nIt\'s made by a company called "EEZO."',
   'Crisp monitor описывает сам прибор вместо качества изображения. きめの細かい относится к детальности изображения/экрана. Не исправлять EEZO на реальную марку EIZO: исходная вымышленная надпись сохраняется.')
uf(6, 0x35AC0, "Just what you'd expect on Christmas Eve...\nLooks like it was pretty crowded.",
   'Christmas Eve, all right неестественно передаёт さすが. Ожидание праздничной толпы уже выражено этим словом; не превращать осмотр прошлого состояния в утверждение, что посетители сейчас присутствуют.')
f(7, ['ITEM_0053:description'], it['ITEM_0053']['jp']['description'], it['ITEM_0053']['target_en']['description'],
  "A souvenir celebrating Geo City's completion. Requires cooking.\nRestores BT continuously for a while.",
  'Geo City completion souvenir — тяжёлая калька цепочки существительных. Celebrating completion передаёт 完成記念, механика непрерывного BT и готовка сохраняются.')
f(8, ['ITEM_0411:description'], it['ITEM_0411']['jp']['description'], it['ITEM_0411']['target_en']['description'],
  'A compass that conveys the heartfelt care of someone dear to you.\nIrresistible on a cold night. Help yourself!',
  "A dear person's heartfelt care — буквальная неестественная конструкция. Перестановка сохраняет 大切な人の真心 и игривое сравнение компаса с супом; не объявляет предмет реальной едой и не заменяет potage на porridge.")
for number, key, suggestion, reason in [
    (9, 'SLPS_256.06:record@0x00344510', 'Cooking will now begin.',
     'これから料理を始めます — объявление начала, не приказ Start cooking now. Нейтральное сообщение не добавляет субъекта I/we. Точный вызывающий путь пока только соседний cooking-context candidate, поэтому не превращать эту редактуру в утверждение runtime.'),
    (10, 'SLPS_256.06:record@0x003445F0', 'Cooking will be canceled.',
     '料理をとりやめます — сообщение об отмене, не императив/пункт выбора Cancel cooking. Флаги этого record отличаются от option records344570/344590/344610. Нейтральное объявление сохраняет отсутствие субъекта; точный вызывающий путь остаётся отдельной проверкой.')]:
    e=gl[key]
    f(number, [key], e['jp'], e['target_en'], suggestion, reason, 'message_modality', 'medium')
f(11, ['SLPS_256.06:record@0x00344570','SLPS_256.06:record@0x00344590','SLPS_256.06:record@0x00344610'],
  '追加する / やめておく / 料理する', 'S04: Add / Leave it. / Cook; S02: Add. / Cancel. / Cook.',
  'Shared-target decision required; for example Add. / Leave it. / Cook. in both segment references.',
  'Три exact ELF record-key пересекаются с S02. Add/Cook различаются пунктуацией; やめておく переведено Cancel вS02 и Leave it вS04. Обе формы допускают контекстное прочтение отказа от текущего действия; это не доказательство, что кнопка всегда отменяет весь cooking. Нужна одна общая цель либо явно обоснованные размещения по вызовам, без утверждения готовности общего G03.', 'shared_source_consistency', 'medium')

questions=[
    dict(keys=['MES_01_05_01_337_EVE',uk(0x3B910)],jp='ちっ　手のかかる女だなあ',
         question_ru='Handful может звучать мягче/ласковее сохранённого US such a pain. В текущем контексте Tch и упрёк больной женщине сохраняют грубость, поэтому не считаю доказанным смягчением. Координатору отдельно оценить тон; удачное US pain допустимо сохранить.',status='editorial_tone_decision'),
    dict(keys=[uk(0x3C630)],jp='私のことより、あの人を\n手伝ってあげてください…',
         question_ru='That man добавляет пол к あの人, который согласуется с подразумеваемым просителем помощи, но точная ветвь и говорящий не доказаны одной соседней записью. При отсутствии привязки допустимо please go and help them; не считать текущий man доказанной ошибкой.',status='script_context_pending'),
    dict(keys=['MES_05_03_00_157_EVE','MES_05_03_00_166_EVE'],jp='連れ',
         question_ru='Companion сохраняет неопределённость отношений и допустимо для S04. Не переносить ни friend изUS, ни конкретные роли S21 автоматически на S04. При будущей рецензииS21 перечитать полный контекст; одинаковые ID не равны глобальной замене.',status='cross_segment_boundary_preserved')]
(OUT/'findings.json').write_text(json.dumps(dict(segment='S04',reviewer='/root/reviewer',date='2026-11-28',status='full_manual_review_completed_corrections_pending',findings=findings,context_questions=questions),ensure_ascii=False,indent=2)+'\n','utf-8')

# Check the independently read S21 counterparts against immutable source bytes.
s21raw=check_segment_sources.source('jp','archives/ROOT/OVERLAY/DISC/M5_03_00.BIN')
s21us=check_segment_sources.source('undub','archives/ROOT/OVERLAY/DISC/M5_03_00.BIN')
s21unm={e['key']:e for e in structural_records(s21raw,'M5_03_00.BIN')}
for pair in shared['shared_mes']:
    assert mes[pair['s04_key'][1]]['jp']==pair['s04_jp']
    for counterpart in pair['s21_matches']:
        base=struct.unpack_from('<I',s21raw,8)[0]
        offset=struct.unpack_from('<I',s21raw,counterpart['text_pointer_offset'])[0]-base
        text,raw=cstring(s21raw,offset)
        assert text==counterpart['jp']==pair['s04_jp'] and raw.hex()==counterpart['raw_hex']
for pair in shared['shared_unmarked']:
    assert unm[pair['s04_key']]['jp']==pair['jp']
    for key in pair['s21_keys']: assert s21unm[key]['jp']==pair['jp']

by={}
for e in findings:
    for k in e['keys']:by.setdefault(k,[]).append(e['id'])
rows=[]
def add(key,cat,jp,en,us):rows.append(dict(key=key,category=cat,jp=jp,reviewed_target_en=en,source_en=us,manual_jp_review='completed',manual_english_read='completed',finding_ids=by.get(key,[]),result='correction_proposed' if key in by else 'reviewed_no_additional_finding',layout_checked=False,runtime_checked=False))
for e in mes.values():add(e['id'],'MES',e['jp'],e['target_en'],e['source_en'])
for e in unm.values():add(e['key'],'unmarked',e['jp'],e['target_en'],e['source_en'])
for e in it.values():
    for field in ('name','description'):add(e['key']+':'+field,'item_field',e['jp'][field],e['target_en'][field],e['source_en'][field])
for e in gl.values():add(e['key'],'global_dependency',e['jp'],e['target_en'],e.get('source_en'))
assert len(rows)==len({r['key'] for r in rows})==340
external=[]
for dep in read(FOLDER/'manifest.json')['external_item_dependencies']:
    original=next(e for e in read(ROOT/dep['source'])['items'] if e['key']==dep['key'])
    external.append(dict(key=original['key'],source=dep['source'],jp=original['jp'],source_en=original['source_en'],reviewed_target_en=original['target_en'],result='existing_dependency_reviewed_no_additional_finding',runtime_checked=False))
paths=list(FOLDER.glob('*.json'))+[FOLDER/'scene-card.md',FOLDER/'journal.md',FOLDER/'drafts.py',FOLDER/'prepare.py']+list((ROOT/'translation/glossary').glob('*'))
paths += [ROOT/e['source'] for e in read(FOLDER/'manifest.json')['external_item_dependencies']]
for edition,elf in [('jp','SLPS_256.06'),('undub','SLUS_215.01')]:
    paths.append(ROOT/f'extracted/{edition}/disc/{elf}')
    for file in ('M1_05_01.BIN','M5_03_00.BIN'):paths.append(ROOT/f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{file}')
coverage=dict(segment='S04',reviewer='/root/reviewer',date='2026-11-28',independent_of_author=True,
              source_hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
              coverage_counts=dict(mes=148,unmarked=139,item_fields=44,global_dependencies=9,total=340),entries=rows,
              external_item_dependencies=external,shared_s21_review=dict(shared_mes=30,shared_unmarked=93,full_context_jp_read=True,jp_counterpart_bytes_checked=True,translations_scope='S04_only_S21_not_approved'),
              shared_s21_evidence=shared,source_validation=check_segment_sources.check('S04'),
              choices=read(FOLDER/'choice_audit.json'),meaning_review_status='completed_findings_open',
              english_editorial_status='completed_findings_open_coordinator_pass_still_required',layout_checked=False,build_checked=False,runtime_checked=False)
(OUT/'coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n','utf-8')
print('S04:340reviewedkeys,11findings,30sharedMES+93unmarked JP sourcebound;3externaldependencies')
