"""Export compiled personal scores as inert JSON. Never called by public CI."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def export():
    catalog=json.loads((ROOT/'data/catalog.js').read_text().split('=',1)[1].rstrip(';\n'))
    exercises=[]
    for meta in catalog['exercises']:
        path=ROOT/meta['file'].split('?')[0]
        if not path.resolve().is_relative_to((ROOT/'data/exercises').resolve()):raise ValueError('Unsafe compiled score path')
        raw=path.read_text();assert raw.startswith('window.LG_REGISTER(') and raw.endswith(');\n')
        ex=json.loads(raw[len('window.LG_REGISTER('):-3]);ex['chapterId']=meta.get('chapterId');ex['displayNumber']=meta.get('displayNumber','♪')
        if not ex.get('sourcePages'):
            ex['sourcePages']={115:[119],116:[119],117:[119,120],118:[120],119:[120]}.get(ex['number'],[])
        # Not needed for engraved practice, and avoids missing-image requests.
        ex['systems']=[];ex['sourceImages']=[]
        for entry in ex.get('tempoGuidance',[]):
            for source in entry.get('sources',[]):source.pop('image',None)
        exercises.append(ex)
    pack={'format':'learning-guitar-library','version':1,'id':'noad-book-one','title':'Noad · Book I (private)','chapters':catalog['chapters'],'exercises':exercises}
    target=ROOT/'private-libraries/Noad-Book-I.learningguitar.json';target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(pack,ensure_ascii=False,separators=(',',':')))
    print(f'Exported {len(exercises)} scores to {target} ({target.stat().st_size/1000000:.1f} MB). Keep this file private.')

if __name__=='__main__':export()
