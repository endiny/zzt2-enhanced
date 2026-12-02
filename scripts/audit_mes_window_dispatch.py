"""Conservative basic-block constant tracing of native MES queue consumers.

Explicit setter->queue chains prove the selected style. Channel alone never
proves inherited style/geometry. Unknown registers/branches fail to unknown.
"""
import argparse
import struct
from collections import Counter,defaultdict
from pathlib import Path
import en_catalog as catalog
from find_text import messages

ROOT=catalog.ROOT
QUEUE=0x1993a0
SET_STYLE=0x199120
ELF_DELTA=0xfef80


def window_profiles(elf):
    """Native constructor inputs, NOT final clipping widths or ASCII limits."""
    result=[]
    for family in range(11):
        profile,secondary,*_=struct.unpack_from('<4I',elf,0x3e04e0-ELF_DELTA+family*16)
        values=struct.unpack_from('<14i',elf,profile-ELF_DELTA+0x48)
        result.append(dict(family=family,profile_va=profile,secondary_profile_va=secondary,
            source_columns=values[0],physical_byte_stride=values[0]*2,rows=values[1],
            glyph_width=values[2],glyph_height=values[3],step_x=values[4],step_y=values[5],
            final_clip_verified=False))
    return result


def signed16(value):return value-65536 if value&32768 else value


def jump_target(word,pc):return ((pc+4)&0xf0000000)|((word&0x3ffffff)<<2)


def assign(regs,word):
    op,rs,rt,rd,sa,fn=word>>26,(word>>21)&31,(word>>16)&31,(word>>11)&31,(word>>6)&31,word&63
    imm=signed16(word&65535)
    def setreg(reg,value):
        if reg:regs[reg]=None if value is None else value&0xffffffff
    if word==0:return
    if op==15:setreg(rt,(word&65535)<<16)
    elif op in (9,25):setreg(rt,None if regs[rs] is None else regs[rs]+imm)
    elif op in (12,13,14):
        value=regs[rs]
        setreg(rt,None if value is None else (value&(word&65535) if op==12 else value|(word&65535) if op==13 else value^(word&65535)))
    elif op==0:
        a,b=regs[rs],regs[rt]
        if fn in (0x21,0x2d,0x25,0x26,0x24,0x23):
            if a is None or b is None:value=None
            elif fn in (0x21,0x2d):value=a+b
            elif fn==0x25:value=a|b
            elif fn==0x26:value=a^b
            elif fn==0x24:value=a&b
            else:value=a-b
            setreg(rd,value)
        elif fn in (0,2,3):setreg(rd,None if b is None else (b<<sa if fn==0 else b>>sa if fn==2 else (b if b<0x80000000 else b-0x100000000)>>sa))
        elif fn not in (8,9,0xc,0xd,0xf,0x11,0x13):setreg(rd,None)
    elif op in (32,33,34,35,36,37,38,39,48,55):setreg(rt,None)
    elif op in (8,10,11,24,26,27):setreg(rt,None)
    elif op==17:
        if rs in (0,2):setreg(rt,None)
    elif op==30:setreg(rt,None) # R5900 LQ
    elif op in (28,31):
        if op==28:setreg(rd,None)
    elif op not in (1,2,3,4,5,6,7,20,21,22,23,40,41,42,43,44,45,46,47,49,50,51,52,53,54,56,57,58,59,60,61,62,63):
        # Unsupported instruction: forget all mutable registers.
        regs[:]=[0]+[None]*31


def trace(data):
    if data[:4]!=b'MWo3':raise ValueError('Expected MWo3')
    base,code_size=struct.unpack_from('<II',data,8);end=0x40+code_size
    if not 0x40<=end<=len(data):raise ValueError('Invalid MWo3 code extent')
    targets=set()
    for offset in range(0x40,end,4):
        word=struct.unpack_from('<I',data,offset)[0];op=word>>26
        if op in (1,4,5,6,7,20,21,22,23):targets.add(base+offset+4+signed16(word&65535)*4)
        elif op in (2,3):targets.add(jump_target(word,base+offset))
    regs=[0]+[None]*31;style=None;setter=None;calls=[];offset=0x40
    while offset+4<=end:
        pc=base+offset
        if pc in targets:regs=[0]+[None]*31;style=setter=None
        word=struct.unpack_from('<I',data,offset)[0];op=word>>26;fn=word&63
        transfer=op in (1,2,3,4,5,6,7,20,21,22,23) or (op==0 and fn in (8,9))
        if not transfer:
            assign(regs,word);offset+=4;continue
        if offset+8>end:break
        if op in (20,21,22,23): # branch-likely delay slot is conditional
            regs=[0]+[None]*31;style=setter=None;offset+=8;continue
        delay=struct.unpack_from('<I',data,offset+4)[0];assign(regs,delay)
        if op==3:
            target=jump_target(word,pc)
            if target==SET_STYLE:
                style=regs[4] if regs[4] is not None and 0<=regs[4]<11 else None
                setter=pc if style is not None else None
            elif target==QUEUE:
                args=[]
                for reg in range(5,12):
                    value=regs[reg]
                    if value==0:break
                    args.append(value)
                    if value is None:break # may be the terminating zero
                calls.append(dict(call_va=pc,channel=regs[4],record_addresses=args,
                                  explicit_style=style,style_setter_va=setter))
                style=setter=None
            else:style=setter=None
            # MIPS ABI: unknown return values and volatile argument/temp regs.
            for reg in [*range(1,16),24,25,31]:regs[reg]=None
        else:regs=[0]+[None]*31;style=setter=None
        offset+=8
    return calls


def audit():
    index,_,_=catalog.load();recipe=catalog.read(catalog.RECIPE)
    elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
    elf_sha=catalog.sha(elf)
    if elf_sha!='e2d83e6dbb649d18f2d0bfb94eee8631f3c85d54796b4a3d9198259bd9ac7964':
        raise ValueError('Unsupported JP executable')
    active=defaultdict(list)
    for e in recipe['entries']:
        if e['id'].startswith('MES_'):active[e['file']].append(e)
    result=[];calls_out=[];sources=[];styles=Counter();channels=Counter()
    for file,entries in sorted(active.items()):
        path=ROOT/'extracted/jp'/index['source_lock'][file]['path'];raw=path.read_bytes()
        if catalog.sha(raw)!=index['source_lock'][file]['sha256']:raise ValueError('Overlay differs: '+file)
        mes,_=messages(path)
        by_id={row['id']:row for row in mes}
        calls=trace(raw);by_record=defaultdict(list)
        for call in calls:
            call=dict(file=file,**call);calls_out.append(call)
            for record in call['record_addresses']:
                if record is not None:by_record[record].append(call)
        for e in entries:
            row=by_id.get(e['id']);evidence=[]
            if row:
                record=row['load_base']+row['text_pointer_offset']-4
                evidence=by_record.get(record,[])
            else:record=None
            known_channels={c['channel'] for c in evidence if c['channel'] is not None}
            observed_styles={c['explicit_style'] for c in evidence}
            # Every statically found call must agree; absence of other dynamic
            # consumers is not claimed by this basic-block pass.
            if evidence and known_channels=={3} and all(c['channel']==3 for c in evidence):
                kind='conversation_channel3'
            elif evidence and known_channels=={2} and all(c['channel']==2 for c in evidence):kind='subtitle_channel2'
            elif evidence:kind='other_or_mixed_channels'
            else:kind='unresolved_consumer'
            explicit=next(iter(observed_styles)) if len(observed_styles)==1 and None not in observed_styles else None
            channels[kind]+=1
            if explicit is not None:styles[explicit]+=1
            result.append(dict(unit=e['unit'],file=file,id=e['id'],record_va=record,
                speaker_metadata=row.get('metadata_before_pointer') if row else None,
                classification=kind,style=explicit,
                style_resolution='explicit_setter_in_same_basic_block' if explicit is not None else 'inherited_or_unresolved',
                evidence=evidence,other_dynamic_consumers_not_excluded=True))
        sources.append(dict(file=file,sha256=catalog.sha(raw)))
    return dict(method='Conservative straight basic-block constants; executes delay-slot assignments; forgets volatile regs across calls; drops style across unrelated calls/branches',
        recipe_sha256=catalog.sha(catalog.RECIPE.read_bytes()),sources=sources,entries=result,calls=calls_out,
        counts=dict(channels),explicit_styles={str(k):v for k,v in styles.items()},
        executable_sha256=elf_sha,window_profiles=window_profiles(elf),
        limitations=['Channel3 is conversation dispatch evidence, not proof of inherited geometry or semantic dialogue',
                     'Explicit styles are proved only for observed direct call paths',
                     'Function-pointer and computed record consumers remain unresolved',
                     'A record can have additional consumers outside the static evidence'],
        translations_changed=False,iso_written=False,runtime_verified=False)


def review_queue(dispatch,pagination):
    """Only observed conversation calls enter review; none authorize reflow."""
    by_unit={r['unit']:r for r in dispatch['entries']}
    selected=[];excluded=Counter()
    for candidate in pagination['candidates']:
        consumer=by_unit[candidate['unit']]
        if consumer['classification']!='conversation_channel3':
            excluded[consumer['classification']]+=1;continue
        selected.append(dict(unit=candidate['unit'],file=candidate['file'],id=candidate['id'],
            flags=candidate['flags'],evidence=consumer['evidence'],
            window_family=None,geometry_verified=False,automatic_reflow_allowed=False,
            next_checks=['semantic dialogue against JP and scene context',
                         'active window family and clipping at this call',
                         'page confirmation, voice and timing']))
    return dict(schema_version=1,scope='Observed channel-3 calls among pagination candidates; review only',
        recipe_sha256=dispatch['recipe_sha256'],counts=dict(conversation_candidates=len(selected),
            excluded=dict(excluded),geometry_confirmed_for_automatic_reflow=0),
        entries=selected,translations_changed=False,iso_written=False,
        executable_sha256=dispatch.get('executable_sha256'),
        overlay_sources=dispatch.get('sources',[]),limitations=dispatch['limitations'])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=ROOT/'analysis/text/mes_window_dispatch.json')
    args=p.parse_args();result=audit();catalog.dump(args.output,result)
    pagination=ROOT/'analysis/text/dialogue_pagination_audit.json'
    if pagination.exists():
        previous=catalog.read(pagination)
        if previous['recipe_sha256']!=result['recipe_sha256']:
            raise ValueError('Pagination audit is stale; regenerate it first')
        catalog.dump(ROOT/'translation/reviews/dialogue_window_queue.json',review_queue(result,previous))
    print(dict(counts=result['counts'],explicit_styles=result['explicit_styles']))


if __name__=='__main__':main()
