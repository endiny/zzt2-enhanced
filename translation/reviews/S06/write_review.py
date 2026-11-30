"""Record the completed manual S06 review and exact reviewed snapshot.

This is a report writer, not an automatic semantic approval algorithm.
Findings below were selected by reading every JP/EN/US row and full branches.
"""
import json
import hashlib
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
from check_segment_sources import check
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def save(p,v):(HERE/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def m(n):return f'MES_01_06_00_{n:03}_EVE'
def u(n):return f'M1_06_00.BIN:record@0x{n:08X}'

DATA=[
([m(329)],'editorial','medium','Of course! After all the terrible things\nyou\'ve done to her!',
 'What you have done is that terrible — буквальная конструкция, неестественная в грубом разговоре. Связка с328сохраняет требование унизительного извинения; 当たり前/今まで/それくらいひどい переданы без смягчения.'),
([m(351),u(0x45E20)],'editorial','low',"You've come all this way. What are you talking about?\nCome on, let's go.",
 'What are you saying? здесь калькирует упрёк 何言ってるんだ. What are you talking about? естественно выражает раздражение. Для варианта выбора сохранить только первые два предложения, без дополнительного Come on из MES.'),
([m(363)],'editorial','medium',"Let's just go in so she can see you.",
 '顔を見せてあげよう — посетить и дать ей увидеть дочь; let her see your face слишком буквально звучит по-английски. Предложение сохраняет направленность заботы к матери, не придумывает разговор/прощение.'),
([m(371)],'editorial','medium','You... agree with me...?',
 'その通りですって — удивлённое повторение согласия матери после370. You are right, you say? неестественно и плохо передаёт смену говорящего. Предложение передаёт удивление согласованию с обвинением без нового содержания.'),
([m(394)],'meaning_and_editorial','medium',"I was a bad daughter... I didn't...\nI didn't even know what to do...",
 '自分でも、 自分でも относится к собственному замешательству дочери. Even I... Even I звучит как сравнение себя с другими, которые тоже не знали, и даёт лишний контраст. Сохранить сбивчивый повтор, без домысла о сравнении людей.'),
([m(406),u(0x46960)],'editorial','medium',"If I was any help, I'm glad.",
 'I am glad if I could help you — буквальный условный оборот, звучащий неестественно в живом ответе. Если переносить условие 君の役に立てたなら, естественно If I was any help, I am glad; допустим другой естественный вариант с тем же осторожным условием.'),
([u(0x479C0),u(0x47B20)],'consistency','medium',None,
 '富坂市民公園 уже принят координатором как Tomisaka Civic Park в S05. Заменить Citizens\' Park на Civic Park в обеих записях, JP неизменён. Это проектное имя, не официальное установление чтения.'),
([u(0x47AC0)],'object_binding_uncertainty','medium','Equipment for the sword act.\n...It looks fake.',
 '剣差し называет цирковой номер/его реквизит, а не однозначно отдельный меч. Авторская карточка сама признаёт объект визуально неустановленным, но EN A sword утверждает его. Предлагается нейтральный реквизит; конкретный объект оставить открытым до просмотра модели/кадра. Не подставлять sword-swallowing или sword box без подтверждения.'),
([u(0x47A80)],'meaning_and_editorial','medium',"A cannon for a human cannonball act...\nIt's enormous.",
 '人間大砲 — цирковой human cannonball; shooting people по-английски легко читается как стрельба по людям, а не запуск человека из пушки. Название номера устраняет эту двусмысленность без выдуманной конструкции реквизита.'),
([m(390)],'editorial','low',"You're hurting and struggling,\nand you don't know what to do, do you?",
 'You are hurting, and it is so painful — тяжеловесное буквальное повторение. 苦しくて/つらくて сохраняют эмоциональное страдание; hurting and struggling естественнее. Не добавлять guilt из US и не превращать соседство в новую причинность.')]

def main():
    folder='translation/segments/S06/'
    expected={'scene.json':'5160df49f925966430e2b0538c7504c26feafa77e04b5b307ef04c78359a8e33','unmarked.json':'ba9beca50be74186ec72560c8dcff1789320ffa1c0ae1af5e40074969b910328','items.json':'044a9b19122ebefe41795122079d10b86b4c541527c65c7eca7eb5f6d7e52f14'}
    for f,sha in expected.items():assert hashlib.sha256((ROOT/(folder+f)).read_bytes()).hexdigest()==sha, f'Changed source snapshot: {f}'
    scene=read(folder+'scene.json');un=read(folder+'unmarked.json');items=read(folder+'items.json')
    rows=[]
    for g in scene['groups']:
        for r in g['entries']:rows.append(dict(key=r['id'],file='M1_06_00.BIN',category='MES',jp=r['jp'],reviewed_target_en=r['target_en'],source_en=r.get('source_en'),context_group=g['key']))
    for r in un['entries']:rows.append(dict(key=r['key'],file='M1_06_00.BIN',category='unmarked',jp=r['jp'],reviewed_target_en=r['target_en'],source_en=r.get('source_en')))
    for r in items['items']:
        for f in ['name','description']:rows.append(dict(key=r['key']+'.'+f,category='item_field',file='SLPS_256.06',jp=r['jp'][f],reviewed_target_en=r['target_en'][f],source_en=r['source_en'][f]))
    assert len(rows)==292 and len({r['key'] for r in rows})==292
    index={r['key']:r for r in rows};findings=[]
    for n,(keys,cat,priority,suggestion,reason) in enumerate(DATA,1):
        entries=[index[k] for k in keys]
        variants={r['key']:r['reviewed_target_en'].replace("Citizens' Park",'Civic Park') for r in entries} if n==7 else {}
        if n==2:variants={m(351):suggestion,u(0x45E20):"You've come all this way. What are you talking about?"}
        findings.append(dict(id=f'S06-R{n:02}',keys=keys,jp=entries[0]['jp'],current_en=entries[0]['reviewed_target_en'],source_en=entries[0]['source_en'],suggested_en=suggestion,suggested_by_key=variants,reason_ru=reason,category=cat,priority=priority,status='open',resolution='coordinator_decision_and_independent_recheck_pending'))
    for r in rows:
        ids=[f['id'] for f in findings if r['key'] in f['keys']]
        r.update(manual_jp_review='completed',manual_english_read='completed',finding_ids=ids,result='findings_open' if ids else 'reviewed_no_additional_finding',layout_checked=False,runtime_checked=False)
        if r['key']==m(554):r.update(result='intentional_blank_accepted',blank_policy='JP U+3000 to EN U+0020; no added text')
    manifest=read(folder+'manifest.json')
    paths=[folder+f for f in ['scene.json','unmarked.json','items.json','manifest.json','scene-card.md','binding_questions.json','journal.md']]+list(manifest['source_sha256'])+['translation/glossary/chapter1_terms.json','translation/glossary/names.csv','translation/glossary/places.csv','translation/segments/S05/context.md','translation/segments/S07/context.md']
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}
    source_check=check('S06');save('source-check.json',source_check)
    save('coverage.json',dict(segment='S06',reviewer='/root/author_s02',author='/root/author_s03',date='2026-11-28',independent_of_author=True,review_method='Complete JP-only reading first, then every JP/EN/US row in full thematic branches, then connected English reading; no automatic semantic approval.',source_hashes=hashes,coverage_counts=dict(mes=213,unmarked=71,item_fields=8,total=292),entries=rows,scope_limitations=['No runtime/window/layout/build approval.','Item grant/use/read dispatch and soup/reward IDs remain unresolved as in author binding questions.','Only seven direct menus/23unique records proven by static auditor; other apparent options are not runtime verified.']))
    save('findings.json',dict(segment='S06',reviewer='/root/author_s02',date='2026-11-28',status='full_manual_review_completed_findings_open',findings=findings,context_questions=[dict(key=m(499),jp=index[m(499)]['jp'],status='item_reward_ID_unresolved',reason_ru='Шапка клоуна не приравнивается к compass413; точный grant ещё нужен.'),dict(key=m(463),jp=index[m(463)]['jp'],status='soup_transport_ID_unresolved',reason_ru='Тёплый суп и проливание требуют отдельной привязки; CupSoup131 не доказан.'),dict(key=m(411),jp=index[m(411)]['jp'],status='contact_animation_not_runtime_verified',reason_ru='She feels feverish соответствует соседним412/501/объятию и US, но точная анимация/момент контакта ещё не проверены.'),dict(key=u(0x47AC0),jp=index[u(0x47AC0)]['jp'],status='sword_act_object_not_visually_bound',reason_ru='До установления объекта не уточнять до отдельного меча/шкафа/глотания меча.' )]))
    print(json.dumps(dict(reviewed=292,findings=len(findings),affected_keys=len({k for f in findings for k in f['keys']}),source_check=source_check),ensure_ascii=False))

if __name__=='__main__':main()
