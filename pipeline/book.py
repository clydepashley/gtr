"""Resumable, model-configurable book ingestion. No API calls without a run command."""
import argparse,base64,hashlib,importlib.util,json,os,shutil,subprocess,sys,time,urllib.request,urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from schema import EXERCISE,DISCOVERY,TRANSCRIPTION
from encoding import derive_playback,ENCODING_VERSION
from validate import validate,check_mask_ink,check_voice_conventions
from prompts import DISCOVER,TRANSCRIBE

def dump(path,value):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(value,indent=2)+'\n');tmp.replace(path)
def read(path):return json.loads(Path(path).read_text())
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()
def image_payload(path):return 'data:image/png;base64,'+base64.b64encode(Path(path).read_bytes()).decode()

def call_model(args,prompt,images,schema):
 """Custom adapter: executable receives a JSON request on stdin, returns JSON on stdout.
 OpenAI adapter: configurable Responses API model; no model-specific business logic.
 """
 request={'model':args.model,'prompt':prompt,'images':[str(p.resolve()) for p in images],'schema':schema}
 if args.adapter:
  result=subprocess.run([args.adapter],input=json.dumps(request),text=True,capture_output=True,check=True)
  return json.loads(result.stdout),{'adapter':args.adapter}
 key=os.environ.get('OPENAI_API_KEY')
 if not key:raise ValueError('Set OPENAI_API_KEY or supply --adapter /path/to/executable.')
 content=[{'type':'input_text','text':prompt}]+[{'type':'input_image','image_url':image_payload(p),'detail':'high'} for p in images]
 body={'model':args.model,'input':[{'role':'user','content':content}],'max_output_tokens':args.max_output_tokens,'text':{'format':{'type':'json_schema','name':'guitar_score','schema':schema,'strict':True}}}
 data=json.dumps(body).encode();request=urllib.request.Request('https://api.openai.com/v1/responses',data=data,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
 for attempt in range(3):
  try:
   with urllib.request.urlopen(request,timeout=240) as response:raw=json.load(response)
   if raw.get('status')!='completed':raise ValueError('Model response incomplete: '+str(raw.get('incomplete_details')))
   text=''.join(c.get('text','') for output in raw.get('output',[]) for c in output.get('content',[]) if c.get('type')=='output_text')
   if not text:raise ValueError('No structured transcription returned (possibly a refusal).')
   return json.loads(text),raw.get('usage',{})
  except urllib.error.HTTPError as error:
   if error.code not in [429,500,502,503,504] or attempt==2:raise ValueError(f'Model request failed with HTTP {error.code}. Check model access and API configuration.') from error
   time.sleep(2**attempt)

def prepare(args):
 try:import pymupdf as fitz
 except ImportError:raise ValueError('Install PDF support: python3 -m pip install -r pipeline/requirements.txt')
 source=Path(args.pdf).resolve();book=Path(args.book);book.mkdir(parents=True,exist_ok=True)
 doc=fitz.open(source);manifest={'schemaVersion':1,'bookId':args.book_id,'sourceName':source.name,'sourceSha256':hashlib.sha256(source.read_bytes()).hexdigest(),'dpi':args.dpi,'pages':[]}
 for i,page in enumerate(doc):
  path=book/'pages'/f'{i+1:04}.png';path.parent.mkdir(exist_ok=True)
  pix=page.get_pixmap(matrix=fitz.Matrix(args.dpi/72,args.dpi/72),alpha=False);pix.save(path)
  manifest['pages'].append({'page':i+1,'file':str(path.relative_to(book)),'width':pix.width,'height':pix.height})
 dump(book/'manifest.json',manifest);print(f'Prepared {len(doc)} pages. No model calls made.')

def discover(args):
 book=Path(args.book);manifest=read(book/'manifest.json');pages=manifest['pages']
 if args.pages:
  wanted={int(x) for x in args.pages.split(',')};pages=[p for p in pages if p['page'] in wanted]
 jobs=[]
 for p in pages:
  signature=digest({'source':manifest['sourceSha256'],'page':p,'model':args.model,'adapter':args.adapter,'prompt':DISCOVER,'schema':DISCOVERY})
  output=book/'discovery'/f"{p['page']:04}.json"
  if output.exists() and read(output).get('signature')==signature and not args.force:continue
  jobs.append((p,output,signature))
 jobs=jobs[:args.limit]
 if args.dry_run:print(json.dumps({'pending_page_calls':len(jobs),'model':args.model,'pages':[p['page'] for p,_,_ in jobs]},indent=2));return
 def run(job):
  p,output,signature=job
  result,usage=call_model(args,DISCOVER+f"\nPage {p['page']}; dimensions {p['width']} x {p['height']} pixels.",[book/p['file']],DISCOVERY)
  for segment in result['segments']:
   x,y,w,h=segment['crop']
   if not(isinstance(segment['number'],int) and segment['number']>0 and x>=0 and y>=0 and w>0 and h>0 and x+w<=p['width'] and y+h<=p['height']):raise ValueError(f"Invalid discovery geometry on page {p['page']}")
  dump(output,{'signature':signature,'page':p,'model':args.model,'usage':usage,'result':result});return p['page']
 with ThreadPoolExecutor(max_workers=args.workers) as pool:
  for page in pool.map(run,jobs):print(f'Discovered page {page}',flush=True)

def make_jobs(args):
 from PIL import Image
 book=Path(args.book);manifest=read(book/'manifest.json');groups={}
 for path in sorted((book/'discovery').glob('*.json')):
  row=read(path);page=row['page']
  for segment in row['result']['segments']:groups.setdefault(segment['number'],[]).append({'page':page,**segment})
 for number,segments in groups.items():
  job={'id':f"{manifest['bookId']}-{number}",'number':number,'bookId':manifest['bookId'],'segments':[]}
  for i,segment in enumerate(segments):
   page=segment['page'];x,y,w,h=segment['crop'];crop_path=book/'crops'/f'{number}-{i+1}.png';crop_path.parent.mkdir(exist_ok=True)
   Image.open(book/page['file']).crop((int(x),int(y),int(x+w),int(y+h))).save(crop_path)
   job['segments'].append({'page':page['page'],'sourceImage':page['file'],'image':f"assets/{manifest['bookId']}/page-{page['page']:04}.png",'imageWidth':page['width'],'imageHeight':page['height'],'crop':segment['crop'],'cropFile':str(crop_path.relative_to(book)),'discoveryConfidence':segment['confidence'],'issues':segment['issues']})
  dump(book/'jobs'/f'{number}.json',job)
 print(f'Created {len(groups)} exercise jobs. Continuations joined by exercise number.')

def transcribe(args):
 book=Path(args.book);paths=sorted((book/'jobs').glob('*.json'),key=lambda p:int(p.stem));jobs=[]
 if args.exercise:paths=[p for p in paths if p.stem==str(args.exercise)]
 for path in paths:
  job=read(path);signature=digest({'job':job,'images':[hashlib.sha256((book/s['cropFile']).read_bytes()).hexdigest() for s in job['segments']],'model':args.model,'adapter':args.adapter,'prompt':TRANSCRIBE,'schema':TRANSCRIPTION,'encodingVersion':ENCODING_VERSION});output=book/'results'/path.name
  if output.exists() and read(output).get('signature')==signature and not args.force:continue
  jobs.append((job,signature,output))
 jobs=jobs[:args.limit]
 if args.dry_run:print(json.dumps({'pending_exercise_calls':len(jobs),'model':args.model,'exercises':[j['number'] for j,_,_ in jobs]},indent=2));return
 def run(item):
  job,signature,output=item;images=[book/s['cropFile'] for s in job['segments']]
  raw,usage=call_model(args,TRANSCRIBE+'\nJOB METADATA:\n'+json.dumps(job),images,TRANSCRIPTION)
  dump(book/'raw'/f"{job['number']}.json",{'signature':signature,'model':args.model,'usage':usage,'transcription':raw})
  result=derive_playback(raw)
  result['quality']['status']='unreviewed';errors=validate(result)
  if result['id']!=job['id'] or result['number']!=job['number'] or result['bookId']!=job['bookId']:errors.append('Model changed exercise identity')
  source_images={s['image'] for s in job['segments']}
  if any(s['image'] not in source_images for s in result['systems']):errors.append('Unexpected source image')
  discovery_issues=[issue for s in job['segments'] for issue in s['issues']]
  flags=errors+check_voice_conventions(result)+result['quality']['issues']+discovery_issues
  if not errors:
   lookup={s['image']:book/s['sourceImage'] for s in job['segments']}
   flags+=check_mask_ink(result,lambda image:lookup[image])
  if result['quality']['confidence']<args.confidence:flags.append('Transcription confidence below threshold')
  if any(s['discoveryConfidence']<args.confidence for s in job['segments']):flags.append('Page discovery confidence below threshold')
  dump(output,{'signature':signature,'model':args.model,'usage':usage,'encodingVersion':ENCODING_VERSION,'confidenceThreshold':args.confidence,'validationErrors':errors,'reviewFlags':flags,'exercise':result});return job['number'],len(flags)
 with ThreadPoolExecutor(max_workers=args.workers) as pool:
  for number,flags in pool.map(run,jobs):print(f'Exercise {number}: saved, {flags} review flags',flush=True)

def review_report(args):
 rows=[]
 for path in sorted((Path(args.book)/'results').glob('*.json')):
  result=read(path);rows.append({'exercise':result['exercise']['number'],'model':result['model'],'status':result['exercise']['quality']['status'],'confidence':result['exercise']['quality']['confidence'],'flags':result['reviewFlags'],'usage':result['usage']})
 print(json.dumps(rows,indent=2))

def approve(args):
 path=Path(args.book)/'results'/f'{args.exercise}.json';row=read(path);errors=validate(row['exercise'])+row['validationErrors']
 if errors:raise ValueError('Fix validation errors in the result and revalidate before approval: '+'; '.join(errors))
 row['exercise']['quality']['status']='reviewed';row['exercise']['quality']['provenance']+=' | Human review: '+args.note
 row['reviewFlags']=[];dump(path,row);print('Marked reviewed after your score check.')

def revalidate(args):
 path=Path(args.book)/'results'/f'{args.exercise}.json';row=read(path)
 row['exercise']=derive_playback(row['exercise']);row['exercise']['quality']['status']='unreviewed'
 row['encodingVersion']=ENCODING_VERSION;row['validationErrors']=validate(row['exercise'])
 row['reviewFlags']=row['validationErrors']+check_voice_conventions(row['exercise'])+row['exercise']['quality']['issues']
 if row['exercise']['quality']['confidence']<row.get('confidenceThreshold',.95):row['reviewFlags'].append('Transcription confidence below threshold')
 dump(path,row);print(json.dumps(row['reviewFlags'],indent=2))

def publish(args):
 from compile import compile_catalog
 book=Path(args.book);root=Path(args.app).resolve();manifest=read(book/'manifest.json');count=0
 for path in (book/'results').glob('*.json'):
  row=read(path);ex=row['exercise']
  if ex['quality']['status']!='reviewed':continue
  errors=validate(ex)
  if errors:raise ValueError(str(errors))
  job=read(book/'jobs'/path.name)
  for s in job['segments']:
   target=root/s['image'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(book/s['sourceImage'],target)
  target=root/'data/exercises'/f"{ex['id']}.json"
  # Replace the same exercise identity, not a second catalog entry.
  for existing in (root/'data/exercises').glob('*.json'):
   if read(existing).get('id')==ex['id']:target=existing;break
  dump(target,ex);count+=1
 print(f'Published {count} reviewed exercises locally; catalog now has {compile_catalog(root)}.')

def evaluate(args):
 from collections import Counter
 golden={read(p)['number']:read(p) for p in Path(args.golden).glob('*.json')};rows=[]
 for path in Path(args.candidate).glob('*.json'):
  raw=read(path);candidate=raw.get('exercise',raw);number=candidate.get('number')
  if number not in golden:continue
  row={'exercise':number,'validationErrors':validate(candidate),'voiceConventionFlags':check_voice_conventions(candidate),'tracks':{}}
  for name in ['melody','bass']:
   def events(ex):return Counter((round(e['beat'],5),round(e['duration'],5),e['pitch'],e['voice']) for e in ex['tracks'][name])
   actual,expected=events(candidate),events(golden[number]);matched=sum((actual&expected).values());total=sum(expected.values());extra=sum((actual-expected).values())
   row['tracks'][name]={'expected':total,'matched':matched,'missing':total-matched,'extra':extra,'exactNoteRecall':matched/total if total else 1}
  def notation_items(ex,kind):
   items=[]
   if kind in ['writtenPitches','fingerings']:
    field='writtenPitch' if kind=='writtenPitches' else 'fingering'
    for track,notes in ex['tracks'].items():
     for note in notes:
      value=note.get(field)
      if value is not None:items.append((track,note['voice'],round(note['beat'],5),json.dumps(value,sort_keys=True)))
   else:
    for span in ex.get('notation',{}).get(kind,[]):
     try:
      notes=ex['tracks'][span['track']];a=notes[span['startEvent']];b=notes[span['endEvent']]
      items.append((span['track'],a['voice'],round(a['beat'],5),round(b['beat'],5),span.get('placement')))
     except (KeyError,IndexError,TypeError):items.append(('invalid span',json.dumps(span,sort_keys=True)))
   return Counter(items)
  row['notation']={}
  for kind in ['writtenPitches','fingerings','slurs','beams']:
   actual,expected=notation_items(candidate,kind),notation_items(golden[number],kind)
   row['notation'][kind]={'expected':sum(expected.values()),'matched':sum((actual&expected).values()),'missing':sum((expected-actual).values()),'extra':sum((actual-expected).values())}
  row['arrangementMatches']=candidate.get('arrangement')==golden[number]['arrangement']
  row['metadata']={key:{'expected':golden[number][key],'actual':candidate.get(key),'matches':candidate.get(key)==golden[number][key]} for key in ['key','meter','timeSignature','measureCount','pickupBeats']}
  from musicxml import FIFTHS
  row['keySignatureMatches']=FIFTHS.get(candidate.get('key'))==FIFTHS.get(golden[number]['key'])
  rows.append(row)
 print(json.dumps(rows,indent=2))

def main():
 parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
 p=sub.add_parser('prepare');p.add_argument('pdf');p.add_argument('--book',required=True);p.add_argument('--book-id',default='guitar-studies');p.add_argument('--dpi',type=int,default=160);p.set_defaults(fn=prepare)
 for command,fn in [('discover',discover),('transcribe',transcribe)]:
  p=sub.add_parser(command);p.add_argument('--book',required=True);p.add_argument('--model',required=True);p.add_argument('--adapter');p.add_argument('--limit',type=int,default=10);p.add_argument('--workers',type=int,choices=range(1,5),default=1);p.add_argument('--max-output-tokens',type=int,default=16000);p.add_argument('--force',action='store_true');p.add_argument('--dry-run',action='store_true');p.add_argument('--confidence',type=float,default=.95);p.add_argument('--pages');p.add_argument('--exercise',type=int);p.set_defaults(fn=fn)
 for command,fn in [('make-jobs',make_jobs),('report',review_report)]:p=sub.add_parser(command);p.add_argument('--book',required=True);p.set_defaults(fn=fn)
 for command,fn in [('approve',approve),('revalidate',revalidate)]:
  p=sub.add_parser(command);p.add_argument('--book',required=True);p.add_argument('--exercise',type=int,required=True);p.set_defaults(fn=fn)
  if command=='approve':p.add_argument('--note',required=True)
 p=sub.add_parser('publish');p.add_argument('--book',required=True);p.add_argument('--app',default=str(Path(__file__).resolve().parents[1]));p.set_defaults(fn=publish)
 p=sub.add_parser('evaluate');p.add_argument('--golden',default=str(Path(__file__).resolve().parents[1]/'data/exercises'));p.add_argument('--candidate',required=True);p.set_defaults(fn=evaluate)
 args=parser.parse_args()
 try:args.fn(args)
 except (ValueError,OSError,KeyError,subprocess.CalledProcessError) as error:print(str(error),file=sys.stderr);return 1
 return 0
if __name__=='__main__':sys.exit(main())
