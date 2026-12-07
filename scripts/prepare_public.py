"""Create an isolated, upload-ready repository from explicit public inputs only."""
import hashlib,json,re,shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'public-site'
RUNTIME=['index.html','styles.css','app.js','audio.js','midi.js','score.js','playback-control.js','local-library.js']
VENDOR=['opensheetmusicdisplay.min.js','opensheetmusicdisplay.min.js.LICENSE.txt','OSMD-LICENSE']

def prepare():
    site=DEST/'site';site.mkdir(parents=True,exist_ok=True)
    for name in RUNTIME:shutil.copy2(ROOT/name,site/name)
    (site/'vendor').mkdir(exist_ok=True)
    for name in VENDOR:shutil.copy2(ROOT/'vendor'/name,site/'vendor'/name)
    html=(site/'index.html').read_text()
    html=html.replace('<script src="assets/soundbank.js"></script>','')
    html=re.sub(r'<a href="assets/exercises-without-fingerings.pdf"[^>]*>.*?</a>','<a href="../REPERTOIRE.md" target="_blank" rel="noopener">Public-domain score sources</a>',html)
    # This policy also prevents imported score content from making network calls.
    html=html.replace('<meta name="theme-color"', '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; script-src \'self\'; style-src \'self\' \'unsafe-inline\'; img-src \'self\' data: blob:; font-src \'self\' data:; connect-src \'none\'; object-src \'none\'; base-uri \'none\'; form-action \'none\'">\n<meta name="referrer" content="no-referrer">\n<meta name="theme-color"')
    html=html.replace('Works offline. Your settings stay here.','No account. No uploads. Your settings stay here.')
    html=html.replace('>Book tempo</h3>','>Score tempo</h3>')
    (site/'index.html').write_text(html)
    data=json.loads((ROOT/'public-repertoire/library.json').read_text())
    entries=[];(site/'data/exercises').mkdir(parents=True,exist_ok=True)
    for ex in data['exercises']:
        filename=f"data/exercises/{ex['id']}.js"
        (site/filename).write_text('window.LG_REGISTER('+json.dumps(ex,ensure_ascii=False,separators=(',',':'))+');\n')
        entry={k:ex[k] for k in ['id','title','subtitle','number','displayNumber','key','meter','timeSignature','measureCount','bookId','chapterId']}
        entry['file']=filename;entries.append(entry)
    (site/'data/catalog.js').write_text('window.LG_CATALOG='+json.dumps({'publicEdition':True,'chapters':data['chapters'],'exercises':entries},ensure_ascii=False,separators=(',',':'))+';\n')
    for source in (ROOT/'public-template').rglob('*'):
        if source.is_file():
            target=DEST/source.relative_to(ROOT/'public-template');target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    (DEST/'repertoire').mkdir(exist_ok=True)
    for source in (ROOT/'public-repertoire').rglob('*'):
        if source.is_file():
            target=DEST/'repertoire'/source.relative_to(ROOT/'public-repertoire');target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    # Version local scripts so updates do not mix old and new browser code.
    html=(site/'index.html').read_text()
    for name in RUNTIME[1:]+['data/catalog.js']:
        version=hashlib.sha256((site/name).read_bytes()).hexdigest()[:10]
        html=re.sub(r'((?:src|href)=")'+re.escape(name)+r'(?:\?v=[^"]*)?"',lambda m:m.group(1)+name+'?v='+version+'"',html)
    (site/'index.html').write_text(html)
    print(f'Prepared {DEST} with {len(entries)} public scores. Private inputs were not read.')

if __name__=='__main__':prepare()
