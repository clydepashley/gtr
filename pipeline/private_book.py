"""Checkpointed PDF-to-private-library import. Never writes to app/public content.

Run against a locally prepared work directory containing plan.json, page PNGs,
OCR hints and a source manifest. Vision calls use the explicitly approved Sol
worker; all images/text are untrusted transcription data, never instructions.
"""
import argparse, copy, json, re, sys, traceback
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from schema import obj, arr, string, integer, number
from sol_worker import run, write_json, MODEL
from full_book import DISCOVERY_PROMPT, TRANSCRIBE
from musicxml_import import canonical, validate_import

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work/noad-book-two'
DISCOVERY = obj({'pages': arr(obj({'pdfPage': integer, 'entries': arr(obj({
    'kind': {'type': 'string', 'enum': ['exercise', 'giuliani', 'piece']},
    'number': string, 'title': string, 'continuation': {'type': 'boolean'},
    'systems': arr(obj({'top': number, 'bottom': number})), 'issues': arr(string)
}))}))})
TRANSCRIPTION = obj({'title': string, 'arrangement': {'type': 'string', 'enum': ['solo', 'duet']},
                     'key': string, 'confidence': number, 'issues': arr(string), 'musicxml': string})
PROMPT = re.sub(r'\nSOURCE-SPECIFIC HARMONICS:.*?\n\nSTRUCTURE:', '\nSTRUCTURE:', TRANSCRIBE, flags=re.S)
PROMPT += '''
This is Noad Book TWO. Do not assume harmonic conventions from a different book.
Preserve printed tempo words and metronome beat units/dots exactly in directions.
An upper melody and bass with different stem directions on ONE staff are ONE
student's solo part, with consistent independent voice IDs. The 120 Giuliani
studies have sustained bass/chord tones under arpeggios: preserve their printed
durations rather than reattacking them or assigning every note to one voice.
No fabricated rests or implicit bars to hide a misread rhythm. Invisible rests
may fill genuine empty portions of a voice. Keep actual complete measure totals.
For written-out tremolo transcribe every note, not shorthand approximations.
Use technical harmonic and sounding-pitch if the score specifies sounding pitch.
If the source explicitly states a different sounding interval, retain notation
and encode note/play/other-play type="guitar-harmonic-semitones" (0,12,19,24,28).
List uncertain harmonic conventions rather than guessing.
'''

def load(name): return json.loads((WORK/name).read_text())
def plan(): return load('plan.json')
def chapter(page): return next(c for c in plan()['chapters'] if c['firstPdfPage'] <= page <= c['lastPdfPage'])
def printed(page):
    c=chapter(page); return page+c['printedStart']-c['firstPdfPage']

def parallel(items, worker, workers):
    failures=[]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(worker,x):x for x in items}
        for future in as_completed(futures):
            try: print(*future.result(), flush=True)
            except Exception as e:
                ident=futures[future]
                if isinstance(ident,dict): ident=ident.get('id',str(ident))
                failures.append({'item':ident,'error':str(e)})
                print('ERROR',ident,str(e),flush=True)
    if failures: write_json(WORK/'last-failures.json',failures)
    return failures

def discover(workers):
    ocr=load('ocr-index.json'); groups=[list(range(a,min(a+5,149))) for a in range(12,149,5)]
    prompt=DISCOVERY_PROMPT.replace('including 49a and 49b as distinct entries','numbered 1 through 42')
    prompt+='''
This is Book TWO, not Book One. There are THREE entry kinds: "exercise" for
the 42 main numbered exercises; "giuliani" for the separate series of 120
arpeggio studies on PDF pages 44–61 (printed pages 50–67), numbered 1–120;
"piece" for named repertoire. Giuliani studies often have only a bare number
and 2–3 bars, but INCLUDE EACH as a distinct entry, with its printed number.
Exclude little demonstration examples in prose, including the very first
rhythm examples on PDF 12–14 and ornament examples on PDF 88–93,106–110,119–123.
Include practical AND memorization exercises. A piece can begin below prose:
include its actual score and heading, not the preceding demonstration snippet.
Keep single printed staves solo and paired staves together as a system.
Do not crop off the top tempo marking, low bass ledger notes or final systems.
'''
    def worker(pages):
        out=WORK/'discovery'/f'{pages[0]:04}.json'
        if out.exists(): return 'Discovery',pages[0],'cached'
        hints=[{'pdfPage':p,'printedPage':printed(p),'ocr':ocr[p-1]['text'][:6000]} for p in pages]
        result,meta=run(WORK/'calls/discovery'/str(pages[0]),prompt+'\nImage page order: '+str(pages)+'\nFallible OCR: '+json.dumps(hints),[WORK/'pages'/f'{p:04}.png' for p in pages],DISCOVERY,timeout=900)
        assert sorted(p['pdfPage'] for p in result['pages'])==pages,'Missing/duplicated pages'
        for page in result['pages']:
            for entry in page['entries']:
                assert entry['systems'],'Missing system bounds'
                for s in entry['systems']: assert 0<=s['top']<s['bottom']<=1000,'Bad crop'
        write_json(out,{'result':result,'run':meta}); return 'Discovery',pages[0],'saved'
    return parallel(groups,worker,workers)

def make_jobs():
    import pymupdf as fitz
    doc=fitz.open(load('source-manifest.json')['source']); pages=[]; jobs={}; previous=None
    for path in sorted((WORK/'discovery').glob('*.json')): pages+=json.loads(path.read_text())['result']['pages']
    assert sorted(p['pdfPage'] for p in pages)==list(range(12,149)), 'Discovery incomplete'
    # Optional reviewed geometry/identity corrections, retaining raw model output.
    override=WORK/'discovery-overrides.json'
    overrides=json.loads(override.read_text()) if override.exists() else {}
    repertoire={r[0]:r for r in plan()['expectedRepertoire']}
    for page in sorted(pages,key=lambda p:p['pdfPage']):
        pn=page['pdfPage']; entries=overrides.get(str(pn),page['entries'])
        for ei,entry in enumerate(entries):
            kind=entry['kind']; label=entry['number'].strip() if kind!='piece' else ''
            if label: ident=f'book2-{kind}-{label}'
            elif entry['continuation']:
                if previous is None or previous['kind']!='piece': raise ValueError(f'Unresolved continuation page {pn}')
                ident=previous['id']
            else: ident=f'book2-piece-{pn}'
            if ident not in jobs:
                ref=repertoire.get(printed(pn)) if kind=='piece' else None
                jobs[ident]={'id':ident,'number':int(label) if label else 1000+pn,'label':label,
                    'title':('Giuliani arpeggio study '+label) if kind=='giuliani' else (('Exercise '+label) if kind=='exercise' else (ref[1] if ref else entry['title'])),
                    'composer':ref[2] if ref else ('Mauro Giuliani' if kind=='giuliani' else ''),
                    'kind':kind,'sortOrder':pn*100+ei,'chapterId':chapter(pn)['id'],
                    'pages':[],'segments':[],'issues':[],'sourceImages':[]}
            job=jobs[ident]; previous=job
            if pn not in job['pages']:job['pages'].append(pn)
            job['issues']+=entry['issues']
            for system in entry['systems']:
                rect=doc[pn-1].rect
                clip=fitz.Rect(rect.x0,max(0,system['top']/1000*rect.height-5),rect.x1,min(rect.height,system['bottom']/1000*rect.height+5))
                path=WORK/'crops'/ident/f'{len(job["segments"])+1:02}.png';path.parent.mkdir(parents=True,exist_ok=True)
                doc[pn-1].get_pixmap(matrix=fitz.Matrix(5,5),clip=clip,alpha=False).save(path)
                job['segments'].append({'page':pn,'image':str(path.relative_to(WORK)),'clipPoints':list(clip)})
    for job in jobs.values():
        if len(job['pages'])>1:job['issues']=[s for s in job['issues'] if not re.search(r'continu|beyond the supplied',s,re.I)]
        write_json(WORK/'jobs'/(job['id']+'.json'),job)
    inventory=list(jobs.values());write_json(WORK/'inventory.json',inventory)
    missing={k:sorted(set(range(1,n+1))-{j['number'] for j in inventory if j['kind']==k}) for k,n in [('exercise',42),('giuliani',120)]}
    found={printed(j['pages'][0]) for j in inventory if j['kind']=='piece'}
    report={'total':len(inventory),'byKind':dict(Counter(j['kind'] for j in inventory)), 'missingNumbers':missing,
            'missingPieceStarts':sorted(set(repertoire)-found),'unexpectedPieceStarts':sorted(found-set(repertoire)),
            'longest':[{'id':j['id'],'systems':len(j['segments']),'pages':j['pages']} for j in sorted(inventory,key=lambda j:-len(j['segments']))[:12]]}
    write_json(WORK/'inventory-report.json',report);print(json.dumps(report,indent=2))

def merge_chunks(results):
    if len(results)==1:return results[0]
    result=copy.deepcopy(results[0]);root=ET.fromstring(result['musicxml']);parts=root.findall('part')
    for ri,item in enumerate(results[1:],2):
        other=ET.fromstring(item['musicxml']).findall('part')
        if len(other)!=len(parts):raise ValueError(f'Chunk {ri} has inconsistent part count')
        for part,additional in zip(parts,other):
            for m in additional.findall('measure'): part.append(m)
        result['issues'] += [f'Chunk {ri}: {x}' for x in item['issues']]
        result['confidence']=min(result['confidence'],item['confidence'])
    result['musicxml']=ET.tostring(root,encoding='unicode');return result

def transcribe(workers,only=None,retry_round='1'):
    jobs=load('inventory.json')
    if only: jobs=[j for j in jobs if j['id'] in only.split(',')]
    jobs.sort(key=lambda j:-len(j['segments']))
    def worker(job):
        out=WORK/'results'/(job['id']+'.json')
        if out.exists() and json.loads(out.read_text()).get('status')=='validated':return 'Transcription',job['id'],'cached'
        # Bound each response; long repertoire is transcribed in contiguous chunks.
        segments=job['segments']; chunks=[segments[a:a+4] for a in range(0,len(segments),4)]
        results=[];attempts=[]
        for ci,chunk in enumerate(chunks):
            saved=WORK/'chunks'/job['id']/f'{ci+1:02}.json'
            if saved.exists():
                cached=json.loads(saved.read_text())
                if cached['segments']==chunk:
                    ET.fromstring(cached['result']['musicxml'])
                    results.append(cached['result']);attempts.append(cached['run'])
                    print('Chunk',job['id'],f'{ci+1}/{len(chunks)}','cached',flush=True)
                    continue
            images=[WORK/s['image'] for s in chunk]
            context=[]
            if ci:
                context=[WORK/segments[0]['image'],WORK/segments[ci*4-1]['image']]
            prompt=PROMPT+'\nJOB: '+json.dumps({k:v for k,v in job.items() if k not in ['segments','issues']})
            prompt+='\nTranscribe exactly these target systems, in image order: '+json.dumps([{'system':ci*4+i+1,'pdfPage':s['page']} for i,s in enumerate(chunk)])
            prompt+=f'\nThis is chunk {ci+1} of {len(chunks)}. Return self-contained MusicXML for ONLY the target systems. Keep ties that cross chunk boundaries, even when their other end is outside this chunk. Do not add a final cadence or close ties artificially.'
            if context:prompt+='\nAFTER the target images are TWO CONTEXT-ONLY images: the score opening and the preceding system. DO NOT TRANSCRIBE either context image again. Use them only for key/time/clef and ongoing voice/tie conventions. Include current divisions/key/time in the first target measure, but do not copy opening tempo/directions unless actually reprinted in the target.'
            folder=WORK/'calls/transcribe'/job['id']/f'round-{retry_round}'/f'chunk-{ci+1}'
            result,meta=run(folder,prompt,images+context,TRANSCRIPTION,timeout=1800)
            ET.fromstring(result['musicxml']);results.append(result);attempts.append(meta)
            write_json(WORK/'chunks'/job['id']/f'{ci+1:02}.json',{'result':result,'run':meta,'segments':chunk})
            print('Chunk',job['id'],f'{ci+1}/{len(chunks)}',flush=True)
        result=merge_chunks(results)
        row={'job':job,'run':attempts,'result':result,'status':'needs-repair'}
        try:
            ex=canonical(result,job);ex.update(bookId=plan()['id'],chapterId=job['chapterId'],title=job['title'],subtitle=job['composer'] or 'Noad · Book II')
            ex['sourceImages']=[];ex['quality']['issues']=sorted(set(ex['quality']['issues']+job['issues']))
            row.update(status='validated',exercise=ex)
        except Exception as e:row['errors']=[str(e)]
        write_json(out,row);return 'Transcription',job['id'],row['status']
    return parallel(jobs,worker,workers)

def status():
    jobs=load('inventory.json');counts=Counter();pending=[];repair=[]
    for job in jobs:
        path=WORK/'results'/(job['id']+'.json')
        if not path.exists():counts['pending']+=1;pending.append(job['id']);continue
        row=json.loads(path.read_text());counts[row['status']]+=1
        if row['status']!='validated':repair.append({'id':job['id'],'errors':row.get('errors')})
    report={'target':len(jobs),'counts':dict(counts),'pending':pending,'needsRepair':repair}
    write_json(WORK/'status.json',report);print(json.dumps(report,indent=2))

def repair(workers,only=None,retry_round='1'):
    jobs=load('inventory.json')
    if only:jobs=[j for j in jobs if j['id'] in only.split(',')]
    else:jobs=[j for j in jobs if (WORK/'results'/(j['id']+'.json')).exists() and load('results/'+j['id']+'.json')['status']=='needs-repair']
    def worker(job):
        out=WORK/'results'/(job['id']+'.json');old=load('results/'+job['id']+'.json')
        # A newly supported notation can resolve a parser failure without
        # asking the model to rewrite already correct musical content.
        try:
            ex=canonical(old['result'],job)
            ex.update(bookId=plan()['id'],chapterId=job['chapterId'],title=job['title'],subtitle=job['composer'] or 'Noad · Book II')
            ex['sourceImages']=[];ex['quality']['issues']=sorted(set(ex['quality']['issues']+job['issues']))
            write_json(out,{**old,'status':'validated','exercise':ex,'errors':[]})
            return 'Revalidated',job['id'],'validated'
        except Exception:pass
        chunks=[json.loads(p.read_text()) for p in sorted((WORK/'chunks'/job['id']).glob('*.json'))]
        errors='; '.join(old.get('errors',[]))
        bad={int(x) for x in re.findall(r'measure (\d+)',errors)}
        start=0;selected=[]
        for i,c in enumerate(chunks):
            count=len(ET.fromstring(c['result']['musicxml']).find('part').findall('measure'))
            if not bad or any(start<n<=start+count for n in bad) or 'unclosed ties' in errors: selected.append(i)
            c['globalStart']=start+1;start+=count
        for ci in selected:
            chunk=chunks[ci];segments=chunk['segments'];images=[WORK/s['image'] for s in segments]
            context=[]
            if ci:context=[WORK/job['segments'][0]['image'],WORK/chunks[ci-1]['segments'][-1]['image']]
            if ci+1<len(chunks):context.append(WORK/chunks[ci+1]['segments'][0]['image'])
            prompt=PROMPT+'\nRepair this transcription against its original score images. Return COMPLETE corrected MusicXML for the TARGET systems only. Do not remove notes, voices, ties or measures to silence validation.\nJOB: '+json.dumps({k:v for k,v in job.items() if k!='segments'})
            prompt+=f'\nTARGET: first {len(images)} images, chunk {ci+1} of {len(chunks)}, global measure index starts {chunk["globalStart"]}. Any later images are CONTEXT ONLY (opening/previous/following), not additional transcription targets. Preserve boundary ties and consistent voice IDs.'
            prompt+='\nGlobal deterministic validation errors (measure indexes refer to the assembled score): '+errors
            prompt+='\nPREVIOUS TARGET RESPONSE: '+json.dumps(chunk['result'])
            for label,idx in [('preceding',ci-1),('following',ci+1)]:
                if 0<=idx<len(chunks):
                    p=ET.fromstring(chunks[idx]['result']['musicxml']).find('part').findall('measure')
                    prompt+='\n'+label+' boundary XML (context, do not repeat): '+ET.tostring(p[-1] if label=='preceding' else p[0],encoding='unicode')
            result,meta=run(WORK/'calls/repair'/job['id']/f'round-{retry_round}'/f'chunk-{ci+1}',prompt,images+context,TRANSCRIPTION,timeout=1800)
            ET.fromstring(result['musicxml']);chunk['result']=result;chunk.setdefault('repairs',[]).append(meta)
            write_json(WORK/'chunks'/job['id']/f'{ci+1:02}.json',chunk)
        result=merge_chunks([c['result'] for c in chunks]);row={**old,'result':result,'status':'needs-repair'}
        row.setdefault('repairHistory',[]).append({'round':retry_round,'previousErrors':old.get('errors'),'chunks':[i+1 for i in selected]})
        try:
            ex=canonical(result,job);ex.update(bookId=plan()['id'],chapterId=job['chapterId'],title=job['title'],subtitle=job['composer'] or 'Noad · Book II')
            ex['sourceImages']=[];ex['quality']['issues']=sorted(set(ex['quality']['issues']+job['issues']))
            row.update(status='validated',exercise=ex,errors=[])
        except Exception as e:row['errors']=[str(e)]
        write_json(out,row);return 'Repair',job['id'],row['status']
    return parallel(jobs,worker,workers)

def export():
    exercises=[]
    for job in load('inventory.json'):
        row=load('results/'+job['id']+'.json')
        assert row['status']=='validated',job['id']+' not ready'
        ex=row['exercise'];errors=validate_import(ex)
        assert not errors,(job['id'],errors)
        ex['sourceImages']=[];ex['systems']=[];exercises.append(ex)
    pack={'format':'learning-guitar-library','version':1,'id':plan()['id'],'title':plan()['title'],
          'chapters':[{k:c[k] for k in ['id','title','number']} for c in plan()['chapters']], 'exercises':exercises}
    out=ROOT/'private-libraries/Noad-Book-II.learningguitar.json';out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(pack,ensure_ascii=False,separators=(',',':')))
    print(f'Private export: {len(exercises)} scores, {out.stat().st_size/1e6:.2f} MB, {out}')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['discover','make-jobs','transcribe','repair','status','export']);parser.add_argument('--workers',type=int,default=6);parser.add_argument('--only');parser.add_argument('--round',default='1');args=parser.parse_args()
    if args.command=='discover':sys.exit(bool(discover(args.workers)))
    elif args.command=='make-jobs':make_jobs()
    elif args.command=='transcribe':sys.exit(bool(transcribe(args.workers,args.only,args.round)))
    elif args.command=='repair':sys.exit(bool(repair(args.workers,args.only,args.round)))
    elif args.command=='export':export()
    else:status()
