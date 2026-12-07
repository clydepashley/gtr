"""Audit the public repository, then stage only allowlisted web files for Pages."""
import hashlib,json,re,shutil,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RUNTIME={'index.html','styles.css','app.js','audio.js','midi.js','score.js','playback-control.js','local-library.js','data/catalog.js','vendor/opensheetmusicdisplay.min.js','vendor/opensheetmusicdisplay.min.js.LICENSE.txt','vendor/OSMD-LICENSE'}
DOCS={'README.md','REPERTOIRE.md','PRIVACY.md','LIBRARY_FORMAT.md','LICENSE','.gitignore','.github/workflows/pages.yml','scripts/build.py','tests/local-library.test.js','tests/audio.test.js'}
def read_assignment(path,prefix,suffix):
    text=path.read_text();assert text.startswith(prefix) and text.endswith(suffix),f'Unexpected format: {path}'
    return json.loads(text[len(prefix):-len(suffix)])
def build():
    manifest=json.loads((ROOT/'repertoire/manifest.json').read_text())
    approved={p['id']:p for p in manifest['pieces']}
    assert approved and all(p['rightsStatus']=='public-domain' and p['rightsEvidence'].startswith('https://www.mutopiaproject.org/') for p in approved.values()),'Unreviewed repertoire'
    catalog=read_assignment(ROOT/'site/data/catalog.js','window.LG_CATALOG=',';\n')
    assert catalog['publicEdition'] is True and {p['id'] for p in catalog['exercises']}==set(approved),'Catalog differs from approved repertoire'
    library=json.loads((ROOT/'repertoire/library.json').read_text())
    canonical={ex['id']:ex for ex in library['exercises']}
    assert len(canonical)==len(library['exercises']) and set(canonical)==set(approved),'Canonical library differs from approved repertoire'
    assert library['chapters']==catalog['chapters'],'Public chapter metadata differs'
    allowed=set(RUNTIME);sources={'manifest.json','library.json'}
    for piece in catalog['exercises']:
        name=f"data/exercises/{piece['id']}.js";assert piece['file']==name and re.fullmatch(r'pd-[a-z0-9-]+',piece['id'])
        allowed.add(name);ex=read_assignment(ROOT/'site'/name,'window.LG_REGISTER(',');\n')
        assert ex['id']==piece['id'] and ex['bookId']=='public-domain' and not ex['sourceImages'] and not ex['systems'],'Unexpected private content'
        assert ex==canonical[piece['id']],'Browser score differs from the public canonical source'
        assert ex['publicSource']['url']==approved[piece['id']]['rightsEvidence'],'Missing edition evidence'
        for filename,evidence in approved[piece['id']]['files'].items():
            path=ROOT/'repertoire'/filename
            assert path.resolve().is_relative_to((ROOT/'repertoire').resolve())
            assert not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest()==evidence['sha256'],f'Source changed: {filename}'
            if path.suffix=='.musicxml':assert path.read_text()==ex['musicXml'],'Notation differs from the approved score'
            sources.add(filename)
    expected=DOCS|{'site/'+name for name in allowed}|{'repertoire/'+name for name in sources}
    for path in ROOT.rglob('*'):
        rel=path.relative_to(ROOT).as_posix()
        if any(part in {'.git','_site','__pycache__'} for part in path.relative_to(ROOT).parts):continue
        assert not path.is_symlink(),f'Symlinks are not allowed: {rel}'
        if path.is_file():assert rel in expected,f'Unexpected file in public repository: {rel}. Remove it before publishing.'
    assert not (ROOT/'site/assets').exists(),'No scan or instrument assets belong in the public build'
    destination=ROOT/'_site'
    if destination.exists():shutil.rmtree(destination)
    destination.mkdir()
    for name in sorted(allowed):
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/'site'/name,target)
    for name in ['REPERTOIRE.md','PRIVACY.md','LICENSE']:shutil.copy2(ROOT/name,destination/name)
    # Source documentation is useful offline and contains only approved files.
    for name in sorted(sources):
        target=destination/'repertoire'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/'repertoire'/name,target)
    html=(destination/'index.html').read_text().replace('href="../REPERTOIRE.md"','href="REPERTOIRE.md"')
    (destination/'index.html').write_text(html);(destination/'.nojekyll').touch()
    print(f'Public audit passed: {len(approved)} scores; {len(list(destination.rglob("*")))} staged paths. No private inputs.')

if __name__=='__main__':
    try:build()
    except (AssertionError,ValueError,KeyError) as error:print(f'PUBLIC BUILD BLOCKED: {error}',file=sys.stderr);sys.exit(1)
