"""Probe audit candidates in the real style5 parser, not their unverified consumers."""
import argparse
import re
import sys
from pathlib import Path
import en_catalog as catalog

ROOT=catalog.ROOT
sys.path.insert(0,str(ROOT/'tests'))
from news_mips import DELTA
from test_wall_report_subtitles import WallReportTests


def parse_pages(helper,text):
    m,ctx,lines=helper.controller(text);pages=[lines]
    while m.read(ctx,1)==3:
        m.hooks[0x880110]=lambda m:m.r.__setitem__(2,1)
        m.r[4]=ctx;m.run(0x194380-DELTA,limit=300000)
        m.hooks[0x880110]=lambda m:m.r.__setitem__(2,0)
        for frame in range(1000):
            m.r[4]=ctx;m.run(0x194380-DELTA,limit=300000)
            if m.read(ctx,1)!=2:break
        pages.append([bytes(m.read(0x850000+r*44+i,1) for i in range(44)).rstrip(b' \0') for r in range(2)])
        if len(pages)>32:raise ValueError('Native sample page cap exceeded')
    if m.read(ctx,1)!=1:raise ValueError('Native sample did not finish')
    shown=' '.join(line.decode('ascii') for page in pages for line in page if line)
    if catalog.normalized(shown)!=catalog.normalized(text):raise ValueError('Native sample lost or altered text')
    return len(pages)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--limit',type=int,default=16)
    args=parser.parse_args()
    audit=catalog.read(ROOT/'analysis/text/dialogue_pagination_audit.json')
    WallReportTests.setUpClass();helper=WallReportTests();samples=[]
    for row in audit['candidates']:
        if row['segment'] not in ('S08','S09'):continue
        if 'fewer_pages_at_42_preserving_PO_LF_if_two_rows' not in row['flags']:continue
        old=row['current_text'];new=row['reflow_42_preserve_PO_LF']['text']
        def expand(text):return re.sub(r'\[PI[LF],\d+\]','X'*20,text)
        old,new=expand(old),expand(new)
        if catalog.COMMANDS.search(old) or any(ord(c)>127 for c in old):continue
        before,after=parse_pages(helper,old),parse_pages(helper,new)
        if not after<before:raise ValueError('Candidate did not reduce native style5 pages')
        samples.append(dict(unit=row['unit'],before=before,after=after,
            text_bytes_preserved=True,PO_paragraphs_preserved=True,
            actual_consumer_geometry_verified=row['geometry_verified']))
        if len(samples)>=args.limit:break
    result=dict(method='Real stock style5 controller; never-confirm until a page ends, one confirm between pages; 20ASCII name components',
        limitation='Confirms parser behavior only. The sampled MES actual dispatch style/geometry and timing remain unverified.',
        input_recipe_sha256=audit['recipe_sha256'],samples=samples,sample_count=len(samples),
        runtime_verified=False,translations_changed=False,iso_written=False)
    catalog.dump(ROOT/'analysis/text/dialogue_native_samples.json',result)
    print(dict(samples=len(samples),pages_before=sum(x['before'] for x in samples),pages_after=sum(x['after'] for x in samples)))


if __name__=='__main__':main()
