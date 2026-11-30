"""Measured CP932 layout with explicit expanded-byte and visible-row budgets."""
import re
from check_cyrillic_font import LETTERS

COMMAND=re.compile(r'\[[^\[\]\r\n]+\]|<(?:mc|mn)>')
TOKEN=re.compile(r'\[[^\[\]\r\n]+\]|<(?:mc|mn)>|[^\s]+')

class LayoutError(ValueError):pass

def measure(text,metrics,step=24):
 width=byte_count=0;pos=0
 for match in COMMAND.finditer(text):
  w,b=measure_plain(text[pos:match.start()],metrics,step);width+=w;byte_count+=b
  tag=match[0]
  if tag.startswith('[C,'):pass
  elif tag in ('<mc>','<mn>','[V0]'):width+=8*(step//2);byte_count+=8
  elif tag in ('[PIL,1]','[PL]','[NP,1]'):width+=(160*step+23)//24;byte_count+=24
  elif tag=='[PIF,1]':width+=(140*step+23)//24;byte_count+=20
  elif tag=='[BITEM]':width+=(336*step+23)//24;byte_count+=64
  else:raise LayoutError('unknown_dynamic_command:'+tag)
  pos=match.end()
 w,b=measure_plain(text[pos:],metrics,step);return width+w,byte_count+b

def measure_plain(text,metrics,step=24):
 width=0
 for c in text:
  if c in LETTERS:width+=(metrics[c]['advance']*step+23)//24
  elif c==' ':width+=(7*step+23)//24
  elif 32<=ord(c)<127:width+=step//2
  elif c in '○←→':width+=step
  else:raise LayoutError(f'unsupported_visible_character:{c!r}')
 return width,len(text.encode('cp932'))

def wrap(text,metrics,width,rows,byte_limit=79,step=24,preserve_paragraphs=False):
 output=[]
 def fits(s):
  w,b=measure(s,metrics,step)
  return w<=width and b<=byte_limit and len(s.encode('cp932'))<=byte_limit
 paragraphs=text.split('\n') if preserve_paragraphs else [' '.join(text.split())]
 for paragraph in paragraphs:
  if not paragraph.strip():output.append('');continue
  # Commands remain attached to words; every original non-whitespace byte
  # is checked after wrapping, including literal button symbols and tags.
  current=''
  for word in paragraph.split():
   if not fits(word):raise LayoutError('unbreakable_token:'+word)
   candidate=(current+' '+word) if current else word
   if current and not fits(candidate):output.append(current);current=word
   else:current=candidate
  if current:output.append(current)
 if len(output)>rows:raise LayoutError(f'visible_rows:{len(output)}>{rows}')
 result='\n'.join(output)
 if text.split()!=result.split():raise LayoutError('non_whitespace_content_changed')
 return result

def document(text,metrics):
 laid=wrap(text,metrics,384,10000,79,preserve_paragraphs=True)
 pages=[];current=[]
 for line in laid.split('\n'):
  proposed='\n'.join(current+[line])
  # Five rows is intentionally below the native eleven-row page limit;
  # native copy has a fixed 419-byte buffer and no internal size check.
  if current and (len(current)>=5 or len(proposed.encode('cp932'))+1>400):pages.append('\n'.join(current));current=[]
  current.append(line)
 if current:pages.append('\n'.join(current))
 result='<p>'.join(pages)
 if text.split()!=result.replace('<p>','\n').split():raise LayoutError('document_content_changed')
 return result
