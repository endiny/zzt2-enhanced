"""Persist a completed manual JP-first review, not automated meaning approval."""
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
import check_segment_sources
FOLDER=ROOT/'translation/segments/S08';OUT=Path(__file__).parent
read=lambda p:json.loads(p.read_text('utf-8'))
manifest=read(FOLDER/'manifest.json')
scenes=[read(ROOT/p) for p in manifest['scene_sources']]
u=read(FOLDER/'unmarked.json');items=read(FOLDER/'items.json')
m={e['id']:e for s in scenes for g in s['groups'] for e in g['entries']}
un={e['key']:e for e in u['entries']};it={e['key']:e for e in items['items']};docs={e['key']:e for e in items['documents']}
findings=[]
def f(n,keys,jp,en,suggestion,reason,category='editorial',priority='medium'):
 findings.append(dict(id=f'S08-R{n:02}',keys=keys,jp=jp,current_en=en,suggested_en=suggestion,reason_ru=reason,category=category,priority=priority,status='open'))
keys=[f'MES_02_01_00_{n:03}_EVE' for n in (115,116,139,104,69)]
f(1,keys+['M2_01_00.BIN:record@0x00024F70'],[m[k]['jp'] for k in keys]+[un['M2_01_00.BIN:record@0x00024F70']['jp']],
  [m[k]['target_en'] for k in keys]+[un['M2_01_00.BIN:record@0x00024F70']['target_en']],
  ['Big bro?','...Big bro? You\'re in here, aren\'t you?','Big bro? What\'s wrong...?','Big bro!!','Big bro!?','Big bro...\nHow could this happen to you...?'],
  'Brother как непосредственное обращение звучит формально/неестественно. Big bro сохраняет реальное старшинство и ласковоеお兄ちゃん, не добавляя Satoshi/David доJPподписи. Оттенок детскости — культурный компромисс, но не противоречит воспоминаниям о детстве/подарку и уязвимому тону сцены. Bro разговорнее и может звучать панибратски. Referent my brother в повествовании оставляем; это не глобальная замена неродственныхお兄ちゃん издругих сцен. В24F70 восстанавливается именно оклик вместо добавленного Why.',category='address_and_editorial')
def mf(n,key,suggestion,reason,priority='medium'):
 e=m[key];f(n,[key],e['jp'],e['target_en'],suggestion,reason,priority=priority)
mf(2,'MES_02_01_00_076_EVE',"I'm from Nirasawa Police Station.\nWe received a call. Is everything all right?",
   '韮沢署のものです — представление полицейского. Изолированное название Nirasawa Police Station звучит как телефонный ответ учреждения; полное представление естественно и сохраняет его принадлежность станции, без нового звания/имени.')
mf(3,'MES_02_02_00_364_EVE','Please!\nTake another thorough look at the case!',
   'Investigate it properly one more time — заметная калька отчаянной просьбыもう一度ちゃんと調べて. Новая редакция сохраняет повторную тщательную проверку, не добавляет требования найти конкретного убийцу изUS.')
mf(4,'MES_02_02_00_445_EVE',"Whew... You saved me. To think what would've\nhappened if I'd been left here...",
   'I am saved и Just thinking what would have — буквальные конструкции. You saved me передаёт助かった в ветви уже совершённого спасения; оборванное представление оставления на месте сохраняется, новая судьба/обещание не добавлены.')
mf(5,'MES_02_02_00_449_EVE',"Huh? ...My keys are gone.\nHave you seen a key ring around here?",
   'Is there a bunch of keys around here понятно, но звучит как вопрос о существовании случайной связки. Это поиск потерянной связки; удачныйUS key ring уместно сохранить, согласовав с названиемITEM0337.')
mf(6,'MES_02_02_00_426_EVE',"That's exactly what the worst criminals say!",
   'The worse the criminal, the more they say that — калька обобщающего обвинения. Сохранить резкое презрение и связь с предыдущим отрицанием вины, не добавляя обещания повторного убийства изUS.')
mf(7,'MES_02_02_00_469_EVE',"Did they really issue an evacuation advisory for this area\njust because the Haneshiro River burst its banks?",
   'Would the river bursting its banks really mean an advisory — тяжёлая номинализация в устном разговоре. Новая редакция сохраняет сомнение полицейского и именноadvisory, не превращая勧告 вmandatory order и не подменяя разговор жалобойUSнаохрану заключённых.')
e=un['M2_02_00.BIN:record@0x000527C0']
f(8,[e['key']],e['jp'],e['target_en'],"It's securely locked.",
  'Tightly locked — неестественная буквальная конструкция; securely передаёт厳重 и не добавляет тип замка или способ открытия.',priority='low')
mf(9,'MES_02_02_00_474_EVE',"So the victim gets a raw deal.\nOnce you've served your sentence, you'll be free again.",
   'The victim gets nothing out of this звучит буквально, как ожидание выгоды. やられ損 — несправедливый исход для жертвы при будущем освобождении преступника. Raw deal сохраняет озлобленное сравнение, без оскорбления самой задержанной изUS.',priority='low')
d=docs['ITEM_0338:read']
f(10,[d['key']],d['jp'],d['target_en'],
  {'heading_before':'Purse-Snatching Suspect Arrested','heading_after':'Purse Snatcher Arrested',
   'remove_unstated_walking':"At around 8:20 p.m. on September 2, a woman who lived nearby and ran a restaurant was on a street in Nirasawa Ward when a man on a bicycle approached from behind and snatched her handbag.",
   'list_before':'a list of personal details','list_after':'a list of names',
   'optional_naturalness_before':'a wide-area crime syndicate','optional_naturalness_after':'a crime syndicate active across a wide area'},
  '犯人 в заголовке не содержит добавленногоsuspect (сравнить такоеже犯人/Gunman в другом деле). 路上で задаёт место, но не утверждает, что женщина шла; walking along — лишнее действие. 個人名簿 — список имён, не неопределённый набор личных подробностей. Wide-area — буквальный тяжёлый эпитет: естественная перифраза не должна добавлять designated/nationwide. Все остальные числа/даты/участники и детали прочитаны полностью; сокращать ради419байт нельзя.',category='document_meaning_and_editorial')
d=docs['ITEM_0339:read']
f(11,[d['key']],d['jp'],d['target_en'],{'replace':'Prepared by Assistant Inspector Shigeru Akimoto','with':'Prepared by Assistant Police Inspector Shigeru Akimoto'},
  'Полная проектная передача警部補 уточняет сокращённоеAssistant Inspector. NPAтаблица2024показывает прежнееAssistant Police Inspector и новоеInspector; это не прямое доказательство официальногоENв2010. Не модернизировать дату действия автоматически. 警視/Superintendent подтверждён в обеих колонках; stationchief — отдельная должность. Убийство/допрос/пальцевые отпечатки на одежде воспроизведены точноJP, даже если подробность выглядит необычной.',category='rank_terminology_decision',priority='low')
questions=[
 dict(keys=['M2_02_00.BIN:record@0x000526C0'],jp=un['M2_02_00.BIN:record@0x000526C0']['jp'],
      note_ru='カギがついてない допускает отсутствие замка или прикреплённого ключа. No lock естественно при следующем вариантеOpen it, но точная конструкция шкафчика безсцены не доказана. Это не установленная ошибка; не повышать визуальную привязку.',status='object_context_pending'),
 dict(keys=['ITEM_0339:read'],jp='[PIL,2]聡 / [PIL,2][PIF,2]',
      note_ru='В формальном JPотчёте сохранён порядокфамилия/имя для динамических полей, командыPIL/PIF не переставлены. LiteralSatoshi послеPIL соответствует японскому полному имени, тогдакакS07обычнаяфразаиспользуетSatoshi[PIL]. Прианглийскойредактуре учитывать регистр документа; не менять последовательность команд молча.',status='name_order_register_recorded'),
 dict(keys=['Satoshi','Umekawa','Chuo','Gen-san','Genzo Tamura','Michinori Yamamoto','Fourth Crime Control Division','Second Investigation Division'],jp='聡 / 梅川 / 中央 / 源さん / 田村源三 / 山本道則 / 犯罪対策第四課 / 捜査第二課',
      note_ru='Проектные чтения и буквальные названия вымышленной структуры, не официальные подтверждения. Shigeru Akimoto/Saya Naruse сверены с текущимnames.csv. ДокументNPAподтверждает иерархию званий, а не эти имена или вымышленные подразделения.',status='project_terms_not_official')]
rank_source=dict(url='https://www.npa.go.jp/laws/notification/kunrei/kaikyunadonoeiyakunituite.pdf',title='警察官及び皇宮護衛官の階級等の英訳について（通達）',date='2024-03-29',table_page_one_based=3,first_issue_date_recorded='2013-03-01',support=dict(警視='Superintendent in current and previous columns',警部補='Inspector current; Assistant Police Inspector previous'),limitation_ru='Предыдущая колонка не доказывает, какой английскийофициально использовался именно в2010. Дляигрового документа выбран проектныйэквивалент без заявления об официальности2010; скриншотPDF инструментом недоступен, проверен извлечённый текст таблицы.')
(OUT/'findings.json').write_text(json.dumps(dict(segment='S08',reviewer='/root/reviewer',date='2026-11-28',status='full_manual_review_completed_corrections_pending',findings=findings,context_questions=questions,rank_primary_source=rank_source),ensure_ascii=False,indent=2)+'\n','utf-8')
by={}
for e in findings:
 for k in e['keys']:by.setdefault(k,[]).append(e['id'])
rows=[]
def add(k,c,jp,en,us,file):rows.append(dict(key=k,file=file,category=c,jp=jp,reviewed_target_en=en,source_en=us,manual_jp_review='completed',manual_english_read='completed',finding_ids=by.get(k,[]),result='correction_or_decision_proposed' if k in by else 'reviewed_no_additional_finding',layout_checked=False,runtime_checked=False))
for e in m.values():add(e['id'],'MES',e['jp'],e['target_en'],e['source_en'],e['jp_record']['file'])
for e in un.values():add(e['key'],'unmarked',e['jp'],e['target_en'],e['source_en'],e['file'])
for e in it.values():
 for field in ('name','description'):add(e['key']+':'+field,'item_field',e['jp'][field],e['target_en'][field],e['source_en'][field],'SLPS_256.06')
for e in docs.values():add(e['key'],'document',e['jp'],e['target_en'],e.get('source_en'),'SLPS_256.06')
assert len(rows)==len({r['key'] for r in rows})==240
ext=[]
for dep in manifest['external_item_dependencies']:
 e=next(e for e in read(ROOT/dep['source'])['items'] if e['key']==dep['key'])
 ext.append(dict(key=e['key'],source=dep['source'],jp=e['jp'],source_en=e['source_en'],reviewed_target_en=e['target_en'],result='dependency_reviewed_no_additional_meaning_finding',runtime_checked=False))
paths=list(FOLDER.glob('*.json'))+[FOLDER/'scene-card.md',FOLDER/'journal.md',FOLDER/'drafts.py',FOLDER/'documents.py',FOLDER/'prepare.py']+list((ROOT/'translation/glossary').glob('*'))+[ROOT/e['source'] for e in manifest['external_item_dependencies']]
for edition,elf in [('jp','SLPS_256.06'),('undub','SLUS_215.01')]:
 paths.append(ROOT/f'extracted/{edition}/disc/{elf}')
 for file in ('M2_01_00.BIN','M2_02_00.BIN'):paths.append(ROOT/f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{file}')
buffers=read(ROOT/'analysis/segmentation/S08_document_buffers.json')
assert buffers['target_sha256']==hashlib.sha256((FOLDER/'items.json').read_bytes()).hexdigest()
coverage=dict(segment='S08',reviewer='/root/reviewer',date='2026-11-28',independent_of_author=True,author_stable_snapshot_confirmed=True,coverage_counts=dict(mes=112,unmarked=94,item_fields=30,documents=4,total=240),source_hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},entries=rows,external_item_dependencies=ext,external_field_count=18,rank_primary_source=rank_source,choices=read(FOLDER/'choice_audit.json'),source_validation=check_segment_sources.check('S08'),document_buffer_audit_copied_from_coordinator=buffers,document_audit_limitation='Not independently rerun by reviewer; saved coordinator original-parser report matches reviewed items SHA; repeat after editorial changes.',meaning_review_status='completed_findings_and_term_decisions_open',english_editorial_status='completed_findings_open_coordinator_pass_still_required',layout_checked=False,build_checked=False,runtime_checked=False)
(OUT/'coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n','utf-8')
print('S08:240manual-reviewedkeys+18externalfields;11findings/16keys;7menus/sourcecheckpassed;documentbufferblockersretained')
