"""Persist the independent manual review; do not rerun after target edits."""
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
import check_segment_sources
FOLDER=ROOT/'translation/segments/S05'
OUT=Path(__file__).parent
read=lambda p:json.loads(p.read_text('utf-8'))
s=read(FOLDER/'scene.json');u=read(FOLDER/'unmarked.json');i=read(FOLDER/'items.json')
m={e['id']:e for g in s['groups'] for e in g['entries']}
un={e['key']:e for e in u['entries']}
keys=[f'MES_01_05_02_{n:03}_EVE' for n in (91,53,86,87)]
findings=[dict(id='S05-R01',keys=keys,jp=[m[k]['jp'] for k in keys],current_en=[m[k]['target_en'] for k in keys],
               suggested_en=['Yes, [PIF,1]!','Yes, [PL]!','Yes, [PL]!','Yes, [PIF,1]!'],
               category='editorial_punctuation',priority='low',
               reason_ru='JP はい！…さん！ — восторженное согласие с обращением. В английском Yes! Kazuya! выглядит как два самостоятельных оклика. Комма оформляет естественное единое обращение, сохраняя энтузиазм, PL/PIF и отсутствие добавленного US let us go.',status='open'),
          dict(id='S05-R02',keys=['M1_05_02.BIN:record@0x00037660'],jp=un['M1_05_02.BIN:record@0x00037660']['jp'],current_en=un['M1_05_02.BIN:record@0x00037660']['target_en'],
               suggested_en="I can't believe it's in a place like that...",category='editorial',priority='low',
               reason_ru='To think it is in a place like that — заметная калька удивления あんなところにあるなんて. Предлагается естественное удивление без выдуманного способа достать лодку или оценки точного положения.',status='open')]
questions=[dict(keys=['MES_01_05_02_076_EVE'],jp=m['MES_01_05_02_076_EVE']['jp'],
                result='S04_context_meaning_checked',
                note_ru='JP и EN076 дословно согласованы с MES_01_05_01_420_EVE. Прочитан предшествующий рассказ S04: конфликт, травма, последующая невозможность ходить. Новая причина аварии или вина не добавлены; это мнение игрока, а не независимое установление вины. Реальное условие повторного вызова/ветви не доказано.',status='script_branch_pending'),
           dict(keys=['MES_01_05_02_066_EVE','MES_01_05_02_067_EVE'],jp='富坂市民公園',
                note_ru='Tomisaka Civic Park принят координатором как проектная передача. Это не официальное латинское написание. Объявление говорит об эвакуации пациентов и сотрудников; из текста не следует точный runtime-переход вS06 или текущая доступность конкретного человека.',status='project_term_checked_runtime_boundary_pending')]
(OUT/'findings.json').write_text(json.dumps(dict(segment='S05',reviewer='/root/reviewer',date='2026-11-28',status='full_manual_review_completed_two_minor_editorial_findings',findings=findings,context_questions=questions),ensure_ascii=False,indent=2)+'\n','utf-8')
by={}
for e in findings:
 for k in e['keys']:by.setdefault(k,[]).append(e['id'])
rows=[]
def add(k,c,j,en,us):rows.append(dict(key=k,category=c,jp=j,reviewed_target_en=en,source_en=us,manual_jp_review='completed',manual_english_read='completed',finding_ids=by.get(k,[]),result='minor_editorial_correction_proposed' if k in by else 'reviewed_no_additional_finding',layout_checked=False,runtime_checked=False))
for e in m.values():add(e['id'],'MES',e['jp'],e['target_en'],e['source_en'])
for e in un.values():add(e['key'],'unmarked',e['jp'],e['target_en'],e['source_en'])
for e in i['items']:
 for field in ('name','description'):add(e['key']+':'+field,'item_field',e['jp'][field],e['target_en'][field],e['source_en'][field])
assert len(rows)==len({r['key'] for r in rows})==80
ext=[]
for dep in i['external_item_dependencies']:
 e=next(e for e in read(ROOT/dep['source'])['items'] if e['key']==dep['key'])
 assert e['target_en']==dep['target_en']
 ext.append(dict(key=e['key'],source=dep['source'],jp=e['jp'],source_en=e['source_en'],reviewed_target_en=e['target_en'],result='dependency_snapshot_matches_no_additional_meaning_finding',runtime_checked=False))
paths=list(FOLDER.glob('*.json'))+[FOLDER/'context.md',FOLDER/'author-notes.md',FOLDER/'prepare_sources.py']+list((ROOT/'translation/glossary').glob('*'))+[ROOT/d['source'] for d in i['external_item_dependencies']]
for edition,elf in [('jp','SLPS_256.06'),('undub','SLUS_215.01')]:
 paths += [ROOT/f'extracted/{edition}/disc/{elf}',ROOT/f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/M1_05_02.BIN']
s04=read(ROOT/'translation/segments/S04/scene.json')
prev=next(e for g in s04['groups'] for e in g['entries'] if e['id']=='MES_01_05_01_420_EVE')
assert prev['jp']==m['MES_01_05_02_076_EVE']['jp'] and prev['target_en']==m['MES_01_05_02_076_EVE']['target_en']
paths.append(ROOT/'translation/segments/S04/scene.json')
coverage=dict(segment='S05',reviewer='/root/reviewer',date='2026-11-28',independent_of_author=True,coverage_counts=dict(mes=43,unmarked=27,item_fields=10,total=80),source_hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},entries=rows,external_item_dependencies=ext,external_field_count=16,boundary_s04_checked=dict(previous_key=prev['id'],current_key='MES_01_05_02_076_EVE',same_jp=True,same_target=True,full_previous_confession_read=True,script_transition_checked=False),choices=read(FOLDER/'choice-evidence.json'),source_validation=check_segment_sources.check('S05'),meaning_review_status='completed_no_new_substantive_meaning_finding',english_editorial_status='two_minor_findings_coordinator_pass_still_required',layout_checked=False,build_checked=False,runtime_checked=False)
(OUT/'coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n','utf-8')
print('S05:80manual-reviewedkeys,2minorfindings/5keys,8externaldeps/16fields;sourcecheckpassed')
