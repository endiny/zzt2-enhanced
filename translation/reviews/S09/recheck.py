"""Record independent JP recheck of coordinator's five accepted edits."""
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
prior=read('translation/reviews/S09/review.json');edits=read('translation/segments/S09/coordinator_edits.json')['changes']
scene=read('translation/segments/S09/scene.json');um=read('translation/segments/S09/unmarked.json');items=read('translation/segments/S09/items.json')
current={x['jp_record']['file']+':'+x['id']:dict(jp=x['jp'],source_us=x['source_en'],target=x['target_en']) for g in scene['groups'] for x in g['entries']}
current.update({x['key']:dict(jp=x['jp'],source_us=None,target=x['target_en']) for x in um['entries']})
current.update({x['key']+'.'+f:dict(jp=x['jp'][f],source_us=x['source_en'][f],target=x['target_en'][f]) for x in items['items'] for f in ('name','description')})
assert len(current)==299
before={x['key']:x for x in prior['coverage']}
assert set(current)==set(before)
changed=[]
for key,x in current.items():
    assert x['jp']==before[key]['jp'] and x['source_us']==before[key]['source_us'],key
    if x['target']!=before[key]['target_en_reviewed']:changed.append(key)
assert set(changed)=={x['key'] for x in edits} and len(changed)==5
for x in edits:
    assert before[x['key']]['target_en_reviewed']==x['before'] and current[x['key']]['target']==x['after'] and current[x['key']]['jp']==x['jp']
notes={
'S09-EN-01':'Запинка и оборванная надежда сохранены. Now that передаёт достигнутый этап без добавления места укрытия, конкретного преследователя или обещанной безопасности.',
'S09-JP-04':'Короткий ответ на вопрос о причине смерти сохраняет смерть от потери крови и острое лезвие. Не добавлены stabbing или множественные раны.',
'S09-JP-02':'Shoot dead явно восстанавливает射殺. Оборванное циничное оправдание вынужденностью и сопротивлением конвоированию сохранено.',
'S09-JP-01':'Хороший US в данном контексте верно передаёт отрицание осведомлённости/причастности, без предположения о забытом поступке.',
'S09-JP-03':'Описана привычно видимая сторона; неподтверждённое other удалено. Не объявлена конкретная геометрия кассы или роль cashier/customer.',
}
report=dict(segment='S09',reviewer='/root/author_s03',date='2026-11-28',status='all_five_findings_resolved_independently_rechecked',
    checks=dict(new_target_changes=5,unchanged_other_targets=294,all_299_jp_and_us_unchanged=True,coverage_unchanged=True),
    rechecked=[dict(x,independent_jp_recheck='accepted',reason_ru=notes[x['finding']]) for x in edits],
    current_snapshot_sha256={p:sha('translation/segments/S09/'+p) for p in ['scene.json','unmarked.json','items.json','manifest.json','coordinator_edits.json']},
    source_validation=check('S09'),meaning_status='full_independent_review_plus_changed_key_recheck_complete',english_editorial_status='full_prior_read_plus_five_edits_rechecked',
    layout_checked=False,build_checked=False,runtime_verified=False,iso_written=False,
    limitations_ru=['Исходная полная рецензия299ключей и44externalполей сохраняется вreview.json с исходнымSHA;новыйSHA запечатан здесь.', 'Текстовое одобрение не подтверждает выдачи/use/read,новыеофициальныероманизации,окна,ветви илиплейтест.', 'Авторскиецели,ISO,extracted,RU/build этимрецензентомнеменялись.'])
(HERE/'recheck.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(status=report['status'],checks=report['checks'],sha=report['current_snapshot_sha256']),ensure_ascii=False))
