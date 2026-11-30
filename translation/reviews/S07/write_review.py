"""Persist the completed manual S07 review, not an automatic approval."""
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
import check_segment_sources
FOLDER=ROOT/'translation/segments/S07';OUT=Path(__file__).parent
read=lambda p:json.loads(p.read_text('utf-8'))
s=read(FOLDER/'scene.json');u=read(FOLDER/'unmarked.json');i=read(FOLDER/'items.json')
m={e['id']:e for g in s['groups'] for e in g['entries']};un={e['key']:e for e in u['entries']};it={e['key']:e for e in i['items']}
findings=[]
def f(number,keys,jp,en,suggestion,reason,category='editorial',priority='low'):
 findings.append(dict(id=f'S07-R{number:02}',keys=keys,jp=jp,current_en=en,suggested_en=suggestion,reason_ru=reason,category=category,priority=priority,status='open'))
e=m['MES_01_09_00_035_EVE']
f(1,[e['id']],e['jp'],e['target_en'],"It's a vicious virus... But if you can make what's on this disc public, son, you'll be the savior of the world.",
  'Make this disc public звучит как буквальное обнародование физического диска. 公開 здесь относится к содержащейся на нём информации; make what is on this disc public естественно раскрывает ту же метонимию, не добавляя research/cure/данные о конкретном лечении. Публичность и громкое обещание спасения мира сохраняются.',priority='medium')
e=un['M1_09_00.BIN:record@0x00037E60']
f(2,[e['key']],e['jp'],e['target_en'],"There's no time to worry about that! We have to hurry!",
  'I cannot worry about that звучит как эмоциональная неспособность беспокоиться. 気にしていられない в связке с とにかく急ごう означает, что нельзя задерживаться на этом. No time естественно передаёт практическое торопливое пренебрежение, не делая героя заботливее.',priority='medium')
for number,key,suggestion,reason in [
 (3,'ITEM_0416','A compass featuring Media Tower, the landmark tower of Tomisaka.',
  'A compass of Media Tower — неестественная связь предмета и изображённой достопримечательности. Featuring сохраняет содержание без неподтверждённого утверждения конкретного способа моделирования/изготовления.'),
 (4,'ITEM_0463',"A compass shaped like a king crab, a winter delicacy that's delicious both boiled and as sashimi.",
  'A winter delicacy delicious both... — тяжёлая конструкция. That is оформляет естественное придаточное, сохраняя обе формы подачи и сезонность. Не превращать описание компаса в новый съедобный предмет.')]:
 e=it[key];f(number,[key+':description'],e['jp']['description'],e['target_en']['description'],suggestion,reason)
f(5,['context.md:current_counts','author-notes.md:current_counts'],'После переноса ITEM0053/0181 в зависимости:7локальных предметов/14полей,5внешних зависимостей.',
  'Карточка и журнал описывают9локальных предметов/18полей и3внешние зависимости как текущий результат.',
  'Append a dated coordinator reconciliation note:7local items/14fields,5external dependencies; preserve the9/18author snapshot explicitly as historical.',
  'История автора верна для его первоначального snapshot, но текущий manifest/items после дедупликации другой. Нельзя выдавать author-source-check старого snapshot за проверку текущего; нужна явная отметка перехода, без удаления истории.',category='review_metadata')
questions=[
 dict(keys=['MES_01_09_00_028_EVE'],jp=m['MES_01_09_00_028_EVE']['jp'],current_en=m['MES_01_09_00_028_EVE']['target_en'],
      note_ru='JP опускает субъект 行けん; そちら указывает к стороне адресата и допускает чтение I cannot get over there. Metadata0x1000016 соответствует ID22 (отец), что согласуется с текущим чтением, но не доказывает положение/движение в кадре. US you cannot go there/wrong way тоже не доказательство. Оставить текущий target до script/runtime и смягчить reason, который пока категорически утверждает субъект JP.',status='script_direction_subject_pending'),
 dict(keys=['ITEM_0145'],jp=it['ITEM_0145']['jp'],note_ru='Проверены name/description и сохранён PIL,2 с английским порядком Satoshi[PIL,2]. Satoshi — предложенное чтение聡. Сюжетный диск033–051 не привязан кодом к ID0145; модель отсутствует, source_mes_keys лишь тематические. Статус textual_candidate сохраняется, source_bound/runtime_available не присваиваются.',status='exact_grant_ID_pending'),
 dict(keys=['Hasuno Building','Carton-kun','Satoshi','Zettai Zetsumei Toshi3'],jp='蓮野ビル / カートンくん / 聡 / 絶体絶命都市３',
      note_ru='Рабочие передачи и романизации прочитаны и не объявлены официальными. Heave-ho вITEM0415 сохраняет четыреどっこい и усилие, а не автоматически заменяет их на выдуманный звук chug. Шкафные management records не объявлены читаемым документом.',status='proposed_terms_not_official'),
 dict(keys=['M1_07_00.BIN','M1_09_00.BIN'],jp='Выборы и переходы',
      note_ru='Direct call audit:0в обоих файлах. Перечитаны все похожие на выборы unmarked и реакции, но состав/порядок меню не доказан этим способом;0не значит отсутствие выбора в игре. Скриптовые переходыS06→S07/M1_09 тоже не установлены по номеру ресурса.',status='menu_and_boundary_script_pending')]
(OUT/'findings.json').write_text(json.dumps(dict(segment='S07',reviewer='/root/reviewer',date='2026-11-28',status='full_manual_review_completed_corrections_pending',findings=findings,context_questions=questions),ensure_ascii=False,indent=2)+'\n','utf-8')
by={}
for e in findings:
 for k in e['keys']:by.setdefault(k,[]).append(e['id'])
rows=[]
def add(k,c,jp,en,us,file):rows.append(dict(key=k,file=file,category=c,jp=jp,reviewed_target_en=en,source_en=us,manual_jp_review='completed',manual_english_read='completed',finding_ids=by.get(k,[]),result='correction_proposed' if k in by else 'reviewed_no_additional_finding',layout_checked=False,runtime_checked=False))
for e in m.values():add(e['id'],'MES',e['jp'],e['target_en'],e['source_en'],e['jp_record']['file'])
for e in un.values():add(e['key'],'unmarked',e['jp'],e['target_en'],e['source_en'],e['file'])
for e in it.values():
 for field in ('name','description'):add(e['key']+':'+field,'item_field',e['jp'][field],e['target_en'][field],e['source_en'][field],'SLPS_256.06')
assert len(rows)==len({r['key'] for r in rows})==94
ext=[]
for dep in i['external_item_dependencies']:
 e=next(e for e in read(ROOT/dep['source'])['items'] if e['key']==dep['key'])
 assert e['target_en']==dep['target_en']
 ext.append(dict(key=e['key'],source=dep['source'],jp=e['jp'],source_en=e['source_en'],reviewed_target_en=e['target_en'],result='dependency_snapshot_matches_no_additional_meaning_finding',runtime_checked=False))
paths=list(FOLDER.glob('*.json'))+[FOLDER/'context.md',FOLDER/'author-notes.md',FOLDER/'prepare_sources.py']+list((ROOT/'translation/glossary').glob('*'))+[ROOT/e['source'] for e in i['external_item_dependencies']]
for edition,elf in [('jp','SLPS_256.06'),('undub','SLUS_215.01')]:
 paths.append(ROOT/f'extracted/{edition}/disc/{elf}')
 for file in ('M1_07_00.BIN','M1_09_00.BIN'):paths.append(ROOT/f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{file}')
coverage=dict(segment='S07',reviewer='/root/reviewer',date='2026-11-28',independent_of_author=True,coverage_counts=dict(mes=60,unmarked=20,item_fields=14,local_items=7,total=94),source_hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},entries=rows,external_item_dependencies=ext,external_field_count=10,disk_binding_status='textual_candidate_exact_grant_ID_unverified',choices=read(FOLDER/'choice-evidence.json'),source_validation=check_segment_sources.check('S07'),meaning_review_status='completed_context_questions_remain',english_editorial_status='findings_open_coordinator_pass_still_required',layout_checked=False,build_checked=False,runtime_checked=False)
(OUT/'coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n','utf-8')
print('S07:94manualreviewedkeys,4targetfindings+metadata,5externaldeps/10fields;sourcecheckpassed')
