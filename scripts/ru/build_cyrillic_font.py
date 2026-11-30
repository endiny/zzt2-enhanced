"""Outline-only MS Mincho rasterization via Windows GDI; no extra packages."""
import ctypes as C
from ctypes import wintypes as W
import hashlib, json, struct
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inspect_font import png
from check_cyrillic_font import LETTERS, slot
from inspect_msmincho import game_bitmap, Font
ROOT=Path(__file__).resolve().parents[2]
S=8
class POINT(C.Structure): _fields_=[('x',W.LONG),('y',W.LONG)]
class GM(C.Structure): _fields_=[('blackX',W.UINT),('blackY',W.UINT),('origin',POINT),('incX',C.c_short),('incY',C.c_short)]
class FIXED(C.Structure): _fields_=[('fract',W.WORD),('value',C.c_short)]
class MAT(C.Structure): _fields_=[('eM11',FIXED),('eM12',FIXED),('eM21',FIXED),('eM22',FIXED)]
g=C.WinDLL('gdi32',use_last_error=True)
g.CreateCompatibleDC.restype=W.HDC;g.CreateCompatibleDC.argtypes=[W.HDC]
g.CreateFontW.restype=W.HFONT;g.CreateFontW.argtypes=[C.c_int]*5+[W.DWORD]*8+[W.LPCWSTR]
g.SelectObject.restype=W.HGDIOBJ;g.SelectObject.argtypes=[W.HDC,W.HGDIOBJ]
g.GetGlyphOutlineW.restype=W.DWORD;g.GetGlyphOutlineW.argtypes=[W.HDC,W.UINT,W.UINT,C.POINTER(GM),W.DWORD,W.LPVOID,C.POINTER(MAT)]
g.GetFontData.restype=W.DWORD;g.GetFontData.argtypes=[W.HDC,W.DWORD,W.DWORD,W.LPVOID,W.DWORD]
g.DeleteObject.argtypes=[W.HGDIOBJ];g.DeleteDC.argtypes=[W.HDC]
g.AddFontMemResourceEx.restype=W.HANDLE;g.AddFontMemResourceEx.argtypes=[W.LPVOID,W.DWORD,W.LPVOID,C.POINTER(W.DWORD)]
g.RemoveFontMemResourceEx.argtypes=[W.HANDLE]
class Raster:
 def __init__(self,size):
  self.dc=g.CreateCompatibleDC(None)
  self.font=g.CreateFontW(-round(size*S),0,0,0,400,0,0,0,1,4,0,4,0,'ZZT2 Test')
  assert self.font
  self.old=g.SelectObject(self.dc,self.font)
  n=g.GetFontData(self.dc,0,0,None,0);b=C.create_string_buffer(n);assert g.GetFontData(self.dc,0,0,b,n)==n
  source=(ROOT/'assets/ru/fonts/MSMINCHO.TTF').read_bytes()
  def tables(data):
   return {tag:data[off:off+size] for tag,check,off,size in (struct.unpack_from('>4sIII',data,12+i*16) for i in range(struct.unpack_from('>H',data,4)[0]))}
  supplied,selected=tables(source),tables(b.raw)
  assert all(supplied[t]==selected.get(t) for t in (b'glyf',b'cmap',b'hmtx')), ('GDI font substitution',n,len(source),list(selected))
 def close(self):
  g.SelectObject(self.dc,self.old);g.DeleteObject(self.font);g.DeleteDC(self.dc)
 def raw(self,c):
  m=GM();mat=MAT(FIXED(0,1),FIXED(0,0),FIXED(0,0),FIXED(0,1))
  n=g.GetGlyphOutlineW(self.dc,ord(c),6|0x100,C.byref(m),0,None,C.byref(mat));assert n!=0xffffffff
  b=C.create_string_buffer(n);assert g.GetGlyphOutlineW(self.dc,ord(c),6|0x100,C.byref(m),n,b,C.byref(mat))==n
  stride=(m.blackX+3)//4*4
  return m,[[b.raw[y*stride+x]/64 for x in range(m.blackX)] for y in range(m.blackY)]
 def glyph(self,c,weight=0,baseline=20):
  m,a=self.raw(c); canvas=[[0.0]*192 for _ in range(192)]
  ox=round((192-m.blackX)/2);oy=baseline*S-m.origin.y
  for y,row in enumerate(a):
   for x,v in enumerate(row):
    xx,yy=ox+x,oy+y
    if v and not(0<=xx<192 and 0<=yy<192): raise ValueError((c,'clipping',xx,yy))
    if 0<=xx<192 and 0<=yy<192:canvas[yy][xx]=v
  assert ox>=weight and oy>=weight and ox+m.blackX+weight<=192 and oy+m.blackY+weight<=192, (c,'dilation clipping')
  if weight:
   # Isotropic max-filter radius in supersample pixels; 1 = 1/8 px.
   r=weight;old=canvas
   canvas=[[max(old[yy][xx] for yy in range(max(0,y-r),min(192,y+r+1)) for xx in range(max(0,x-r),min(192,x+r+1))) for x in range(192)] for y in range(192)]
  coverage=[[sum(canvas[y*S+dy][x*S+dx] for dy in range(S) for dx in range(S))/(S*S) for x in range(24)] for y in range(24)]
  return [[min(3,int(v*3+.5)) for v in row] for row in coverage]
def encode(a):return bytes(sum(a[y][x+k]<<(2*k) for k in range(4)) for y in range(24) for x in range(0,24,4))
def decode(b):return [[b[y*6+x//4]>>(2*(x%4))&3 for x in range(24)] for y in range(24)]
def bbox(a):
 p=[(x,y) for y,r in enumerate(a) for x,v in enumerate(r) if v];return [min(x for x,y in p),min(y for x,y in p),max(x for x,y in p),max(y for x,y in p)]
class Sheet:
 def __init__(self,w,h):self.w=w;self.h=h;self.p=bytearray([23,28,34]*w*h)
 def glyph(self,a,x,y,scale=1):
  for yy,row in enumerate(a):
   for xx,v in enumerate(row):
    if not v:continue
    color=bytes([23+round(v*232/3)]*3)
    for dy in range(scale):
     for dx in range(scale):
      px,py=x+xx*scale+dx,y+yy*scale+dy
      assert 0<=px<self.w and 0<=py<self.h, ('sheet bounds',px,py)
      at=(py*self.w+px)*3;self.p[at:at+3]=color
 def line(self,text,x,y,glyphs,scale=1):
  for c in text:
   if c!=' ':self.glyph(glyphs[c],x,y,scale)
   x+=(12 if ord(c)<128 else 24)*scale
 def compact(self,text,x,y,glyphs,scale=1):
  for c in text:
   if c==' ':x+=7*scale;continue
   a=glyphs[c];left,top,right,bottom=bbox(a)
   self.glyph(a,x+(1-left)*scale,y,scale)
   x+=(right-left+3)*scale
 def save(self,p):
  assert len(self.p)==self.w*self.h*3
  png(p,self.w,self.h,self.p)
def main():
 out=ROOT/'build/ru/cyrillic-font';out.mkdir(parents=True,exist_ok=True)
 font_bytes=(ROOT/'assets/ru/fonts/MSMINCHO.TTF').read_bytes()
 # Same-length temporary names avoid an installed MS Mincho taking precedence.
 font_bytes=font_bytes.replace('MS Mincho'.encode('utf-16-be'),'ZZT2 Test'.encode('utf-16-be')).replace('MS-Mincho'.encode('utf-16-be'),'ZZT2-Test'.encode('utf-16-be'))
 font_buffer=C.create_string_buffer(font_bytes);font_count=W.DWORD()
 registered=g.AddFontMemResourceEx(font_buffer,len(font_bytes),None,C.byref(font_count))
 assert registered, ('AddFontMemResourceEx',C.get_last_error())
 r=Raster(23)
 print({c:(r.raw(c)[0].blackX/S,r.raw(c)[0].origin.y/S,r.raw(c)[0].blackY/S) for c in 'АЁЙдцщёйруф' })
 variants={}
 for name,size,weight in [('light',23,0),('balanced',23,1),('strong',23,2)]:
  rr=Raster(size);variants[name]={c:rr.glyph(c,weight) for c in LETTERS};rr.close()
 original={c:game_bitmap('FONTALL',c) for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,!?-:()'}
 report={'ttf_sha256':hashlib.sha256((ROOT/'assets/ru/fonts/MSMINCHO.TTF').read_bytes()).hexdigest(),'method':'GDI GetGlyphOutlineW GRAY8 | UNHINTED, 184 ppem; box 8x8; round to levels 0,1,2,3','baseline':20,'selected':'balanced','runtime_verified':False,'variants':{},'files':{}}
 for name,chars in variants.items():
  report['variants'][name]={'ppem':23,'dilation_supersample_pixels':{'light':0,'balanced':1,'strong':2}[name],'bbox':{c:bbox(a) for c,a in chars.items()}}
 # Side-by-side 1x and nearest-neighbour 4x. Rows: embedded22, light, balanced, strong.
 f=Font(ROOT/'assets/ru/fonts/MSMINCHO.TTF');sample='АЁЙЖДдцщёйфя'
 sheet=Sheet(1500,560)
 embedded={}
 for c in sample:
  a=f.bitmap(c,22);p=[[0]*24 for _ in range(24)]
  for y,row in enumerate(a):
   for x,v in enumerate(row):p[y][x]=v*3
  embedded[c]=p
 for row,(name,chars) in enumerate([('BITMAP22',embedded),('LIGHT',variants['light']),('BALANCED',variants['balanced']),('STRONG',variants['strong'])]):
  y=12+row*138
  sheet.line(name,8,y,original);sheet.line(sample,130,y,chars);sheet.line(sample,130,y+32,chars,4)
 sheet.save(out/'comparison.png')
 chars=variants['balanced'];mixed={**original,**chars}
 texts=['ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz','АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ','абвгдеёжзийклмнопрстуфхцчшщъыьэюя','The door is locked.','Дверь заперта.','Please bring some water.','Принесите, пожалуйста, воды.','Ещё один шаг: дождь, подъезд, щит.','Ёё Йй Дд Цц Щщ Фф Уу']
 sh=Sheet(1500,730)
 y=10
 for text in texts:
  sh.line(text,12,y,mixed);y+=32
 sh.compact('Ёё Йй Дд Цц Щщ Фф Уу',12,360,mixed,3)
 sh.compact('Дверь заперта.',12,450,mixed,3)
 sh.line('The door is locked.',12,550,mixed,3)
 sh.save(out/'samples.png')
 spacing=Sheet(1000,490)
 for i,text in enumerate(['Дверь заперта.','Принесите, пожалуйста, воды.','Ещё один шаг: дождь, подъезд, щит.']):
  y=8+i*140
  spacing.line('24PX',8,y,original);spacing.line(text,90,y,mixed)
  spacing.line('FIT',8,y+32,original);spacing.compact(text,90,y+32,mixed)
  spacing.compact(text,90,y+65,mixed,2)
 spacing.save(out/'spacing.png')
 report['proposed_compact_metrics']={c:{'advance':bbox(a)[2]-bbox(a)[0]+3,'draw_offset_x':1-bbox(a)[0]} for c,a in chars.items()}
 report['compact_space_advance']=7
 report['compact_metrics_active_in_dat']=False
 report['accepted_visual_reference']='spacing.png / FIT; user accepted 2026-11-27; runtime not verified'
 report['mapping']={c:{'cp932':c.encode('cp932').hex(),'table_slot':slot(c),'glyph_index':3481+i} for i,c in enumerate(LETTERS)}
 for name in ('FONTALL','FONT_IMENU'):
  folder=ROOT/'extracted/jp/archives/ROOT/FONT';data=(folder/f'{name}.DAT').read_bytes();table=(folder/f'{name}.TBL').read_bytes();patched=bytearray(table);n=(len(data)-32)//144
  addition=b''.join(encode(chars[c]) for c in LETTERS)
  for i,c in enumerate(LETTERS):
   assert struct.unpack_from('<H',table,2*slot(c))[0]==65535
   struct.pack_into('<H',patched,2*slot(c),n+i)
   assert decode(addition[i*144:(i+1)*144])==chars[c]
  target=data+addition
  assert target[:len(data)]==data and len(target)==510800
  allowed={2*slot(c)+i for c in LETTERS for i in range(2)}
  assert all(a==b or i in allowed for i,(a,b) in enumerate(zip(table,patched)))
  (out/f'{name}.DAT').write_bytes(target);(out/f'{name}.TBL').write_bytes(patched)
  report['files'][name]={'original_glyphs_preserved':n,'new_glyph_indices':[n,n+65],'dat_bytes':len(target),'tbl_bytes':len(table),'dat_sha256':hashlib.sha256(target).hexdigest(),'tbl_sha256':hashlib.sha256(patched).hexdigest(),'source_dat_sha256':hashlib.sha256(data).hexdigest(),'source_tbl_sha256':hashlib.sha256(table).hexdigest()}
 (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 r.close()
 if registered:g.RemoveFontMemResourceEx(registered)
 print('Generated',out)
if __name__=='__main__':main()


