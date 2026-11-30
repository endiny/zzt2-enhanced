"""Apply explicit JP-compared edits, retaining the previous manual targets."""
from build_font_probe import ROOT,load,dump,ru_records
from ru_layout import wrap
from prepare_russian_chapter1 import validate_text

def main():
 path=ROOT/'translation/ru/subtitle-two-row-review.json';review=load(path)
 records={r['id']:r for r in ru_records()};metrics=load('build/ru/cyrillic-font/report.json')['proposed_compact_metrics']
 previous=review.setdefault('before',{})
 for key,text in review['targets'].items():
  r=records[int(key)];validate_text(r['jp'],text);wrap(text,metrics,528,2,79)
  if key not in previous:previous[key]=r['target_ru']
  assert r['target_ru'] in (previous[key],text),('Manual edit conflict',key)
 review['status']='JP-compared; integrated as complete two-row clauses; no third row accepted'
 dump(path,review)
 changed=0
 for path in (ROOT/'translation/ru/text').glob('*.txt'):
  lines=path.read_text(encoding='utf-8-sig').splitlines();dirty=False
  for index,line in enumerate(lines):
   key=line.split('|',1)[0]
   if key in review['targets']:
    lines[index]=key+'|'+review['targets'][key];dirty=True;changed+=1
  if dirty:path.write_text('\n'.join(lines)+'\n',encoding='utf-8')
 assert changed==len(review['targets'])
 print('Applied',changed,'complete two-row subtitle targets; previous versions retained in review file.')

if __name__=='__main__':main()
