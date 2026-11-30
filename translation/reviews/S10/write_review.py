"""Persist independently completed manual review, not a semantic test."""
import hashlib
import json
import struct
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
import check_segment_sources
from find_text import cstring
FOLDER=ROOT/'translation/segments/S10';OUT=Path(__file__).parent
read=lambda p:json.loads(p.read_text('utf-8'))
manifest=read(FOLDER/'manifest.json');ss=[read(ROOT/p) for p in manifest['scene_sources']]
u=read(FOLDER/'unmarked.json');items=read(FOLDER/'items.json')
m={e['id']:e for s in ss for g in s['groups'] for e in g['entries']};un={e['key']:e for e in u['entries']};it={e['key']:e for e in items['items']}
findings=[]
def f(n,keys,jp,en,suggestion,reason,category='editorial',priority='medium'):
 findings.append(dict(id=f'S10-R{n:02}',keys=keys,jp=jp,current_en=en,suggested_en=suggestion,reason_ru=reason,category=category,priority=priority,status='open'))
def mk(file,n):return f'MES_02_{file:02}_00_{n:03}_EVE'
def uk(n):return f'M2_06_00.BIN:record@0x{n:08X}'
keys=[mk(5,19),mk(5,21)]
f(1,keys,[m[k]['jp'] for k in keys],[m[k]['target_en'] for k in keys],
  ['Is he all right!?','All right! Leave him to me\nand get out of here!'],
  'That person/this person звучит формально в срочном разговоре о передаваемом пострадавшем. Мужчина прямо установлен JP白衣の男性 в4F610 и he уже используется в соседней020; сохранение удачногоUS Is he all right не раскрывает имя или профессию. Совет逃げて второй реплики обязательно остаётся.')
keys=[mk(5,67),mk(5,103),mk(6,144)]
f(2,keys,[m[k]['jp'] for k in keys],[m[k]['target_en'] for k in keys],
  ['You murdered your own brother...!\nTime to pay for what you\'ve done!',
   'You murdered your own brother...!\nTime to pay for what you\'ve done!',
   'You murdered your own brother, you monster! Drop dead!'],
  'Brother-killer/brother-murdering — буквальные неестественные составные оскорбления. Нужен нормальный резкий английский, сохраняющий обвинение в убийстве брата и презрение. Это утверждения преследователя, не объективный вывод рецензента; не смягчать доUSпростого ареста. Drop dead оставлено в контексте вооружённой угрозы и следующего106, а не принято универсальным переводом消えろ.')
keys=[mk(6,169),mk(6,170)]
f(3,keys,[m[k]['jp'] for k in keys],[m[k]['target_en'] for k in keys],
  ["N-no, come on...\nYou're making me blush.","F-for you, this is no trouble at all."],
  'В169 What are you saying — буквальный вопрос вместо смущённого отмахивания от благодарности. В170 Something like this is nothing — калька скромной оценки именно данной помощи. Сохранить запинки/смущение и限定これくらい, не расширяя обещание доUS Anything for you.')
e=m[mk(6,147)]
f(4,[e['id']],e['jp'],e['target_en'],"I'll see how things look and join you later.",
  '後で行く не задаёт вертикального движения. Join you later естественно передаёт последующее присоединение и не требует недоказанной позиции персонажа для come up; это не утверждение, что направлениеupв игре ошибочно.',priority='low')
e=m[mk(6,197)]
f(5,[e['id']],e['jp'],e['target_en'],'What... is this...?',
  '何…これ… — прерванное What is this, а не два вопроса What? Is this...? Последний может звучать как начало узнавания конкретного предмета. Сохранить паузы и отсутствиеUSнового ругательства.',priority='low')
e=m[mk(6,258)]
f(6,[e['id']],e['jp'],e['target_en'],"I see! 'Blow' and 'good fortune' are both pronounced fuku in Japanese!",
  'Смысл черновика уже соответствуетJP. Явноеin Japanese делает объяснение доступнее английскому игроку и не предполагает английского созвучияblow/fortune. Wind связывает吹くсветром в предыдущей реплике; не придумывать новый английский каламбур и не превращать неверный вариант воспоминания в правильную подсказку.',priority='low')
e=it['ITEM_0174']
f(7,['ITEM_0174:description'],e['jp']['description'],e['target_en']['description'],
  'A soup with tasty croutons that requires cooking.\nContinuously restores small amounts of BT for a while.',
  'Тот же точный JPэффект少し回復し続ける,что уITEM0176. Уточнениеsmall amounts вместоa little синхронизирует уже принятую механику малых непрерывных порций; вкусные крутоны и готовка сохраняются.',category='mechanic_consistency')
e=it['ITEM_0541']
f(8,['ITEM_0541:description'],e['jp']['description'],e['target_en']['description'],
  'A handmade hat with plenty of work and care behind it.',
  'Care and feeling put into it — тяжёлая калька. Work and care сохраняют手間と気持ち без выдуманной личности изготовителя или нового материала.',priority='low')
e=it['ITEM_0521']
f(9,['ITEM_0521:description'],e['jp']['description'],e['target_en']['description'],
  'A wool sweater for men, handmade with plenty of effort and heartfelt care.',
  'Handmade wool clothing for men звучит как неопределённая категория товаров, хотя предмет — sweater. Сохранить мужской тип/ручную работу/усилие/真心 в естественном описании конкретного свитера.',priority='low')
e=it['ITEM_0433']
f(10,['ITEM_0433:description'],e['jp']['description'],e['target_en']['description'],
  'A steaming hot-pot compass that looks delicious.\nThe side with the ponzu sauce points north.',
  'Delicious-looking steam неестественно относит аппетитность только к пару. JP美味しそうに湯気を立てる описывает аппетитно дымящийся鍋; сохранить пар,компас и именноponzu/сторонуна север,неUSsoy sauce.',priority='low')
e=un[uk(0x42390)]
f(11,[e['key']],e['jp'],e['target_en'],"It looks like a pileup.\nI hope everyone who was in the cars is all right.",
  '乗っていた人たち — люди,которые находились в машинах. The people inside может утверждать,что они всё ещё внутри. Past relative clause сохраняет заботу о прежних пассажирах без недоказанной текущей позиции.',category='meaning_and_editorial')
e=un[uk(0x41E30)]
f(12,[e['key']],e['jp'],e['target_en'],"The manager seems to like things tidy.\nEverything's well organized...",
  'かな/かしら — размышление по наблюдению,аmustможет звучать более уверенным выводом. Seems сохраняет наблюдаемое основание/неуверенность и делает связку с整理естественной. Это не установленное знание о характере менеджера.',category='modality',priority='low')
extended=read(FOLDER/'coordinator-choice-evidence.json')
if 'ELF record pointers' in extended['extended_resolved'][0]['proof']:
 f(13,['coordinator-choice-evidence.json:proof'], 'M2_06_00.BIN:0x4C14 →8overlay records0x49020–0x49100',
   extended['extended_resolved'][0]['proof'],
   'Describe these as overlay record pointers resolved against the original M2_06 load base; preserve stack/callee proof separately.',
   'Конкретные восемь record-key здесь принадлежат overlayM2_06,а не ELF. Ошибка только в шаблонном описании evidence; состав/аргументы/цели не менять.',category='evidence_metadata',priority='low')
questions=[
 dict(keys=[uk(0x48E60)],jp=un[uk(0x48E60)]['jp'],note_ru='From above the sky, aim for the bottom сохраняет необычность空の上から底を目指せ. Без исследования решения не подставлять helicopter/roof/dive/dam controls. Сам текст прочитан, окно/читабельность/игровая пригодность и фактический путь решения требуют проверки.',status='riddle_layout_and_execution_pending'),
 dict(keys=['ITEM_0424:description'],jp=it['ITEM_0424']['jp']['description'],note_ru='TP-2M Frogman — собственное обозначение модели из указанного вJP R-TYPE FINAL,неBody Temperature;егоTPне заменяется наBT. Исходная модельная/лицензионная надпись сохранена,это не дополнительное внешнее утверждение о свойствах игры.',status='source_named_model_exception_preserved'),
 dict(keys=[uk(0x49740)],jp='\n',note_ru='LF-only source и target совпадают,source_blank_intentionally_preserved=true; не дописывать текст ради непустого валидатора.',status='intentional_blank_reviewed'),
 dict(keys=['Prelude to Nameless Memories','Yosenabe','Nozomu LOVE Miyako'],jp='名もなき記憶のプレリュード / よせ鍋 / ノゾムLOVEミヤコ',note_ru='Передачи показанного названия/блюда/гравировки сверены поJP,но не выдаются за официальныеанглийские названия. Shintomi Pharmaceuticals согласован с обновлённым glossary и S09.',status='project_spellings_not_official')]
(OUT/'findings.json').write_text(json.dumps(dict(segment='S10',reviewer='/root/reviewer',date='2026-11-28',status='full_manual_review_completed_corrections_pending',findings=findings,context_questions=questions),ensure_ascii=False,indent=2)+'\n','utf-8')

source_report=check_segment_sources.check('S10')
raw=check_segment_sources.source('jp','archives/ROOT/OVERLAY/DISC/M2_06_00.BIN')
base=struct.unpack_from('<I',raw,8)[0]
extended_choice=extended['extended_resolved'][0]
assert extended_choice['option_count']==8 and extended_choice['argument_values'][-1]==0
for option,value in zip(extended_choice['options'],extended_choice['argument_values']):
 key=option['key'];row=un[key]
 assert value-base==row['record_offset']==option['record_offset'] and row['jp']==option['jp']
 assert row['offset']==option['text_offset'] and row['jp_raw_hex']==option['raw_hex']
call=next(e for e in source_report['unresolved_choice_calls'] if e['call_offset']==0x4C14)
assert raw[call['block_start']:call['call_offset']+8].hex()==extended_choice['code_hex']
blank=un[uk(0x49740)]
assert blank['jp']==blank['target_en']=='\n' and blank['source_blank_intentionally_preserved'] is True
by={}
for e in findings:
 for k in e['keys']:by.setdefault(k,[]).append(e['id'])
rows=[]
def add(k,c,jp,en,us,file):rows.append(dict(key=k,file=file,category=c,jp=jp,reviewed_target_en=en,source_en=us,manual_jp_review='completed',manual_english_read='completed',finding_ids=by.get(k,[]),result='intentional_blank_reviewed' if k==uk(0x49740) else ('correction_proposed' if k in by else 'reviewed_no_additional_finding'),layout_checked=False,runtime_checked=False))
for e in m.values():add(e['id'],'MES',e['jp'],e['target_en'],e['source_en'],e['jp_record']['file'])
for e in un.values():add(e['key'],'unmarked',e['jp'],e['target_en'],e['source_en'],e['file'])
for e in it.values():
 for field in ('name','description'):add(e['key']+':'+field,'item_field',e['jp'][field],e['target_en'][field],e['source_en'][field],'SLPS_256.06')
assert len(rows)==len({r['key'] for r in rows})==328
external=[]
for dep in manifest['external_item_dependencies']:
 e=next(e for e in read(ROOT/dep['source'])['items'] if e['key']==dep['key'])
 external.append(dict(key=e['key'],source=dep['source'],jp=e['jp'],source_en=e['source_en'],reviewed_target_en=e['target_en'],result='dependency_reviewed_no_additional_meaning_finding',runtime_checked=False))
external_docs=[]
elf=check_segment_sources.source('jp','disc/SLPS_256.06')
for dep in manifest['external_document_dependencies']:
 e=next(e for e in read(ROOT/dep['source'])['documents'] if e['key']==dep['key'])
 off=struct.unpack_from('<I',elf,e['pointer_offsets'][0])[0]-0xFEF80;text,encoded=cstring(elf,off)
 assert off==e['offset'] and text==e['jp'] and encoded.hex()==e['jp_raw_hex']
 external_docs.append(dict(key=e['key'],source=dep['source'],jp=e['jp'],source_en=e.get('source_en'),reviewed_target_en=e['target_en'],result='full_document_reviewed_exact_JP_bytes_and_pointer_verified',read_dispatch_confirmed=False,layout_checked=False,runtime_checked=False))
paths=list(FOLDER.glob('*.json'))+[FOLDER/'scene-card.md',FOLDER/'journal.md',FOLDER/'drafts.py',FOLDER/'prepare.py']+list((ROOT/'translation/glossary').glob('*'))+[ROOT/e['source'] for e in manifest['external_item_dependencies']+manifest['external_document_dependencies']]
for edition,elfname in [('jp','SLPS_256.06'),('undub','SLUS_215.01')]:
 paths.append(ROOT/f'extracted/{edition}/disc/{elfname}')
 for file in ('M2_05_00.BIN','M2_06_00.BIN'):paths.append(ROOT/f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{file}')
coverage=dict(segment='S10',reviewer='/root/reviewer',date='2026-11-28',independent_of_author=True,author_stable_snapshot_confirmed=True,coverage_counts=dict(mes=166,unmarked=126,item_fields=36,total=328),source_hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},entries=rows,external_item_dependencies=external,external_field_count=16,external_documents=external_docs,source_validation=source_report,extended_choice_evidence=extended,extended_choice_review=dict(all8JP_options_and_all_reactions_read=True,overlay_pointers_and_code_slice_verified=True,stack_and_callee_evidence_authored_by_coordinator=True,reviewer_independently_ran_callee=False,runtime_checked=False),choices=read(FOLDER/'choice_audit.json'),meaning_review_status='completed_findings_and_context_pending',english_editorial_status='completed_findings_open_coordinator_pass_still_required',layout_checked=False,build_checked=False,runtime_checked=False)
(OUT/'coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n','utf-8')
print('S10:328 reviewed keys,16external fields,1external document;',len(findings),'findings;source check and exact8option/source slice checks passed')
