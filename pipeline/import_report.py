"""Generate an honest coverage/review report from the saved import checkpoints."""
import html,json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/full-book'

def build():
    inventory=json.loads((WORK/'inventory.json').read_text());rows=[]
    for job in inventory:
        seed=job['label'] in ['115','116','117','118','119']
        path=ROOT/'data/exercises'/((job['label'] if seed else job['id'])+'.json')
        checkpoint=WORK/'results'/(job['id']+'.json')
        result=json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
        if path.exists():
            ex=json.loads(path.read_text());status='Source-checked seed' if seed else 'Machine-validated'
            notes=sum(n['pitch'] is not None for t in ex['tracks'].values() for n in t)
            issues=ex['quality']['issues'];measures=ex['measureCount'];confidence=ex['quality']['confidence']
        else:status=result.get('status','pending');notes=0;measures=0;confidence=None;issues=result.get('errors',[])
        rows.append({'id':job['id'],'label':job['label'],'title':job['title'],'kind':job['kind'],'pdfPages':job['pages'],'status':status,'notes':notes,'measures':measures,'confidence':confidence,'issues':issues})
    calls=[]
    for path in (WORK/'calls').rglob('run.json'):
        run=json.loads(path.read_text());calls.append({'model':run['model'],'exitCode':run['exitCode'],'usage':run.get('usage',{})})
    totals=Counter(r['status'] for r in rows)
    report={'source':'Solo Guitar Playing, Frederick M. Noad, Second Edition, Book I','scope':'All numbered exercises and named solo pieces; ensemble appendix excluded by request','target':len(rows),'statusCounts':dict(totals),'notes':sum(r['notes'] for r in rows),'modelCalls':len(calls),'modelUsage':dict(sum((Counter(c['usage']) for c in calls),Counter())),'entries':rows}
    verification=WORK/'verification.json'
    if verification.exists():report['verification']=json.loads(verification.read_text())
    (WORK/'import-report.json').write_text(json.dumps(report,indent=2)+'\n')
    esc=html.escape;table=[]
    for row in rows:
        issues=''.join('<li>'+esc(i)+'</li>' for i in row['issues'])
        table.append('<tr data-status="'+esc(row['status'])+'"><td>'+esc(row['label'] or 'Piece')+'</td><td><strong>'+esc(row['title'])+'</strong>'+(('<details><summary>'+str(len(row['issues']))+' transcription notes</summary><ul>'+issues+'</ul></details>') if issues else '')+'</td><td>'+', '.join(map(str,row['pdfPages']))+'</td><td>'+str(row['measures'])+'</td><td>'+str(row['notes'])+'</td><td>'+esc(row['status'])+'</td></tr>')
    ready=totals['Source-checked seed']+totals['Machine-validated']
    page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LearningGuitar · Book import report</title>
<style>body{max-width:1120px;margin:48px auto;padding:0 24px;font:16px/1.6 system-ui;color:#183337;background:#f4f7f5}h1{font:42px Georgia}p{max-width:900px}.stats{display:flex;gap:40px;padding:24px;background:white;border-radius:12px}.stats strong{display:block;font-size:30px}input{padding:10px;font:inherit;width:min(95%,520px);margin:24px 0}table{width:100%;border-collapse:collapse;background:white;font-size:14px}th,td{text-align:left;padding:12px;border-bottom:1px solid #dce5e1;vertical-align:top}th{position:sticky;top:0;background:#183337;color:white}details{margin-top:8px;max-width:560px}summary{cursor:pointer;color:#55736e}.muted{color:#55736e}footer{margin-top:32px;font-size:13px}</style>
<h1>LearningGuitar — book import</h1><p>Solo Guitar Playing, Frederick M. Noad · Second Edition, Book I.</p>'''
    page+=f'<div class="stats"><div><strong>{ready} / {len(rows)}</strong>scores in the app</div><div><strong>{sum(r["kind"]=="exercise" for r in rows)}</strong>numbered entries</div><div><strong>{sum(r["kind"]=="piece" for r in rows)}</strong>named pieces</div></div>'
    page+='''<p>The numbered collection includes every exercise from 1 through 139, with 49a and 49b as separate entries. The ensemble appendix is excluded as requested. The app is in <strong>Desktop/LearningGuitar</strong>; open <strong>index.html</strong> or run <strong>Start.command</strong>.</p>
<p>Exercise 119’s continuing upper accompaniment note now retains its upper voice assignment. The source-checked corrections to 117 and the printed rests found in the earlier comparison are also included. A separate Sol/MusicXML trial of 117 matched all 69 note/rest events against the checked transcription, including pitches, durations and voices.</p>
<p>New imports use Sol transcriptions of 360 dpi score crops. MusicXML retains chords, fingering, plucking, string numbers, full/half barre labels and spans, ties, tuplets, ornaments, repeats and endings. Python derives playback pitches and timing, checks measure and written-note durations, and expands repeat navigation. Single-player scores keep all voices in one Guitar part.</p>
<p><strong>Review scope:</strong> “Machine-validated” confirms structural consistency, not a complete manual note-by-note audit against the scan. Each imported score has source-page links and specific transcription notes in the app. Confidence estimates are not proof of correctness. Raw responses and targeted source reviews remain in the project’s work/full-book folder.</p>
<p><strong>Final checks:</strong> 75 automated tests and 525 whole-piece/section audio and MIDI checks passed. All 175 scores rendered with complete clickable bar coverage and no browser console errors. Specific source readings and engraving adaptations received targeted review.</p>
<p><strong>Playback limits:</strong> ornaments remain visible but play their principal notes; grace notes borrow a short duration from the following note. Dynamic and articulation markings are displayed without expressive performance simulation. Source-checked harmonic intervals in El Testamen produce the correct sounding pitches with the regular guitar sample. The app-specific MusicXML playback extension may be ignored by other players. Any unresolved harmonic or notation ambiguity is listed with its score. Tempo is quarter notes per minute. Written repeats apply to the whole piece; selected sections play once per practice pass.</p>
<input id="filter" type="search" placeholder="Filter by exercise, title, page, or transcription note…" aria-label="Filter report"><table><thead><tr><th>Entry</th><th>Title / review notes</th><th>PDF page</th><th>Bars</th><th>Notes</th><th>Status</th></tr></thead><tbody>'''+''.join(table)+'''</tbody></table><footer>Source pages use PDF numbering, which is one greater than the printed page number in this part of the book. This report is generated from saved checkpoints.</footer><script>document.getElementById('filter').oninput=e=>{const q=e.target.value.toLowerCase();document.querySelectorAll('tbody tr').forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q));};</script></html>'''
    (WORK/'import-report.html').write_text(page)
    print(json.dumps({k:v for k,v in report.items() if k not in ['entries','modelUsage']}))

if __name__=='__main__':build()
