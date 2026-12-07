"""Compile reviewed seeds and validated imports into lazy browser data."""
import argparse,hashlib,json,re,sys
from pathlib import Path
from validate import validate
from musicxml import to_musicxml
from tempo_guidance import compile_guidance

def compile_catalog(root):
 root=Path(root);entries=[];ids=set()
 paths=sorted((root/'data/exercises').glob('*.json'))
 guidance=compile_guidance(root,{json.loads(path.read_text())['id'] for path in paths})
 chapter_path=root/'data/chapters.json'
 chapter_data=json.loads(chapter_path.read_text()) if chapter_path.exists() else {}
 chapters=chapter_data.get('chapters',[])
 if len({c['id'] for c in chapters})!=len(chapters):raise ValueError('Duplicate chapter ID')
 for path in paths:
  ex=json.loads(path.read_text());errors=validate(ex)
  if errors:raise ValueError(f'{path.name}: '+ '; '.join(errors))
  if ex['quality']['status']!='reviewed' and not (ex['schemaVersion']==3 and ex['quality']['status']=='validated'):continue
  if ex['id'] in ids:raise ValueError('Duplicate exercise id: '+ex['id'])
  ids.add(ex['id'])
  for system in ex['systems']:
   if not (root/system['image']).is_file():raise ValueError('Missing score asset: '+system['image'])
  xml=ex['musicXml'] if ex['schemaVersion']==3 else to_musicxml(ex);path.with_suffix('.musicxml').write_text(xml)
  js=path.with_suffix('.js');js.write_text('window.LG_REGISTER('+json.dumps({**ex,'musicXml':xml,'tempoGuidance':guidance.get(ex['id'],[])},separators=(',',':'))+');\n')
  entry={k:ex[k] for k in ['id','number','title','subtitle','key','meter','timeSignature','measureCount','bookId']}
  entry.update(displayNumber=ex.get('displayNumber',str(ex['number'])),sortOrder=ex.get('sortOrder',{115:11900,116:11901,117:11902,118:12001,119:12002}.get(ex['number'],ex['number'])),status=ex['quality']['status'],issueCount=len(ex['quality']['issues']))
  book_chapters=[c for c in chapters if c['bookId']==ex['bookId']]
  if book_chapters:
   pages=ex.get('sourcePages') or [chapter_data.get('exercisePages',{}).get(ex['id'])]
   page=pages[0]
   matches=[c for c in book_chapters if page is not None and c['firstPdfPage']<=page<=c['lastPdfPage']]
   if len(matches)!=1:raise ValueError(f'{ex["id"]}: expected one chapter for source page {page}')
   entry['chapterId']=matches[0]['id']
  entry['file']=str(js.relative_to(root))+'?v='+hashlib.sha256(js.read_bytes()).hexdigest()[:10];entries.append(entry)
 entries.sort(key=lambda e:(e['bookId'],e['sortOrder']))
 used_chapters={e.get('chapterId') for e in entries}
 (root/'data/catalog.js').write_text('window.LG_CATALOG='+json.dumps({'schemaVersion':2,'chapters':[c for c in chapters if c['id'] in used_chapters],'exercises':entries},separators=(',',':'))+';\n')
 index=root/'index.html'
 if index.exists():
  html=index.read_text()
  for filename in ['data/catalog.js','audio.js','midi.js','score.js','app.js','playback-control.js','styles.css']:
   asset=root/filename
   if asset.exists():
    version=hashlib.sha256(asset.read_bytes()).hexdigest()[:10]
    html=re.sub(r'((?:src|href)=")'+re.escape(filename)+r'(?:\?v=[^"]*)?"',lambda m:m.group(1)+filename+'?v='+version+'"',html)
  index.write_text(html)
 return len(entries)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',default=str(Path(__file__).resolve().parents[1]));args=p.parse_args()
 try:print(f'Compiled {compile_catalog(args.root)} playable scores.')
 except ValueError as e:print(e,file=sys.stderr);sys.exit(1)
