"""Reproducible outline-weight trial; preserves accepted advances and originals."""
import ctypes as C,json,hashlib,struct
from pathlib import Path
from build_cyrillic_font import ROOT,g,W,Raster,LETTERS,encode,decode,bbox,game_bitmap
from build_font_probe import runtime_dat,load,dump,sha
from inspect_font import png

def prepare():
 out=ROOT/'build/ru/subtitle-weight';out.mkdir(parents=True,exist_ok=True)
 source=(ROOT/'assets/ru/fonts/MSMINCHO.TTF').read_bytes()
 renamed=source.replace('MS Mincho'.encode('utf-16-be'),'ZZT2 Test'.encode('utf-16-be')).replace('MS-Mincho'.encode('utf-16-be'),'ZZT2-Test'.encode('utf-16-be'))
 buf=C.create_string_buffer(renamed);count=W.DWORD();handle=g.AddFontMemResourceEx(buf,len(renamed),None,C.byref(count));assert handle
 raster=Raster(23)
 original=(ROOT/'build/ru/cyrillic-font/FONTALL.DAT').read_bytes();metrics=load('build/ru/cyrillic-font/report.json')['proposed_compact_metrics']
 current={c:decode(original[32+(3481+i)*144:32+(3482+i)*144]) for i,c in enumerate(LETTERS)}
 try:
  dilated={c:raster.glyph(c,2) for c in LETTERS}
  # Strengthen existing edge coverage by at most one level. Keep zero pixels
  # zero: accepted ink boxes and spacing survive, without touching strokes.
  strong={c:[[min(current[c][y][x]+1,dilated[c][y][x]) if current[c][y][x] else 0 for x in range(24)] for y in range(24)] for c in LETTERS}
 finally:raster.close();g.RemoveFontMemResourceEx(handle)
 width_changes={c:bbox(strong[c])[2]-bbox(strong[c])[0]+1-(bbox(current[c])[2]-bbox(current[c])[0]+1) for c in LETTERS}
 assert all(bbox(strong[c])[2]-bbox(strong[c])[0]+1<metrics[c]['advance'] for c in LETTERS)
 candidate=original[:501296]+b''.join(encode(strong[c]) for c in LETTERS)
 assert candidate!=original, 'Weight trial must alter the rendered glyphs'
 (out/'FONTALL.DAT').write_bytes(candidate)
 # Synthetic bright/dark backgrounds, 1x and 3x. Same widths, no image editing.
 text='Без губернатора Томисака вряд ли\nдостигла бы нынешнего расцвета.'
 for c in set(text)-set(LETTERS)-{' ','\n'}:current[c]=strong[c]=game_bitmap('FONTALL',c);metrics[c]={'advance':12}
 width,height=1160,520;pixels=bytearray(width*height*3)
 for y in range(height):
  color=(18,18,18) if y<260 else (190,180,160)
  for x in range(width):pixels[(y*width+x)*3:(y*width+x)*3+3]=bytes(color)
 for column,chars in enumerate((current,strong)):
  for top in (0,260):
   for scale,dy in ((1,8),(3,70)):
    for row,line in enumerate(text.split('\n')):
     x=10+column*580;y=top+dy+row*26*scale
     # The 3x sample uses only the first part to keep the same two columns.
     for c in line:
      if c==' ':x+=7*scale;continue
      a=chars[c];left=bbox(a)[0]
      if x+24*scale>=580*(column+1):break
      for yy in range(24):
       for xx in range(left,24):
        v=a[yy][xx]
        if not v:continue
        for sy in range(scale):
         for sx in range(scale):
          px,py=x+(xx-left)*scale+sx,y+yy*scale+sy
          if 0<=px<width and 0<=py<height:
           at=(py*width+px)*3;alpha=v/3
           pixels[at:at+3]=bytes(round(pixels[at+k]*(1-alpha)+255*alpha) for k in range(3))
      x+=metrics[c]['advance']*scale
 png(out/'comparison.png',width,height,pixels)
 report=dict(source_ttf_sha256=sha(source),base_dat_sha256=sha(original),candidate_dat_sha256=sha(candidate),
             weight_from=1,weight_to=2,blend='min(balanced+1, strong) only on existing nonzero pixels; zero mask retained',unit='1/8 pixel outline dilation at 8x before bounded edge-coverage strengthening',unchanged_advances=True,width_changes=width_changes,
             comparison='Left accepted / right mild weight; dark and light synthetic backgrounds, 1x and 3x; not an emulator frame',runtime_verified=False)
 dump(out/'report.json',report)
 print(json.dumps(dict(output=str(out),dat_sha256=sha(candidate),max_width_change=max(width_changes.values()),zero_gap_letters=[c for c in LETTERS if bbox(strong[c])[2]-bbox(strong[c])[0]+1==metrics[c]['advance']]),ensure_ascii=False))

if __name__=='__main__':prepare()
