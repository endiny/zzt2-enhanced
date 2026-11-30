"""Read-only bulk current-PO item-name audit; writes only this review directory."""
import collections,json,re,sys,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as ec
from catalog_items import export_catalog
from imenu_text_layout import advances
OUT=Path(__file__).resolve().parent
idx,profiles,po=ec.load();resolver=ec.Resolver(idx['source_lock']);recipe=ec.read(ec.RECIPE)
recipe_sha=ec.sha(ec.RECIPE.read_bytes());index_sha=ec.sha(ec.INDEX.read_bytes())
active_instructions=[z for section in ('entries','executable_entries') for z in recipe[section]]
resolved={};aliases=collections.defaultdict(list);active=collections.defaultdict(list)
for key,u in idx['units'].items():
 if not u.get('selector'):continue
 offset,pointers=resolver.resolve(u['file'],u['jp'],u['selector']);resolved[key]=(offset,pointers)
 for p in pointers:aliases[(u['file'],p)].append(key)
for instruction in active_instructions:
 key=instruction['unit'];u=idx['units'][key]
 for p in resolved[key][1]:active[(u['file'],p)].append(key)
cat={x['key']:x for x in export_catalog()['items']};elf=resolver.data('SLPS_256.06');D=0xfef80
keys=[key for key,u in idx['units'].items() if re.fullmatch(r'segments/(S(?:0[1-9]|1[0-9]|2[0-3])|G04-[ABCD])/[^:]+::ITEM_\d{4}\.name',key)]
assert len(keys)==330,len(keys)
readiness={};input_files={ec.INDEX,ec.RECIPE,ROOT/'translation/ui/item_name_shortening_changes.json',ROOT/'translation/plan/remaining_tug_review_checkpoint.json',OUT/'item_name_list_profile_evidence.json'}
for segment in sorted({key.split('/')[1] for key in keys}):
 ap=ROOT/f'translation/segments/{segment}/acceptance.json';a=ec.read(ap);input_files.add(ap)
 refs=list(a.get('review_sources',[]))
 if segment.startswith('G04-'):refs+= [f'translation/reviews/{segment}/final_receipt.json',f'translation/reviews/{segment}/coverage.json']
 refs=list(dict.fromkeys(refs));missing=[]
 for ref in refs:
  path=ROOT/ref
  if path.is_file():input_files.add(path)
  else:missing.append(ref)
 readiness[segment]={'acceptance_path':str(ap.relative_to(ROOT)).replace('\\','/'),'jp_meaning_review':a.get('jp_meaning_review'),'english_editorial_review':a.get('english_editorial_review'),'source_validation':a.get('source_validation'),'review_sources':refs,'missing_evidence_paths':missing,'runtime_verified_in_ledger':a.get('runtime_verified',False),'historical_not_new_manual_review':True,'legacy_receipts_not_automatically_rebased_to_PO':True,'approved_name_shortening_delta':'translation/ui/item_name_shortening_changes.json','current_PO_equal_to_migration_target_required':True}
 # Existing stage ledgers are evidence; this audit does not grant a new semantic approval.
 readiness[segment]['stage_ledger_exists']=bool(a.get('manual_stage_ledger'))
copies=[];groups=collections.defaultdict(list)
for key in sorted(keys,key=lambda k:(0,int(k.split('/')[1][1:]),k) if k.split('/')[1].startswith('S') else(1,k.split('/')[1],k)):
 u=idx['units'][key];row=po[key];offset,pointers=resolved[key];item=cat[u['local_id'].split('.')[0]];jp=item['jp'];us=item['source_en'];segment=key.split('/')[1]
 assert u['file']=='SLPS_256.06' and pointers==[jp['name']['pointer_offset']] and offset==jp['name']['offset'] and row.msgid==jp['name']['text']
 assert pointers==[jp['record_offset']+0x10]
 raw=row.msgid.encode('cp932')+b'\0';assert elf[offset:offset+len(raw)]==raw;assert struct.unpack_from('<I',elf,pointers[0])[0]==offset+D
 target_sha=ec.sha(row.msgstr.encode('utf-8'));same_target=target_sha==u['original_target_sha256'];input_files.add(ec.CATALOGS/u['catalog'])
 reasons=[]
 if 'fuzzy' in row.flags:reasons.append('fuzzy')
 if not row.msgstr or not row.msgstr.strip():reasons.append('empty')
 if not row.msgstr.isascii():reasons.append('non_ascii')
 if ec.COMMANDS.findall(row.msgstr):reasons.append('commands_or_dynamic_substitutions')
 if any(ord(c)<32 or ord(c)==127 for c in row.msgstr):reasons.append('control_or_line_break')
 if not same_target:reasons.append('current_PO_differs_from_migration_target_requires_explicit_review_chain')
 if not readiness[segment]['stage_ledger_exists'] or readiness[segment]['missing_evidence_paths']:reasons.append('readiness_reference_incomplete')
 quads=[];right=None;steps=[]
 if not any(v in reasons for v in ('non_ascii','commands_or_dynamic_substitutions','control_or_line_break','empty')):
  steps=[max(7,(metric*15+23)//24) for metric in advances(row.msgstr)];x=0
  for char,step in zip(row.msgstr,steps):quads.append({'char':char,'left':x,'right_exclusive':x+15,'step':step});x+=step
  right=max(q['right_exclusive'] for q in quads)
  if right>133:reasons.append('full_quad_width_exceeds_133')
 akeys=aliases[('SLPS_256.06',pointers[0])];aliasrows=[{'unit':ak,'target_en':po[ak].msgstr,'target_sha256':ec.sha(po[ak].msgstr.encode()),'jp':po[ak].msgid,'fuzzy':'fuzzy' in po[ak].flags} for ak in akeys]
 if any(z['target_en']!=row.msgstr for z in aliasrows):reasons.append('alias_target_conflict')
 if any(z['fuzzy'] for z in aliasrows):reasons.append('fuzzy_alias')
 active_keys=active[('SLPS_256.06',pointers[0])]
 c={'unit':key,'segment':segment,'item_id':item['item_id'],'item_key':item['key'],'global_table_index':jp['index'],'category':jp['category'],'model':jp['model']['text'],'catalog':u['catalog'],'jp':row.msgid,'source_US':us['name']['text'],'target_en':row.msgstr,'target_sha256':target_sha,'migration_target_sha256':u['original_target_sha256'],'current_PO_equals_migration_target':same_target,'file':u['file'],'selector':u['selector'],'original_offset':offset,'pointer_offsets':pointers,'definition_offset':jp['record_offset']+8,'name_pointer_definition_delta':8,'source_raw_with_nul_hex':raw.hex(),'source_raw_with_nul_sha256':ec.sha(raw),'original_pointer_bytes_hex':elf[pointers[0]:pointers[0]+4].hex(),'aliases':aliasrows,'active_units_for_pointer':active_keys,'active_pointer':bool(active_keys),'full_quad_right_exclusive':right,'full_quad_height':18,'advance_total':sum(steps) if steps else None,'quad_positions':quads,'hold_reasons':reasons,'readiness_segment_reference':segment,'runtime_verified':False}
 copies.append(c);groups[('SLPS_256.06',pointers[0])].append(c)
candidates=[];approved=[];holds=[];excluded=[];conflicts=[]
for locator,items in groups.items():
 chosen=items[0];reasons=list(dict.fromkeys(z for x in items for z in x['hold_reasons']))
 g={'file':locator[0],'pointer_offset':locator[1],'chosen_unit':chosen['unit'],'candidatecopies':[x['unit'] for x in items],'aliases':chosen['aliases'],'active_units':chosen['active_units_for_pointer'],'target_sha256':chosen['target_sha256'],'full_quad_right_exclusive':chosen['full_quad_right_exclusive'],'hold_reasons':reasons}
 if chosen['active_pointer']:g['status']='already_active_excluded';excluded.append(g)
 elif reasons:g['status']='hold';holds.append(g)
 else:g['status']='approved_static_name_list_candidate';approved.append(chosen['unit'])
 if 'alias_target_conflict' in reasons:conflicts.append(g)
 candidates.append(g)
# Source/target inputs must still be the same at the end; root may edit recipe after this snapshot.
assert ec.sha(ec.INDEX.read_bytes())==index_sha
for key in keys:
 assert ec.sha(po[key].msgstr.encode())==next(x['target_sha256'] for x in copies if x['unit']==key)
report={'scope':'All330 prepared item names: S01-S23 178 plusG04 152; no targets changed','source_of_targets':'Current PO via en_catalog.load, not historical JSON targets','active_recipe_entries_at_snapshot':len(active_instructions),'active_recipe_sha256_at_snapshot':recipe_sha,'source_elf_sha256':ec.sha(elf),'all_catalog_units_examined_for_aliases':len(idx['units']),'formula':{'metric':'12+nibble from imenu_spacing_patch.metric_table (same imenu_text_layout.advances)','step':'max(7,(metric*15+23)//24)','full_quad_right':'max_i(sum(step_j for j<i)+15)','quad_wh':[15,18],'budget':133,'consumer_evidence':'item_name_list_profile_evidence.json','consumer':'SLPS item lookup→definition+8→343280, one proven IMENU list profile; other windows not accepted'},'counts':{'S_candidate_fields':sum(x['segment'].startswith('S') for x in copies),'G04_candidate_fields':sum(x['segment'].startswith('G04') for x in copies),'candidatecopies':len(copies),'unique_candidate_pointer_fields':len(groups),'active_pointer_groups_excluded':len(excluded),'new_approved_units':len(approved),'hold_groups':len(holds),'alias_conflicts':len(conflicts)},'approved_units':approved,'candidatecopies':copies,'pointer_groups':candidates,'active_excluded':excluded,'holds':holds,'conflicts':conflicts,'readiness':readiness,'readiness_limitations':['Reuses existing full independent JP/US/EN ledgers, editorial deltas and explicit user-approved short-name journal. This is a new file/source/layout audit, not a repeated full semantic review.','G04 final_receipts plus remaining_tug_review_checkpoint are evidence. Legacy receipts remain historical when their names were later shortened with user permission.','Current PO targets must equal locked migration target SHA; no invented review status elevation.'],'input_sha256':{str(p.relative_to(ROOT)).replace('\\','/'):ec.sha(p.read_bytes()) for p in sorted(input_files)},'runtime_verified':False,'ISO_written':False,'profiles_changed':False,'targets_changed':False,'continuation':'Coordinator adds approved_units as one exact-target guarded package, runs pixel postcheck/preflight/readback, and reports actual ISO integration separately.'}
ec.dump(OUT/'bulk_item_names_candidates.json',report)
print(json.dumps(report['counts']));print('hold reasons',dict(collections.Counter(r for x in holds for r in x['hold_reasons'])))
