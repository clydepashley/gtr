/* Local JSON libraries are data, never scripts. No network or cloud storage. */
(function(root){
'use strict';
const MAX_BYTES=32*1024*1024,MAX_SCORES=1000,MAX_NOTES=150000;
const problem=message=>{throw Error(message);};
const plain=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
const finite=(value,min,max)=>typeof value==='number'&&Number.isFinite(value)&&value>=min&&value<=max;
const id=value=>typeof value==='string'&&/^[a-z0-9][a-z0-9-]{0,95}$/.test(value);
const string=(value,max=500)=>typeof value==='string'&&value.length<=max;
function safeXml(xml){
 if(!string(xml,2000000)||!xml.includes('<score-partwise')||/<!DOCTYPE|<!ENTITY|<\?(?!xml\s)|<(?:script|style|image|credit-image|link|opus)\b|\s(?:[\w-]+:)?(?:href|src|on\w+|style)\s*=/i.test(xml))problem('The library contains unsupported or unsafe MusicXML.');
 if(root.DOMParser){
  const doc=new root.DOMParser().parseFromString(xml,'application/xml');
  if(doc.querySelector('parsererror')||doc.documentElement.tagName!=='score-partwise')problem('A score contains invalid MusicXML.');
  if(doc.getElementsByTagName('*').length>40000)problem('A score is too large to render.');
  for(const node of doc.getElementsByTagName('*')){
   if(node.prefix||node.namespaceURI)problem('Namespaced score extensions are not supported.');
   for(const attr of node.attributes)if(attr.name.includes(':')&&attr.name!=='xml:space')problem('External score attributes are not supported.');
  }
 }
 return xml;
}
function signature(value){return plain(value)&&Number.isInteger(value.numerator)&&finite(value.numerator,1,32)&&[1,2,4,8,16,32,64].includes(value.denominator);}
function validateLibrary(input){
 if(!plain(input)||input.format!=='learning-guitar-library'||input.version!==1)problem('Choose a LearningGuitar library (.learningguitar.json), not a PDF, JavaScript or MusicXML file.');
 if(!id(input.id)||!string(input.title,120)||!input.title.trim())problem('The library needs a valid ID and title.');
 if(!Array.isArray(input.exercises)||!input.exercises.length||input.exercises.length>MAX_SCORES)problem('A library must contain between 1 and 1,000 scores.');
 const chapters=input.chapters||[];
 if(!Array.isArray(chapters)||chapters.length>200)problem('Invalid chapter list.');
 const chapterIds=new Set();
 for(const chapter of chapters){if(!plain(chapter)||!id(chapter.id)||!string(chapter.title,200)||chapterIds.has(chapter.id))problem('Invalid or duplicate chapter.');chapterIds.add(chapter.id);}
 const ids=new Set();let notes=0;
 const exercises=input.exercises.map(ex=>{
  if(!plain(ex)||!id(ex.id)||ids.has(ex.id))problem('Invalid or duplicate score ID.');ids.add(ex.id);
  if(!string(ex.title,200)||!string(ex.subtitle||'',500)||!string(ex.key,100)||!['solo','duet'].includes(ex.arrangement))problem(`Invalid score details: ${ex.id}.`);
  if(!signature(ex.timeSignature)||!finite(ex.meter,.0625,128)||Math.abs(ex.meter-ex.timeSignature.numerator*4/ex.timeSignature.denominator)>1e-6||!Number.isInteger(ex.measureCount)||!finite(ex.measureCount,1,500)||!finite(ex.pickupBeats,0,ex.meter))problem(`Invalid meter or bar count: ${ex.id}.`);
  const end=ex.measures?.at(-1);const maxBeat=end?end.beat+end.duration:ex.measureCount*ex.meter;
  if(!finite(maxBeat,0,64000)||!plain(ex.tracks))problem(`Invalid playback data: ${ex.id}.`);
  for(const track of ['melody','bass']){
   if(!Array.isArray(ex.tracks[track]))problem(`Missing ${track} track: ${ex.id}.`);
   notes+=ex.tracks[track].length;
   for(const n of ex.tracks[track])if(!plain(n)||!finite(n.beat,-ex.pickupBeats,maxBeat)||!finite(n.duration,.00001,128)||n.beat+n.duration>maxBeat+.00001||!(n.pitch===null||Number.isInteger(n.pitch)&&finite(n.pitch,0,127))||n.velocity!=null&&!finite(n.velocity,0,1)||n.fingering!=null&&(!plain(n.fingering)||!string(n.fingering.text,30)))problem(`Invalid note timing or pitch: ${ex.id}.`);
  }
  if(ex.tracks.melody.length+ex.tracks.bass.length>10000)problem('A score contains too many note events. Split it into shorter pieces.');
  for(const n of [...ex.tracks.melody,...ex.tracks.bass])if(n.tieToBeat!=null&&(!finite(n.tieToBeat,-ex.pickupBeats,maxBeat)||!ex.measures?.some(m=>Math.abs(m.beat-n.tieToBeat)<1e-6)))problem(`Invalid repeat tie destination: ${ex.id}.`);
  if(notes>MAX_NOTES)problem('This library contains too many notes. Split it into smaller libraries.');
  if(ex.measures){
   if(!Array.isArray(ex.measures)||ex.measures.length!==ex.measureCount+(ex.pickupBeats?1:0))problem(`Invalid measures: ${ex.id}.`);
   let beat=-ex.pickupBeats;
   const numbers=new Set();
   ex.measures.forEach((m,index)=>{if(!plain(m)||m.number!==index+(ex.pickupBeats?0:1)||!finite(m.beat,-128,64000)||Math.abs(m.beat-beat)>1e-5||!finite(m.duration,.00001,128)||!signature(m.timeSignature)||m.meter!==m.timeSignature.numerator*4/m.timeSignature.denominator)problem(`Invalid bar timing: ${ex.id}.`);numbers.add(m.number);beat+=m.duration;});
   if(!Array.isArray(ex.playOrder)||!ex.playOrder.length||ex.playOrder.length>10000||ex.playOrder.some(n=>!numbers.has(n)))problem(`Invalid repeat order: ${ex.id}.`);
  }
  if(ex.playOrder){const counts=new Map(ex.measures.map(m=>[m.number,[...ex.tracks.melody,...ex.tracks.bass].filter(n=>n.beat>=m.beat&&n.beat<m.beat+m.duration).length]));if(ex.playOrder.reduce((sum,n)=>sum+counts.get(n),0)>200000)problem('Expanded repeats contain too many note events.');}
  const guidance=(ex.tempoGuidance||[]).map(entry=>{
   if(!plain(entry)||!string(entry.text,1500))problem('Invalid tempo instruction.');
   const mark=entry.metronome;
   if(mark&&(!plain(mark)||!['whole','half','quarter','eighth'].includes(mark.beatUnit)||![0,1,2].includes(mark.dots)||!finite(mark.quarterBpm,1,1000)||!string(String(mark.perMinute),30)||!string(mark.prefix||'',50)||!string(mark.spoken||'',200)))problem('Invalid tempo marking.');
   return {text:entry.text,metronome:mark||null,sources:(entry.sources||[]).map(s=>({kind:s.kind==='score'?'score':'prose',pdfPage:finite(s.pdfPage,1,10000)?s.pdfPage:null}))};
  });
  return {id:ex.id,title:ex.title,subtitle:ex.subtitle||'',number:finite(ex.number,0,10000)?ex.number:0,displayNumber:string(ex.displayNumber,30)?ex.displayNumber:'♪',bookId:input.id,chapterId:chapterIds.has(ex.chapterId)?ex.chapterId:'other',key:ex.key,arrangement:ex.arrangement,coalesceUnisons:ex.coalesceUnisons===true,freeTime:ex.freeTime===true,accompanimentLabel:string(ex.accompanimentLabel,40)?ex.accompanimentLabel:'Bass line',meter:ex.meter,timeSignature:ex.timeSignature,measureCount:ex.measureCount,pickupBeats:ex.pickupBeats,tracks:{melody:ex.tracks.melody,bass:ex.tracks.bass},measures:ex.measures,playOrder:ex.playOrder,musicXml:safeXml(ex.musicXml),tempoGuidance:guidance,systems:[],sourceImages:[],sourcePages:Array.isArray(ex.sourcePages)?ex.sourcePages.filter(p=>Number.isInteger(p)&&p>0&&p<10000):[],quality:{status:'local',issues:Array.isArray(ex.quality?.issues)?ex.quality.issues.filter(s=>string(s,2000)).slice(0,100):[],provenance:'Imported from your local library. Source scans and the original PDF are not included.'}};
 });
 return {format:input.format,version:1,id:input.id,title:input.title,chapters:chapters.map(c=>({id:c.id,title:c.title,number:finite(c.number,1,1000)?c.number:null})),exercises};
}
function parse(text){
 if(typeof text!=='string'||new TextEncoder().encode(text).length>MAX_BYTES)problem('Library files must be smaller than 32 MB.');
 let data;try{data=JSON.parse(text,(key,value)=>{if(['__proto__','constructor','prototype'].includes(key))problem('Unsafe library field.');return value;});}catch{problem('This is not a valid JSON library file.');}
 return validateLibrary(data);
}
function mount(pack){
 const prefix=`local-${pack.id}-`,chapters=pack.chapters.map(c=>({...c,id:prefix+c.id,title:`${pack.title} · ${c.title}`}));
 if(!pack.chapters.some(c=>c.id==='other'))chapters.push({id:prefix+'other',title:pack.title});
 return {chapters,exercises:pack.exercises.map(ex=>({...ex,id:prefix+ex.id,chapterId:prefix+ex.chapterId,localLibraryId:pack.id}))};
}
class Store{
 async open(){
  if(this.db)return this.db;
  if(!root.indexedDB)throw Error('Local library storage is unavailable. Use a regular browser window with site storage enabled.');
  this.db=await new Promise((resolve,reject)=>{const request=root.indexedDB.open('learning-guitar-libraries',1);request.onupgradeneeded=()=>request.result.createObjectStore('libraries',{keyPath:'id'});request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error);});
  this.db.onversionchange=()=>{this.db.close();this.db=null;};return this.db;
 }
 async transaction(mode,action){const db=await this.open();return new Promise((resolve,reject)=>{const tx=db.transaction('libraries',mode),request=action(tx.objectStore('libraries'));tx.oncomplete=()=>resolve(request.result);tx.onerror=tx.onabort=()=>reject(tx.error||Error('Could not save your library. Keep the import file and check available browser storage.'));});}
 async list(){return this.transaction('readonly',store=>store.getAll());}
 async save(pack){return this.transaction('readwrite',store=>store.put(pack));}
 async remove(id){return this.transaction('readwrite',store=>store.delete(id));}
}
root.LG_LOCAL={MAX_BYTES,parse,validateLibrary,safeXml,mount,Store};
if(typeof module!=='undefined')module.exports=root.LG_LOCAL;
})(typeof window!=='undefined'?window:globalThis);
