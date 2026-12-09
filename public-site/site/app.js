(function(){
'use strict';
const $=id=>document.getElementById(id),baseCatalog=window.LG_CATALOG.exercises,catalog=[...baseCatalog],audio=new LG.AudioSystem(),localStore=new LG_LOCAL.Store(),localPacks=new Map();let saved={};try{saved=JSON.parse(localStorage.getItem('learning-guitar-v1')||'{}');}catch{}
if(window.LG_CATALOG.publicEdition&&!saved.tracks)audio.settings.melody.on=true;
const state={exercise:null,transport:null,fingering:saved.fingering||{},selected:saved.selected||catalog[0].id,bookOpen:saved.bookOpen||{},chapterOpen:saved.chapterOpen||{},searchBookOpen:{},searchOpen:{},request:0};const cache=new Map(),pending=new Map();
const chapterIndex=new Map((window.LG_CATALOG.chapters||[]).map(chapter=>[chapter.id,chapter]));
const bookGroups=new Map();
function bookKey(meta){return meta.localLibraryId?`local-${meta.localLibraryId}`:`built-in-${meta.bookId||'guitar-studies'}`;}
function rebuildChapters(){
 bookGroups.clear();
 for(const meta of catalog){
  const bookId=bookKey(meta);
  if(!bookGroups.has(bookId)){
   const title=meta.localLibraryId?localPacks.get(meta.localLibraryId).title:(window.LG_CATALOG.books||[]).find(book=>book.id===meta.bookId)?.title||(meta.bookId==='public-domain'?'Public-domain pieces':'Guitar studies');
   bookGroups.set(bookId,{id:bookId,title,chapters:new Map()});
  }
  const book=bookGroups.get(bookId),id=meta.chapterId||`other-${meta.bookId}`;
  if(!book.chapters.has(id)){
   const chapter={...(chapterIndex.get(id)||{id,title:'Other exercises'}),exercises:[]};
   // Imported chapter titles already carry the library name. The new book
   // heading supplies it once, leaving room for the chapter's own title.
   if(meta.localLibraryId){const prefix=book.title+' · ';if(chapter.title.startsWith(prefix))chapter.title=chapter.title.slice(prefix.length);else if(chapter.title===book.title)chapter.title='Other exercises';}
   book.chapters.set(id,chapter);
  }
  book.chapters.get(id).exercises.push(meta);
 }
}
rebuildChapters();
function refreshLocalLibraries(){
 for(const meta of catalog.filter(m=>m.localLibraryId))cache.delete(meta.id);
 catalog.splice(0,catalog.length,...baseCatalog);
 for(const key of chapterIndex.keys())if(key.startsWith('local-'))chapterIndex.delete(key);
 const list=$('local-libraries');list.replaceChildren();
 for(const pack of localPacks.values()){
  const mounted=LG_LOCAL.mount(pack);for(const chapter of mounted.chapters)chapterIndex.set(chapter.id,chapter);
  for(const ex of mounted.exercises){cache.set(ex.id,ex);catalog.push(ex);}
  const row=document.createElement('li'),label=document.createElement('span'),remove=document.createElement('button');label.textContent=`${pack.title} · ${pack.exercises.length} scores`;remove.type='button';remove.textContent='Remove';remove.setAttribute('aria-label',`Remove ${pack.title} from this browser`);
  remove.onclick=async()=>{remove.disabled=true;try{await localStore.remove(pack.id);const wasSelected=state.exercise?.localLibraryId===pack.id;localPacks.delete(pack.id);refreshLocalLibraries();if(wasSelected)await select(baseCatalog[0].id);$('import-status').textContent='Removed from this browser. Your import file is unchanged.';}catch(error){fail(error);remove.disabled=false;}};
  row.append(label,remove);list.append(row);
 }
 rebuildChapters();renderLibrary();
}
async function importLocalFile(file){
 if(!file)return;
 $('import-library').disabled=true;$('import-status').textContent='Checking library…';
 try{
  if(file.size>LG_LOCAL.MAX_BYTES)throw Error('Library files must be smaller than 32 MB.');
  const pack=LG_LOCAL.parse(await file.text());
  await localStore.save(pack);localPacks.set(pack.id,pack);refreshLocalLibraries();
  $('search').value='';state.searchBookOpen={};state.searchOpen={};await select(LG_LOCAL.mount(pack).exercises[0].id);
  $('import-status').textContent=`${pack.title}: ${pack.exercises.length} scores saved in this browser. Nothing was uploaded.`;
 }catch(error){$('import-status').textContent=error.message||'The library could not be imported.';}
 finally{$('import-library').disabled=false;$('library-file').value='';}
}
window.LG_REGISTER=exercise=>{cache.set(exercise.id,exercise);pending.get(exercise.id)?.resolve(exercise);pending.delete(exercise.id);};
function load(meta){if(cache.has(meta.id))return Promise.resolve(cache.get(meta.id));if(pending.has(meta.id))return pending.get(meta.id).promise;let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});pending.set(meta.id,{promise,resolve,reject});const script=document.createElement('script');script.src=meta.file;script.onerror=()=>{pending.delete(meta.id);script.remove();reject(Error('Could not load this exercise. Keep the data and assets folders next to index.html.'));};document.head.append(script);return promise;}
function save(){try{localStorage.setItem('learning-guitar-v1',JSON.stringify({selected:state.selected,fingering:state.fingering,bookOpen:state.bookOpen,chapterOpen:state.chapterOpen,bpm:+$('bpm').value,tracks:audio.settings,repeats:$('repeats').value,countIn:$('count-in').checked}));}catch{}}
function fail(error){$('error').textContent=error.message||String(error);$('error').hidden=false;}
function options(){return{first:+$('from-bar').value,last:+$('to-bar').value,countIn:$('count-in').checked,repeats:+$('repeats').value};}
function tempo(value){const bpm=Math.max(30,Math.min(200,Math.round(Number(value)||80)));$('bpm').value=bpm;$('tempo-slider').value=bpm;state.transport?.setTempo(bpm);save();}
function renderLibrary(){
 const query=$('search').value.toLowerCase().trim(),list=$('exercise-list'),scrollTop=list.scrollTop;
 list.replaceChildren();let visible=0;
 for(const book of bookGroups.values()){
  const matches=[...book.chapters.values()].map(chapter=>({chapter,exercises:chapter.exercises.filter(meta=>`${book.title} ${meta.number} ${meta.title} ${meta.subtitle} ${meta.key} Lesson ${chapter.number||''} ${chapter.title}`.toLowerCase().includes(query))})).filter(match=>match.exercises.length);
  if(!matches.length)continue;
  const count=matches.reduce((sum,match)=>sum+match.exercises.length,0),selected=[...book.chapters.values()].some(chapter=>chapter.exercises.some(meta=>meta.id===state.selected));
  visible+=count;
  const group=document.createElement('section'),heading=document.createElement('h3'),toggle=document.createElement('button'),title=document.createElement('span'),badge=document.createElement('span'),chapters=document.createElement('div');
  group.className='book-group'+(selected?' contains-current':'');group.dataset.book=book.id;
  toggle.type='button';toggle.className='book-toggle';toggle.id=`book-heading-${book.id}`;toggle.setAttribute('aria-controls',`book-chapters-${book.id}`);
  title.className='book-title';title.textContent=book.title;badge.className='chapter-count';badge.textContent=count;badge.setAttribute('aria-label',`${count} ${count===1?'score':'scores'}`);toggle.append(title,badge);
  chapters.id=`book-chapters-${book.id}`;chapters.className='book-chapters';chapters.setAttribute('aria-labelledby',toggle.id);
  const setOpen=open=>{toggle.setAttribute('aria-expanded',String(open));chapters.hidden=!open;};
  setOpen(query?(state.searchBookOpen[book.id]??true):(state.bookOpen[book.id]??selected));
  toggle.onclick=()=>{const open=toggle.getAttribute('aria-expanded')!=='true';(query?state.searchBookOpen:state.bookOpen)[book.id]=open;setOpen(open);save();};
  for(const {chapter,exercises} of matches){
  const selected=chapter.exercises.some(meta=>meta.id===state.selected);
  const section=document.createElement('section');section.className='chapter-group'+(selected?' contains-current':'');section.dataset.chapter=chapter.id;
  const heading=document.createElement('h4'),toggle=document.createElement('button'),label=document.createElement('span'),title=document.createElement('span'),count=document.createElement('span'),items=document.createElement('div');
  toggle.type='button';toggle.className='chapter-toggle';toggle.id=`heading-${chapter.id}`;toggle.setAttribute('aria-controls',`items-${chapter.id}`);
  if(chapter.number){const lesson=document.createElement('small');lesson.textContent=`Lesson ${chapter.number}`;label.append(lesson);}
  title.textContent=chapter.title;label.className='chapter-title';label.append(title);count.className='chapter-count';count.textContent=exercises.length;count.setAttribute('aria-label',`${exercises.length} ${exercises.length===1?'score':'scores'}`);toggle.append(label,count);
  items.id=`items-${chapter.id}`;items.className='chapter-items';items.setAttribute('aria-labelledby',toggle.id);
  const setOpen=open=>{toggle.setAttribute('aria-expanded',String(open));items.hidden=!open;};
  setOpen(query?(state.searchOpen[chapter.id]??true):(state.chapterOpen[chapter.id]??selected));
  toggle.onclick=()=>{const open=toggle.getAttribute('aria-expanded')!=='true';(query?state.searchOpen:state.chapterOpen)[chapter.id]=open;setOpen(open);save();};
  for(const meta of exercises){
   const button=document.createElement('button');button.type='button';button.className='exercise-link'+(meta.id===state.selected?' active':'');button.dataset.id=meta.id;button.setAttribute('aria-current',meta.id===state.selected?'page':'false');
   const num=document.createElement('span');num.className='number';num.textContent=meta.displayNumber||'♪';
   const desc=document.createElement('span'),strong=document.createElement('strong'),small=document.createElement('small');strong.textContent=meta.title;small.textContent=`${meta.key} · ${meta.freeTime?'Free-time opening':meta.timeSignature.numerator+'/'+meta.timeSignature.denominator} · ${meta.measureCount} ${meta.freeTime?'sections/bars':'bars'}`;desc.append(strong,small);button.append(num,desc);button.onclick=()=>select(meta.id);items.append(button);
  }
  heading.append(toggle);section.append(heading,items);chapters.append(section);
  }
  heading.append(toggle);group.append(heading,chapters);list.append(group);
 }
 list.scrollTop=scrollTop;$('library-count').textContent=catalog.length;$('no-results').hidden=visible>0;
 $('expand-chapters').disabled=$('collapse-chapters').disabled=visible===0;
}
function setAllChapters(open){
 const searching=$('search').value.trim(),target=searching?state.searchOpen:state.chapterOpen,books=searching?state.searchBookOpen:state.bookOpen;
 for(const book of document.querySelectorAll('.book-group'))books[book.dataset.book]=open;
 for(const chapter of document.querySelectorAll('.chapter-group'))target[chapter.dataset.chapter]=open;
 renderLibrary();save();
}
function revealSelectedExercise(){
 const list=$('exercise-list'),active=list.querySelector('.exercise-link.active');if(!active)return;
 const target=active.closest('.book-chapters').hidden?active.closest('.book-group').querySelector('.book-toggle'):active.closest('.chapter-items').hidden?active.closest('.chapter-group').querySelector('.chapter-toggle'):active;
 const bounds=list.getBoundingClientRect(),item=target.getBoundingClientRect();
 if(item.top<bounds.top||item.bottom>bounds.bottom)list.scrollTop+=item.top-bounds.top-12;
}
const playback=new LG.PlaybackControl({
 prepare:()=>audio.ensure(),isPlaying:()=>!!state.transport?.playing,
 pause:()=>state.transport?.pause(),onChange:()=>updateStatus(),onError:fail,
 start:()=>{
  if(!state.transport){
   state.transport=new LG.Transport(audio,()=>audio.ctx.currentTime);
   state.transport.configure(state.exercise,options());state.transport.setTempo(+$('bpm').value);
   if(state.pendingSeek!=null)state.transport.seek(state.pendingSeek);
   state.transport.onEnded=updateStatus;
  }
  state.transport.start();state.pendingSeek=null;
 }
});
const scoreRenderer=new LG.ScoreRenderer($('score'),{onSeek:measure=>{
 if(!state.exercise)return;
 if(measure<+$('from-bar').value||measure>+$('to-bar').value){$('from-bar').value=1;$('to-bar').value=state.exercise.measureCount;configure();}
 state.pendingSeek=LG.measureBeat(state.exercise,measure);state.transport?.seek(state.pendingSeek);updateStatus();
}});
async function renderScore(){
 const ex=state.exercise;if(!ex)return;
 const mode=state.fingering[state.selected]||'all';
 document.querySelector(`input[name=fingering][value="${mode}"]`).checked=true;
 const hasShift=Object.values(ex.tracks).flat().some(n=>n.fingering?.kind==='shift');
 $('score-help').textContent=mode==='shifts'&&!hasShift?'No − markings in this exercise. Select a bar to start there.':'Select a bar to start there.';
 try{await scoreRenderer.load(ex,mode);lastBar=-1;updateStatus();}catch(error){fail(error);}
}
function updateTrackLabels(){
 const solo=state.exercise.arrangement==='solo';
 $('melody-label').textContent=solo?'Guitar part':'Main melody';
 $('volume-melody').setAttribute('aria-label',solo?'Guitar part volume':'Melody volume');
 $('bass-track').hidden=solo;
 $('bass-label').textContent=state.exercise.accompanimentLabel||'Bass line';
 $('toggle-bass').disabled=solo;$('volume-bass').disabled=solo;
 $('exercise-tip').textContent=state.exercise.freeTime?'The opening is unmeasured. The metronome provides a steady practice pulse; switch it off to practise freely.':solo?'Play every note on the single staff. Switch on Guitar part to hear the complete exercise.':state.exercise.pickupBeats?'The pickup plays at the end of the count-in, before bar 1.':`Count ${Array.from({length:state.exercise.timeSignature.numerator},(_,i)=>i+1).join(', ')}, then begin. Switch on the melody whenever you want a reference.`;
}
function renderSourceReview(){
 const ex=state.exercise,issues=ex.quality?.issues||[],imported=ex.quality?.status==='validated';
 $('source-review-label').textContent=issues.length?`Source and transcription notes · ${issues.length} ${issues.length===1?'item':'items'}`:'Source and transcription notes';
 $('source-review-status').textContent=ex.publicSource?`${ex.publicSource.credit} ${ex.publicSource.rights} ${ex.publicSource.review}`:ex.localLibraryId?ex.quality.provenance:imported?'Imported with Sol and checked for musical timing and file consistency. This is not a complete manual note-by-note review.':'Checked against the source in the initial transcription comparison.';
 $('source-review-issues').replaceChildren(...issues.map(text=>{const li=document.createElement('li');li.textContent=text;return li;}));
 $('source-links').replaceChildren(...(ex.sourceImages||[...new Set((ex.systems||[]).map(s=>s.image))]).map((src,i)=>{const a=document.createElement('a');a.href=src;a.target='_blank';a.rel='noopener noreferrer';a.textContent=ex.sourcePages?`Source · PDF page ${ex.sourcePages[i]}`:`Source image ${i+1}`;return a;}));
 if(ex.publicSource){const a=document.createElement('a');a.href=ex.publicSource.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Edition and public-domain dedication · Mutopia';$('source-links').append(a);}
 if(ex.localLibraryId&&ex.sourcePages?.length){const span=document.createElement('span');span.textContent=`Your original PDF · pages ${ex.sourcePages.join(', ')}`;$('source-links').append(span);}
 $('source-review').open=issues.length>0;
}
function tempoNoteSymbol(unit,dots){
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),width=17+dots*4;
 svg.classList.add('book-note');svg.setAttribute('viewBox',`0 0 ${width} 24`);svg.setAttribute('width',String(width));svg.setAttribute('height','24');svg.setAttribute('aria-hidden','true');
 const add=(tag,attributes)=>{const node=document.createElementNS(ns,tag);for(const [key,value] of Object.entries(attributes))node.setAttribute(key,String(value));svg.append(node);};
 add('ellipse',{cx:6,cy:18,rx:4,ry:2.6,transform:unit==='whole'?'rotate(0 6 18)':'rotate(-20 6 18)',fill:unit==='half'||unit==='whole'?'none':'currentColor',stroke:'currentColor','stroke-width':1.4});
 if(unit!=='whole')add('path',{d:'M9.5 17 L9.5 2',fill:'none',stroke:'currentColor','stroke-width':1.4});
 if(unit==='eighth')add('path',{d:'M9.5 2 C9.5 7 17 7 13 14 C15 8 9.5 10 9.5 6 Z',fill:'currentColor'});
 for(let i=0;i<dots;i++)add('circle',{cx:15+i*4,cy:18,r:1.25,fill:'currentColor'});
 return svg;
}
function renderBookTempo(){
 const entries=state.exercise.tempoGuidance||[],container=$('book-tempo-entries');
 container.replaceChildren();$('book-tempo').hidden=!entries.length;
 for(const entry of entries){
  const row=document.createElement('div');row.className='book-tempo-entry';
  const instruction=document.createElement('p');instruction.className='book-tempo-instruction';instruction.textContent=entry.text;
  if(entry.metronome){
   const mark=document.createElement('strong');mark.className='book-metronome';mark.append(document.createTextNode(entry.metronome.prefix),tempoNoteSymbol(entry.metronome.beatUnit,entry.metronome.dots),document.createTextNode(` = ${entry.metronome.perMinute}`));mark.setAttribute('aria-label',entry.metronome.spoken);instruction.append(document.createTextNode(' · '),mark);
   if(entry.metronome.beatUnit!=='quarter'||entry.metronome.dots){
    const equivalent=document.createElement('span');equivalent.className='book-tempo-equivalent';equivalent.textContent=` (♩ = ${entry.metronome.quarterBpm} on the player)`;instruction.append(equivalent);
   }
  }
  const sources=document.createElement('div');sources.className='book-tempo-sources';
  for(const source of entry.sources){
   const link=document.createElement(source.image?'a':'span');if(source.image){link.href=source.image;link.target='_blank';link.rel='noopener noreferrer';}link.textContent=source.pdfPage?`${source.kind==='score'?'Score':'Study notes'} · PDF ${source.pdfPage}`:'Source score';sources.append(link);
  }
  row.append(instruction,sources);container.append(row);
 }
}
async function select(id,{reveal=true}={}){const meta=catalog.find(e=>e.id===id)||catalog[0],request=++state.request;playback.cancel();state.transport?.pause();state.exercise=null;$('book-tempo').hidden=true;$('play').disabled=true;state.pendingSeek=null;state.selected=meta.id;if(reveal){const bookId=bookKey(meta),chapterId=meta.chapterId||`other-${meta.bookId}`;state.bookOpen[bookId]=true;state.searchBookOpen[bookId]=true;state.chapterOpen[chapterId]=true;state.searchOpen[chapterId]=true;}renderLibrary();revealSelectedExercise();try{const ex=await load(meta);if(request!==state.request)return;state.exercise=ex;$('play').disabled=false;$('error').hidden=true;$('exercise-title').textContent=ex.title;$('exercise-subtitle').replaceChildren();const pieces=[ex.subtitle,ex.key,ex.freeTime?'Free-time opening':`${ex.timeSignature.numerator}/${ex.timeSignature.denominator}`,`${ex.measureCount} ${ex.freeTime?'sections/bars':'bars'}`];pieces.forEach((v,i)=>{if(i){const sep=document.createElement('span');sep.className='meta-divider';sep.textContent='·';$('exercise-subtitle').append(sep);}$('exercise-subtitle').append(document.createTextNode(v));});$('from-bar').value=1;$('to-bar').value=ex.measureCount;$('from-bar').max=ex.measureCount;$('to-bar').max=ex.measureCount;$('beat-lights').replaceChildren(...Array.from({length:ex.timeSignature.numerator},()=>document.createElement('span')));$('exercise-tip').textContent=ex.pickupBeats?'The pickup plays at the end of the count-in, before bar 1.':`Count ${Array.from({length:ex.timeSignature.numerator},(_,i)=>i+1).join(', ')}, then begin. Switch on the melody whenever you want a reference.`;const index=catalog.indexOf(meta);$('previous').disabled=index===0;$('next').disabled=index===catalog.length-1;configure();updateTrackLabels();renderSourceReview();renderBookTempo();renderScore();save();updateStatus();}catch(e){fail(e);}}
function configure(){playback.cancel();state.transport?.pause();state.pendingSeek=null;if(state.transport&&state.exercise){state.transport.configure(state.exercise,options());state.transport.setTempo(+$('bpm').value);}updateStatus();save();}
function togglePlay(){if(!state.exercise)return; $('error').hidden=true;return playback.toggle();}
let lastBar=-1,lastSystem=-1;
function updateStatus(){const ex=state.exercise;if(!ex)return;const transport=state.transport,status=transport?.status(),playing=!!transport?.playing;const label=playback.pending?'Cancel playback startup':playing?'Pause':'Play';
 if($('play').getAttribute('aria-label')!==label){
  $('play').setAttribute('aria-label',label);$('play').setAttribute('aria-pressed',String(playing||playback.pending));
  $('play-icon').setAttribute('d',playing||playback.pending?'M7 5h4v14H7zM14 5h4v14h-4z':'M8 5v14l11-7z');
 }

 const started=status&&(status.global>0||playing);if(playback.pending){$('position').textContent='Starting audio…';$('pass-status').textContent='Click again to cancel.';}else if(status?.complete){$('position').textContent='Practice complete';$('pass-status').textContent=`${transport.repeats} ${transport.repeats===1?'pass':'passes'} · Nicely done.`;}else if(started){$('position').textContent=status.countIn?`Count in · ${status.beat}`:`${status.freeTime?'Section':'Bar'} ${status.bar} of ${ex.measureCount}`;$('pass-status').textContent=`${playing?'Playing':'Paused'} · Pass ${status.pass}${transport.repeats?' of '+transport.repeats:''}${status.countIn&&ex.pickupBeats&&status.beat===ex.meter?' · Melody pickup':''}`;}else if(state.pendingSeek!=null){$('position').textContent=`Bar ${LG.measureAt(ex,state.pendingSeek).number} of ${ex.measureCount}`;$('pass-status').textContent='Ready to start here.';}else{$('position').textContent='Ready when you are';$('pass-status').textContent=ex.pickupBeats?'The pickup plays at the end of the count-in.':`${ex.timeSignature.numerator} clicks, then begin.`;}
 const beatCount=status?.freeTime?1:status?.timeSignature?.numerator||ex.timeSignature.numerator;if($('beat-lights').children.length!==beatCount)$('beat-lights').replaceChildren(...Array.from({length:beatCount},()=>document.createElement('span')));
 $('progress-fill').style.width=`${status?status.progress*100:0}%`;const secs=status?Math.floor(status.global*60/(+$('bpm').value)):0;$('elapsed').textContent=`${Math.floor(secs/60)}:${String(secs%60).padStart(2,'0')}`;[...$('beat-lights').children].forEach((el,i)=>el.classList.toggle('current',started&&!status.complete&&(status.freeTime?i===0&&((status.scoreBeat%1+1)%1)<.35:i===status.beat-1)));const current=status&&!status.countIn&&started?status.bar:state.pendingSeek!=null?LG.measureAt(ex,state.pendingSeek).number:0;
 if(current!==lastBar){scoreRenderer.highlight(current);lastBar=current;}
}
$('play').onclick=togglePlay;$('restart').onclick=()=>{playback.cancel();state.pendingSeek=null;state.transport?.restart();updateStatus();};$('bpm').onchange=e=>tempo(e.target.value);$('tempo-slider').oninput=e=>tempo(e.target.value);$('slower').onclick=()=>tempo(+$('bpm').value-1);$('faster').onclick=()=>tempo(+$('bpm').value+1);$('search').oninput=()=>{state.searchBookOpen={};state.searchOpen={};renderLibrary();};$('expand-chapters').onclick=()=>setAllChapters(true);$('collapse-chapters').onclick=()=>setAllChapters(false);
for(const track of ['melody','bass','click']){if(saved.tracks?.[track])audio.settings[track]=saved.tracks[track];$(`toggle-${track}`).checked=audio.settings[track].on;$(`volume-${track}`).value=audio.settings[track].volume*100;const update=()=>{const on=$(`toggle-${track}`).checked,volume=+$(`volume-${track}`).value/100;audio.setTrack(track,on,volume);$(`toggle-${track}`).closest('.track').classList.toggle('muted',!on);save();};$(`toggle-${track}`).onchange=update;$(`volume-${track}`).oninput=update;update();}
document.querySelectorAll('input[name=fingering]').forEach(input=>input.onchange=()=>{state.fingering[state.selected]=input.value;renderScore();save();});$('count-in').onchange=configure;$('repeats').onchange=configure;
for(const id of ['from-bar','to-bar'])$(id).onchange=()=>{const max=state.exercise.measureCount;let a=Math.max(1,Math.min(max,Math.round(+$('from-bar').value)||1)),b=Math.max(1,Math.min(max,Math.round(+$('to-bar').value)||max));if(a>b){if(id==='from-bar')b=a;else a=b;}$('from-bar').value=a;$('to-bar').value=b;configure();};$('whole-exercise').onclick=()=>{$('from-bar').value=1;$('to-bar').value=state.exercise.measureCount;configure();};
$('previous').onclick=()=>{const i=catalog.findIndex(e=>e.id===state.selected);if(i>0)select(catalog[i-1].id);};$('next').onclick=()=>{const i=catalog.findIndex(e=>e.id===state.selected);if(i<catalog.length-1)select(catalog[i+1].id);};
$('midi-download').onclick=()=>{if(!state.exercise)return;const settings={...options(),enabled:Object.fromEntries(Object.entries(audio.settings).map(([k,v])=>[k,v.on]))};const bytes=LG.makeMidi(state.exercise,+$('bpm').value,settings),url=URL.createObjectURL(new Blob([bytes],{type:'audio/midi'}));const a=document.createElement('a');a.href=url;a.download=`${state.exercise.id}-${$('bpm').value}bpm.mid`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);};
document.addEventListener('keydown',event=>{if(event.code==='Space'&&!event.repeat&&!event.target.closest('input,button,select,textarea,summary,[role=button]')){event.preventDefault();togglePlay();}});
window.addEventListener('pagehide',()=>{playback.cancel();state.transport?.pause();});document.querySelector('.brand').onclick=e=>{e.preventDefault();select(catalog[0].id);};
$('import-library').onclick=()=>$('library-file').click();$('library-file').onchange=event=>importLocalFile(event.target.files[0]);
if(saved.repeats!=null)$('repeats').value=saved.repeats;if(saved.countIn!=null)$('count-in').checked=saved.countIn;tempo(saved.bpm||80);
(async()=>{try{for(const raw of await localStore.list()){try{const pack=LG_LOCAL.validateLibrary(raw);localPacks.set(pack.id,pack);}catch{$('import-status').textContent='One saved library could not be read. Import its backup file again.';}}refreshLocalLibraries();}catch{$('import-status').textContent='Browser library storage is unavailable. The included scores still work.';}select(state.selected,{reveal:false});})();
function frame(){if(state.transport?.playing)updateStatus();requestAnimationFrame(frame);}requestAnimationFrame(frame);
})();
