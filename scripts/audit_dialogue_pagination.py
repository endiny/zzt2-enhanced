"""Read-only PO/current-recipe audit of redundant dialogue LF and page risks.

39/42-column estimates are hypotheses unless an entry has explicit geometry.
No changes to catalogs, recipe, game files or ISO. No translation shortening.
"""
import argparse
import hashlib
import math
import re
from collections import Counter,defaultdict
from pathlib import Path

import en_catalog as catalog
from compile_chapter1_bank import measured,wrap_bank

ROOT=catalog.ROOT
ALREADY_FIXED={f'segments/S09/scene::MES_02_03_00_{n:03d}_EVE' for n in [11,183,14,184]}


def variants(text,width,preserve_paragraphs=False):
    """Reflow whitespace only, retaining command order and all words."""
    if '<p>' in text or '\r' in text or '\t' in text:
        return dict(status='explicit_page_or_non_LF_control_requires_review')
    try:
        result=wrap_bank(text,width,1024,paragraphs=preserve_paragraphs)
    except ValueError as error:
        return dict(status=str(error))
    if catalog.normalized(result)!=catalog.normalized(text):raise ValueError('Audit changed words')
    if catalog.COMMANDS.findall(result)!=catalog.COMMANDS.findall(text):raise ValueError('Audit changed commands')
    lines=result.split('\n')
    return dict(status='whitespace_only_candidate',text=result,lines=len(lines),
                hypothetical_two_row_pages=math.ceil(len(lines)/2),
                reserved_line_lengths=[measured(line) for line in lines])


def default_expansion(text,names):
    def replace(match):
        token=match.group();kind,number=token[1:-1].split(',')
        field='surname' if kind=='PIL' else 'given'
        return names.get((int(number)-1,field),token)
    return re.sub(r'\[PI[LF],\d+\]',replace,text)


def timing_index():
    result={}
    for path in (ROOT/'translation/segments').glob('*/timing_status.json'):
        data=catalog.read(path)
        for group in data.get('groups',[]):
            for ident in group.get('mes_ids',[]):
                key=(data.get('segment',path.parent.name),ident)
                result[key]=dict(classification=group.get('timing_class','unknown'),
                    group=group.get('group'),source=path.relative_to(ROOT).as_posix(),
                    original_interval=group.get('original_display_interval'))
    return result


def audit():
    index,profiles,rows=catalog.load();recipe=catalog.read(catalog.RECIPE)
    spec,compile_report=catalog.compile_current()
    timing=timing_index();names={}
    for entry in spec['executable_entries']:
        match=re.fullmatch(r'CHAR_(\d+)\.(surname|given)',entry['id'])
        if match:names[int(match[1]),match[2]]=entry['target_en']
    counts=Counter();candidates=[];all_rows=[];other=Counter();duplicates=defaultdict(list)
    for instruction,entry in zip(recipe['entries'],spec['entries']):
        if not entry['id'].startswith('MES_'):
            other[entry.get('kind','unknown')]+=1;continue
        counts['active_mes']+=1
        key=instruction['unit'];unit=index['units'][key];row=rows[key]
        text=entry['target_en'];profile=profiles.get(unit.get('profile'),{})
        segment=key.split('/')[1] if key.startswith('segments/') else key.split('::')[0]
        classification=timing.get((segment,entry['id']),dict(classification='unknown',source=None))
        if profile.get('automatic_cues'):
            classification=dict(classification='automatic',source='explicit active automatic_cues profile')
        geometry=profile.get('native_ascii_grid')
        if unit.get('profile','').startswith('saeki_police_dialogue42_'):
            geometry=dict(visible_bytes=42,rows=2,viewport_width=525,basis='focused native controller evidence')
        item=dict(unit=key,file=entry['file'],id=entry['id'],segment=segment,
            source_profile=unit.get('profile'),layout_mode=instruction.get('layout_mode'),
            timing=classification,geometry=geometry,geometry_verified=bool(geometry),
            current_text=text,po_text=row.msgstr,jp=row.msgid,current_lines=len(text.split('\n')),
            current_hypothetical_two_row_pages=math.ceil(len(text.split('\n'))/2),
            command_tokens=catalog.COMMANDS.findall(text),flags=[])
        if key in ALREADY_FIXED:
            counts['already_fixed_four_excluded']+=1;item['status']='already_fixed_previous_request';all_rows.append(item);continue
        for width in [39,42]:item[f'reflow_{width}']=variants(text,width)
        item['po_lines']=len(row.msgstr.split('\n'))
        item['jp_lines']=len(row.msgid.split('\n'))
        for width in [39,42]:
            item[f'reflow_{width}_preserve_PO_LF']=variants(row.msgstr,width,True)
            alternative=item[f'reflow_{width}_preserve_PO_LF']
            if (alternative.get('status')=='whitespace_only_candidate'
                and alternative['hypothetical_two_row_pages']<item['current_hypothetical_two_row_pages']):
                item['flags'].append(f'fewer_pages_at_{width}_preserving_PO_LF_if_two_rows')
        expanded=default_expansion(text,names)
        item['default_names_differ']=expanded!=text
        if expanded!=text:item['current_defaults']=expanded;item['reflow_42_defaults']=variants(expanded,42)
        valid39=item['reflow_39'].get('status')=='whitespace_only_candidate'
        valid42=item['reflow_42'].get('status')=='whitespace_only_candidate'
        if not item['geometry_verified']:counts['unknown_actual_window']+=1
        if valid39 and item['reflow_39']['lines']<item['current_lines']:
            item['flags'].append('fewer_LF_even_at_39_authoring_columns')
        if valid39 and item['reflow_39']['hypothetical_two_row_pages']<item['current_hypothetical_two_row_pages']:
            item['flags'].append('fewer_pages_at_39_if_two_rows')
        if valid42 and item['reflow_42']['hypothetical_two_row_pages']<item['current_hypothetical_two_row_pages']:
            item['flags'].append('fewer_pages_at_42_if_two_rows')
        if valid42 and item['reflow_42']['lines']==1 and item['current_lines']>1:
            item['flags'].append('single_line_with_full_dynamic_reservations_at_42')
        defaults=item.get('reflow_42_defaults',{})
        if defaults.get('status')=='whitespace_only_candidate' and valid42 and defaults['lines']<item['reflow_42']['lines']:
            item['flags'].append('dynamic_names_excess_reserve_in_default_only_case')
        if item['geometry_verified']:
            width=geometry['visible_bytes']
            if any(measured(line)>width for line in text.split('\n')):
                item['flags'].append('over_known_geometry_under_reserved_dynamic_expansion')
        if not valid39 or not valid42:item['flags'].append('control_or_unbreakable_word_needs_separate_check')
        duplicates[(catalog.normalized(row.msgid),catalog.normalized(row.msgstr))].append(key)
        opportunity=any(flag.startswith(('fewer_','single_line_','dynamic_names_')) for flag in item['flags'])
        item['status']='review_candidate' if opportunity else 'no_redundant_LF_found_by_static_pass'
        if opportunity:
            item['review_required']=['original LF/paragraph intent','actual consumer width/row count','timing/voice synchronization']
            item['priority']=0 if segment in ('S08','S09') else 1 if classification['classification']=='automatic' else 2
            candidates.append(item)
        all_rows.append(item)
    candidates.sort(key=lambda x:(x['priority'],-(x['current_hypothetical_two_row_pages']-x['reflow_42'].get('hypothetical_two_row_pages',x['current_hypothetical_two_row_pages'])),x['unit']))
    counts['candidates']=len(candidates)
    for flag in sorted({f for r in candidates for f in r['flags']}):counts[flag]=sum(flag in r['flags'] for r in candidates)
    counts['candidate_known_geometry']=sum(r['geometry_verified'] for r in candidates)
    counts['candidate_unknown_geometry']=len(candidates)-counts['candidate_known_geometry']
    counts['candidate_S08_S09']=sum(r['segment'] in ('S08','S09') for r in candidates)
    counts['candidate_automatic']=sum(r['timing']['classification']=='automatic' for r in candidates)
    counts['candidate_unknown_timing']=sum(r['timing']['classification']=='unknown' for r in candidates)
    counts['unique_candidate_JP_EN_pairs']=len({(catalog.normalized(r['jp']),catalog.normalized(r['po_text'])) for r in candidates})
    counts['page_candidates_even_at_39_in_S08_S09']=sum(r['segment'] in ('S08','S09') and 'fewer_pages_at_39_if_two_rows' in r['flags'] for r in candidates)
    checksum=hashlib.sha256()
    for path in sorted(catalog.CATALOGS.rglob('*.po')):
        checksum.update(path.relative_to(ROOT).as_posix().encode());checksum.update(path.read_bytes())
    return dict(schema_version=1,scope='All active MES entries in current PO recipe, excluding four already-fixed police entries from candidate list',
        recipe_sha256=catalog.sha(catalog.RECIPE.read_bytes()),profiles_sha256=catalog.sha(catalog.PROFILES.read_bytes()),catalogs_sha256=checksum.hexdigest(),
        bindings_sha256=catalog.sha(catalog.INDEX.read_bytes()),
        counts=dict(counts),non_MES_entries_not_claimed_as_dialogue=dict(other),
        limitations=['Static candidates are not confirmed game defects','39 is an authoring hypothesis, not a universal physical limit',
                    '42x2 page estimates apply to other windows only after consumer investigation',
                    'Removing original paragraph boundaries requires contextual review',
                    'Default-name expansion does not bound custom names','No automatic timing inferred from MES storage order'],
        segments=dict(Counter(r['segment'] for r in candidates)),
        duplicate_context_groups=[v for v in duplicates.values() if len(v)>1],
        candidates=candidates,all_mes=all_rows,translations_changed=False,recipe_changed=False,iso_written=False,runtime_verified=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'analysis/text/dialogue_pagination_audit.json')
    args=parser.parse_args();result=audit();catalog.dump(args.output,result)
    print(dict(counts=result['counts'],segments=result['segments']))


if __name__=='__main__':main()
