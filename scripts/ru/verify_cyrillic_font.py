"""Independently verify experimental font files without GDI or source mutation."""
import hashlib
import json
import struct
from pathlib import Path
from check_cyrillic_font import LETTERS, slot
ROOT=Path(__file__).resolve().parents[2]
def main():
 out=ROOT/'build/ru/cyrillic-font'
 report=json.loads((out/'report.json').read_text(encoding='utf-8'))
 results={}
 for name in ('FONTALL','FONT_IMENU'):
  source=ROOT/'extracted/jp/archives/ROOT/FONT'
  old=(source/f'{name}.DAT').read_bytes();oldtbl=(source/f'{name}.TBL').read_bytes()
  data=(out/f'{name}.DAT').read_bytes();tbl=(out/f'{name}.TBL').read_bytes()
  assert data[:len(old)]==old
  assert len(data)==510800 and len(tbl)==18184
  assert struct.unpack_from('<4I',data,4)==(144,6,24,2)
  changes={slot(c):3481+i for i,c in enumerate(LETTERS)}
  for index in range(len(tbl)//2):
   a,b=struct.unpack_from('<H',oldtbl,index*2)[0],struct.unpack_from('<H',tbl,index*2)[0]
   if index in changes:assert a==65535 and b==changes[index]
   else:assert a==b
  all_levels=set();bounds={}
  for i,c in enumerate(LETTERS):
   assert struct.unpack_from('<H',tbl,slot(c)*2)[0]==3481+i
   raw=data[32+(3481+i)*144:32+(3482+i)*144]
   pixels=[[(raw[y*6+x//4]>>(2*(x%4)))&3 for x in range(24)] for y in range(24)]
   points=[(x,y) for y,row in enumerate(pixels) for x,v in enumerate(row) if v]
   assert points
   bounds[c]=[min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)]
   assert bounds[c]==report['variants']['balanced']['bbox'][c]
   all_levels.update(v for row in pixels for v in row)
   metric=report['proposed_compact_metrics'][c]
   assert bounds[c][0]+metric['draw_offset_x']==1
   assert bounds[c][2]+metric['draw_offset_x']==metric['advance']-2
  assert all_levels=={0,1,2,3}
  assert max(struct.unpack('<9092H',tbl))==65535
  assert all(gid==65535 or gid<3547 for gid in struct.unpack('<9092H',tbl))
  for suffix,raw in [('dat',data),('tbl',tbl)]:assert hashlib.sha256(raw).hexdigest()==report['files'][name][suffix+'_sha256']
  results[name]={'preserved_original_glyphs':3481,'new_letters_verified':66,'levels':sorted(all_levels),'table_changes':66,'all_indices_in_bounds':True,'special_letter_bbox':{c:bounds[c] for c in 'АЕЁИЙдцщрфёй'}}
 result={'file_verification':'passed','runtime_verification':False,'fonts':results}
 (out/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
