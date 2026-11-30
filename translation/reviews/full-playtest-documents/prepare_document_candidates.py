"""Current-PO document candidates. Only this review folder is written."""
import collections,json,re,sys,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as ec
from audit_segment_document_buffers import machine,DELTA
from imenu_text_layout import advances
idx,profiles,po=ec.load();resolver=ec.Resolver(idx['source_lock']);elf=resolver.data('SLPS_256.06');recipe=ec.read(ec.RECIPE)
active={i['unit']:i for s in ('entries','executable_entries') for i in recipe[s]}
DOCS=[k for k,u in idx['units'].items() if (u.get('path')or[None])[0]=='documents'];READERS=[k for k in idx['units'] if 'IMENU_READ.BIN:' in k]
assert len(DOCS)==33 and len(READERS)==2
CMD=re.compile(r'\[[^\]]*\]');ANGLES=re.compile(r'<[^>\n]*>');DYNAMIC=re.compile(r'\[(?:PIL,\d+|PIF,\d+|PL|NP,\d+|BITEM|V\d+)\]')
# 37-byte lines enforce known page buffer bound.384px is explicitly a conservative authoring attempt,
# not a proven physical document viewport. Commands are preserved; dynamicwidth uses10W only as heuristic.
def metric_text(t):
 t=DYNAMIC.sub('W'*10,t);t=CMD.sub('',t);return t

def quad(t):
 t=metric_text(t)
 if not t:return 0
 a=list(advances(t));return sum(a[:-1])+24

def wrapping(text):
 # Force existing literal angle headings to span at least two lines. The native parser strips
 # arbitrary single-line angle tags; newline at an existing space preserves every token.
 title_breaks=[]
 def heading(m):
  t=m[0]
  if t=='<p>':return t
  hit=re.search(r'[ \t]+',t)
  if not hit:raise ValueError('literal_angle_heading_without_space')
  out=t[:hit.start()]+'\n'+t[hit.end():];title_breaks.append({'before':t,'after':out});return out
 text=ANGLES.sub(heading,text);parts=re.split('(<p>)',text);out=[]
 for part in parts:
  if part=='<p>':out.append(part);continue
  lines=[]
  for paragraph in part.split('\n'):
   if not paragraph.strip():lines.append('');continue
   current=''
   for token in paragraph.split():
    if len(token.encode('cp932'))>37:raise ValueError('unbreakable_token_exceeds37bytes')
    proposed=(current+' '+token) if current else token
    if current and (len(proposed.encode('cp932'))>37 or quad(proposed)>384):lines.append(current);current=token
    else:current=proposed
   lines.append(current)
  out.append('\n'.join(lines))
 laid=''.join(out);assert ec.normalized(laid)==ec.normalized(text);assert ec.COMMANDS.findall(laid)==ec.COMMANDS.findall(text)
 return laid,title_breaks

def parser(k,text):
 u=idx['units'][k];offset,ptr=resolver.resolve(u['file'],u['jp'],u['selector']);assert len(ptr)==1 and u['file']=='SLPS_256.06'
 row={'target_en':text,'pointer_offsets':ptr,'record_offset':ptr[0]-4};m=machine(elf,row);m.r[4]=row['record_offset']+DELTA;m.run(0x208b80-DELTA,limit=2000000);count=m.r[2];assert 0<count<256,(k,count)
 pages=[]
 for page in range(count):
  m=machine(elf,row);m.write(0x800000,0x810000);m.write(0x800004,0x820000)
  for i in range(32):m.write(0x820000+419+i,0xa5,1)
  m.r[4:7]=[0x800000,row['record_offset']+DELTA,page];m.run(0x208840-DELTA,limit=2000000);raw=m.string(0x820000)
  pages.append({'page':page,'bytes_with_nul':len(raw)+1,'over419':len(raw)+1>419,'canary_after419_intact':all(m.read(0x820000+419+i,1)==0xa5 for i in range(32)),'copied_page_cp932_hex':raw.hex(),'copied_page_text':raw.decode('cp932'),'logical_lines':raw.count(b'\n')+1})
 normalized_copy=ec.normalized(' '.join(p['copied_page_text'] for p in pages));expected=ec.normalized(text.replace('<p>',''))
 return {'pages':pages,'page_count':count,'max_bytes_with_nul':max(p['bytes_with_nul'] for p in pages),'buffer_safe':all(not p['over419'] and p['canary_after419_intact'] for p in pages),'content_preserved_after_parser':normalized_copy==expected,'copied_content_normalized':normalized_copy,'expected_content_normalized':expected}

inputs={ec.INDEX,ec.RECIPE,ROOT/'docs/research/inventory-native-pages.md',ROOT/'scripts/audit_segment_document_buffers.py',ROOT/'tests/news_mips.py',ROOT/'scripts/imenu_text_layout.py',ROOT/'scripts/imenu_spacing_patch.py'}
results=[]
for k in DOCS:
 u=idx['units'][k];row=po[k];rawreport=parser(k,row.msgstr);offset,ptr=resolver.resolve(u['file'],u['jp'],u['selector']);original=u['jp'].encode('cp932')+b'\0';assert elf[offset:offset+len(original)]==original
 laid,heading_breaks=wrapping(row.msgstr);assert ec.normalized(laid)==ec.normalized(row.msgstr);assert ec.COMMANDS.findall(laid)==ec.COMMANDS.findall(row.msgstr)
 laidreport=parser(k,laid);reasons=[]
 if not laidreport['buffer_safe']:reasons.append('known419_buffer_overflow_after_layout')
 if not laidreport['content_preserved_after_parser']:reasons.append('known_parser_content_loss_after_layout')
 if 'fuzzy' in row.flags:reasons.append('fuzzy')
 if ec.COMMANDS.findall(row.msgid)!=ec.COMMANDS.findall(row.msgstr):reasons.append('JP_PO_commands_mismatch')
 active_report=None;initial=active.get(k)
 if initial and initial.get('initial_normalized_sha256')==ec.sha(ec.normalized(row.msgstr).encode()):
  tokens=re.findall(r'\S+',row.msgstr);it=iter(initial['initial_whitespace']);restored=next(it) if initial.get('leading_whitespace') else ''
  for j,token in enumerate(tokens):
   restored+=token
   if j<len(tokens)-1 or initial.get('trailing_whitespace'):restored+=next(it)
  active_report={'target_en':restored,'target_sha256':ec.sha(restored.encode()),'parser':parser(k,restored)}
 inputs.add(ec.CATALOGS/u['catalog'])
 results.append({'unit':k,'catalog':u['catalog'],'file':u['file'],'jp':row.msgid,'selector':u['selector'],'original_offset':offset,'pointer_offsets':ptr,'record_offset':ptr[0]-4,'original_record_hex':elf[ptr[0]-4:ptr[0]+20].hex(),'original_text_with_nul_sha256':ec.sha(original),'source_PO_target_en':row.msgstr,'source_PO_target_sha256':ec.sha(row.msgstr.encode()),'target_en':laid,'target_sha256':ec.sha(laid.encode()),'whitespace_only':ec.normalized(laid)==ec.normalized(row.msgstr),'commands_unchanged':ec.COMMANDS.findall(laid)==ec.COMMANDS.findall(row.msgstr),'page_commands_before':row.msgstr.count('<p>'),'page_commands_after':laid.count('<p>'),'explicit_page_commands_added':False,'literal_angle_heading_breaks':heading_breaks,'raw_PO_parser':rawreport,'laid_parser':laidreport,'active':k in active,'active_frozen_parser':active_report,'status':'include_buffer_verified_unknown_runtime_layout' if not reasons else'hold','hold_reasons':reasons,'dynamic_commands':DYNAMIC.findall(laid),'dynamic_default_reserve_for_authoring':'10W per placeholder, heuristic only; not a memory-capacity assumption','laid_max_line_cp932_bytes':max(map(lambda s:len(s.encode('cp932')),laid.replace('<p>','\n').split('\n'))),'laid_max_static_or_heuristic_quad':max(map(quad,laid.replace('<p>','\n').split('\n'))),'actual_window_fit_verified':False})
 print(json.dumps({'unit':k,'raw_max':rawreport['max_bytes_with_nul'],'laid_max':laidreport['max_bytes_with_nul'],'pages':laidreport['page_count'],'raw_content':rawreport['content_preserved_after_parser'],'laid_content':laidreport['content_preserved_after_parser'],'status':results[-1]['status']}),flush=True)
labels=[]
for k in READERS:
 u=idx['units'][k];off,ptr=resolver.resolve(u['file'],u['jp'],u['selector']);inputs.add(ec.CATALOGS/u['catalog']);labels.append({'unit':k,'file':u['file'],'jp':u['jp'],'target_en':po[k].msgstr,'target_sha256':ec.sha(po[k].msgstr.encode()),'selector':u['selector'],'original_offset':off,'pointer_offsets':ptr,'status':'include_source_verified_reader_label_not419_page_payload','actual_window_fit_verified':False})
report={'scope':'All33 current-PO documents plus2reader labels; only candidate output written','source_elf_sha256':ec.sha(elf),'original_parser_code':'208B80 pagecount;208840 copy;11logical lines/page;419byte allocation208BF0','authoring_attempt':{'cp932_byte_limit_per_line':37,'known_memory_reason':'11*37+10LF+1NUL=418<=419; actual parser still executed every page','glyph_quad_budget':384,'font_assumption':'FONT_IMENU inherited from inventory, native24 draw/step observed in reader style12 initial descriptor; final dynamic viewport not proven','dynamic_placeholder_heuristic':'10W for wrapping only; default/custom-name expansion fit remains unknown','no_new_page_commands':True,'no_meaning_shortening':True,'physical_window_acceptance':False},'documents':results,'reader_labels':labels,'approved_units':[r['unit'] for r in results if not r['hold_reasons']]+[r['unit'] for r in labels],'holds':[{'unit':r['unit'],'reasons':r['hold_reasons']} for r in results if r['hold_reasons']],'counts':{'documents':len(results),'reader_labels':len(labels),'active_documents':sum(r['active'] for r in results),'raw_PO_buffer_fail_documents':sum(not r['raw_PO_parser']['buffer_safe'] for r in results),'laid_buffer_fail_documents':sum(not r['laid_parser']['buffer_safe'] for r in results),'raw_parser_content_loss_documents':sum(not r['raw_PO_parser']['content_preserved_after_parser'] for r in results),'laid_parser_content_loss_documents':sum(not r['laid_parser']['content_preserved_after_parser'] for r in results),'include_documents':sum(not r['hold_reasons'] for r in results)},'input_sha256':{str(p.relative_to(ROOT)).replace('\\','/'):ec.sha(p.read_bytes()) for p in sorted(inputs)},'runtime_verified':False,'ISO_written':False,'PO_changed':False,'recipe_changed':False}
ec.dump(OUT/'document_layout_candidates.json',report);print('COUNTS',json.dumps(report['counts']),flush=True)
