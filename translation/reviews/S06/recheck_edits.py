"""Record completed independent JP rereading of the 13 coordinator edits."""
import json
import hashlib
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from check_segment_sources import check
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def save(p,v):(HERE/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def main():
    baseline=read('translation/reviews/S06/coverage.json')
    current={}
    scene=read('translation/segments/S06/scene.json')
    for g in scene['groups']:
        for r in g['entries']:current[r['id']]=(r['jp'],r['target_en'],r.get('source_en'))
    for r in read('translation/segments/S06/unmarked.json')['entries']:current[r['key']]=(r['jp'],r['target_en'],r.get('source_en'))
    for r in read('translation/segments/S06/items.json')['items']:
        for f in ['name','description']:current[r['key']+'.'+f]=(r['jp'][f],r['target_en'][f],r['source_en'][f])
    assert set(current)=={r['key'] for r in baseline['entries']}
    edits=read('translation/segments/S06/coordinator_edits.json')['changes'];changed={}
    for r in baseline['entries']:
        jp,en,us=current[r['key']];assert jp==r['jp'] and us==r['source_en']
        if en!=r['reviewed_target_en']:changed[r['key']]=(r['reviewed_target_en'],en)
    assert len(changed)==13 and set(changed)=={r['key'] for r in edits}
    for r in edits:assert changed[r['key']]==(r['before'],r['after']) and current[r['key']][0]==r['jp']
    report=dict(segment='S06',reviewer='/root/author_s02',date='2026-11-28',baseline_review='translation/reviews/S06/coverage.json',manual_jp_recheck='completed_all_13_coordinator_edits',source_jp_unchanged=True,source_us_unchanged=True,no_other_target_changes=True,actual_target_changes=13,unchanged_reviewed_targets=279,entries=[dict(key=r['key'],jp=r['jp'],before=r['before'],target_en=r['after'],finding=r['finding'],result='accepted_after_manual_JP_recheck') for r in edits],source_hashes={str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'translation/segments/S06').glob('*.json')},open_context=['Clown hat reward exactID','Soup transport interaction exactID','Sword act object visual binding','Contact animation411'],layout_checked=False,runtime_verified=False,iso_written=False)
    save('recheck.json',report)
    findings=read('translation/reviews/S06/findings.json')
    for f in findings['findings']:f.update(status='resolved_verified',resolution='coordinator_change_accepted_after_independent_JP_recheck',recheck='translation/reviews/S06/recheck.json')
    findings['status']='full_manual_review_completed_findings_resolved_context_questions_pending';save('findings.json',findings)
    save('source-check-after-edits.json',check('S06'))
    print(json.dumps(dict(changed=13,unchanged=279,all_jp_and_us_unchanged=True),ensure_ascii=False))
if __name__=='__main__':main()
