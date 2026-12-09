/* All musical positions are quarter-note beats, independent of tempo. */
(function(root){
'use strict';
function measureBeat(ex,number){return ex.measures?.find(m=>m.number===number)?.beat??(number-1)*ex.meter;}
function measureAt(ex,beat){return ex.measures?.find(m=>beat>=m.beat&&beat<m.beat+m.duration)||{number:Math.floor(beat/ex.meter)+1,beat:Math.floor(beat/ex.meter)*ex.meter,timeSignature:ex.timeSignature,meter:ex.meter};}
function makeStructuredCycle(ex,options={}){
 const first=Math.max(1,options.first||1),last=Math.min(ex.measureCount,options.last||ex.measureCount);
 const selected=ex.measures.filter(m=>m.number>=first&&m.number<=last),start=selected[0].beat,ending=selected.at(-1),end=ending.beat+ending.duration;
 const pickup=first===1?ex.pickupBeats:0,intro=pickup?ex.measures[0]:selected[0];
 const meter=intro.meter,pulse=4/intro.timeSignature.denominator,lead=options.countIn!==false?meter:pickup;
 const full=first===1&&last===ex.measureCount;
 const order=full&&options.writtenRepeats!==false?ex.playOrder:ex.measures.filter(m=>m.number>=first&&m.number<=last||m.number===0&&first===1).map(m=>m.number);
 const segments=[];let cursor=lead;
 for(const number of order){const m=ex.measures.find(m=>m.number===number);if(!m)continue;const offset=segments.length===0&&number===0?lead-pickup:cursor;segments.push({...m,offset});cursor=offset+m.duration;}
 const events=[];
 for(let si=0;si<segments.length;si++){
  const segment=segments[si];let continuousEnd=segment.beat+segment.duration;
  for(let j=si+1;j<segments.length&&Math.abs(segments[j].beat-continuousEnd)<.00001;j++)continuousEnd+=segments[j].duration;
  for(const track of ['melody','bass'])for(const [index,note] of ex.tracks[track].entries()){
   const previous=segments[si-1],newPhrase=!previous||Math.abs(previous.beat+previous.duration-segment.beat)>.00001;
   const heldAcrossStart=newPhrase&&note.beat<segment.beat&&note.beat+note.duration>segment.beat;
   if(note.pitch===null||note.beat<segment.beat-.00001&&!heldAcrossStart||note.beat>=segment.beat+segment.duration-.00001)continue;
   const onset=heldAcrossStart?segment.beat:note.beat;
   const offset=segment.offset+onset-segment.beat,duration=Math.min(note.beat+note.duration,continuousEnd)-onset;
   const tied=previous&&newPhrase&&Math.abs(onset-segment.beat)<.00001?events.find(e=>e.track===track&&e.pitch===note.pitch&&Number.isFinite(e.tieToBeat)&&Math.abs(e.tieToBeat-segment.beat)<.00001&&Math.abs(e.offset+e.duration-offset)<.00001):null;
   if(tied)tied.duration+=duration;
   else events.push({...note,offset,duration,track,id:`${track}-${index}-${si}`});
  }
  if(segment.number!==0)for(let beat=0;beat<segment.duration-.00001;beat+=4/segment.timeSignature.denominator)events.push({offset:segment.offset+beat,duration:.10,track:'click',pitch:0,velocity:1,accent:!segment.freeTime&&beat===0,id:`click-${si}-${beat}`});
 }
 for(let beat=0;beat<lead-.00001;beat+=pulse)events.push({offset:beat,duration:.10,track:'click',pitch:0,velocity:1,accent:(meter-lead+beat)%meter===0,id:`count-${beat}`});
 if(ex.coalesceUnisons){const seen=new Map();for(let i=events.length-1;i>=0;i--){const e=events[i];if(e.track==='click')continue;const key=`${e.track}:${e.offset}:${e.pitch}`;if(seen.has(key)){const keep=seen.get(key);keep.duration=Math.max(keep.duration,e.duration);keep.velocity=Math.max(keep.velocity,e.velocity);events.splice(i,1);}else seen.set(key,e);}}
 events.sort((a,b)=>a.offset-b.offset);
 return{meter,pulse,first,last,start,end,lead,length:cursor,events,segments};
}
function makeCycle(ex,options={}){
 if(ex.measures)return makeStructuredCycle(ex,options);
 const meter=ex.meter,pulse=4/(ex.timeSignature?.denominator||4),first=Math.max(1,options.first||1),last=Math.min(ex.measureCount,options.last||ex.measureCount);
 const start=(first-1)*meter,end=last*meter;
 const pickup=first===1?ex.pickupBeats:0;
 const lead=options.countIn!==false?meter:pickup;
 const length=lead+end-start,events=[];
 for(const track of ['melody','bass']) for(const [index,note] of ex.tracks[track].entries()){
  if(note.pitch===null)continue;
  if(note.beat>=end||note.beat+note.duration<=start-pickup)continue;
  if(note.beat<start && !(first===1&&note.beat<0))continue;
  const offset=lead+note.beat-start;
  if(offset<0)continue;
  events.push({...note,offset,duration:Math.min(note.duration,end-note.beat),track,id:`${track}-${index}`});
 }
 for(let beat=0;beat<length-.00001;beat+=pulse)events.push({offset:beat,duration:.10,track:'click',pitch:0,velocity:1,accent:beat<lead?((meter-lead+beat)%meter===0):((beat-lead)%meter===0),id:`click-${beat}`});
 events.sort((a,b)=>a.offset-b.offset);
 return {meter,pulse,first,last,start,end,lead,length,events};
}
class Transport{
 constructor(sink,clock){this.sink=sink;this.clock=clock;this.bpm=80;this.playing=false;this.position=0;this.anchorBeat=0;this.anchorTime=0;this.scheduled=new Map();this.repeats=8;this.complete=false;this.timer=null;}
 configure(ex,options={}){this.pause();this.ex=ex;this.cycle=makeCycle(ex,options);this.repeats=Number(options.repeats??8);this.position=0;this.complete=false;}
 get total(){return this.repeats?this.cycle.length*this.repeats:Infinity;}
 beatAt(time=this.clock()){return this.playing?this.anchorBeat+Math.max(0,time-this.anchorTime)*this.bpm/60:this.position;}
 timeAt(beat){return this.anchorTime+(beat-this.anchorBeat)*60/this.bpm;}
 start(){if(this.playing||!this.cycle)return;if(this.complete||this.position>=this.total){this.position=0;this.complete=false;}this.anchorBeat=this.position;this.anchorTime=this.clock()+.03;this.playing=true;this.tick();this.timer=setInterval(()=>this.tick(),25);}
 pause(){if(this.playing)this.position=Math.min(this.beatAt(),this.total);this.playing=false;clearInterval(this.timer);this.timer=null;for(const item of this.scheduled.values())item.voice?.cancel(this.clock());this.scheduled.clear();}
 restart(){const running=this.playing;this.pause();this.position=0;this.complete=false;if(running)this.start();}
 seek(scoreBeat){const running=this.playing;this.pause();const segment=this.cycle.segments?.find(s=>scoreBeat>=s.beat&&scoreBeat<s.beat+s.duration);this.position=segment?segment.offset+scoreBeat-segment.beat:this.cycle.lead+Math.max(this.cycle.start,Math.min(scoreBeat,this.cycle.end-.001))-this.cycle.start;this.complete=false;if(running)this.start();}
 setTempo(bpm){bpm=Math.max(30,Math.min(200,Number(bpm)||80));const now=this.clock(),beat=this.beatAt(now);this.bpm=bpm;if(!this.playing)return;this.anchorBeat=beat;this.anchorTime=now;for(const[key,item]of this.scheduled){if(item.startBeat>beat+.0001){item.voice?.cancel(now);this.scheduled.delete(key);}else if(item.endBeat>beat){item.voice?.setEnd(this.timeAt(item.endBeat),now);}}this.tick();}
 tick(){if(!this.playing)return;const now=this.clock(),beat=this.beatAt(now);if(beat>=this.total){this.pause();this.position=this.total;this.complete=true;this.onEnded?.();return;}const horizon=this.beatAt(now+.12),cycle=this.cycle;
  for(let pass=Math.floor(beat/cycle.length);pass<=Math.floor(horizon/cycle.length);pass++){
   if(this.repeats&&pass>=this.repeats)break;
   for(const event of cycle.events){const startBeat=pass*cycle.length+event.offset,endBeat=startBeat+event.duration,key=`${pass}:${event.id}`;
    if(startBeat>horizon||endBeat<=beat||this.scheduled.has(key))continue;
    const startTime=Math.max(now+.002,this.timeAt(startBeat)),endTime=Math.max(startTime+.01,this.timeAt(endBeat));
    const voice=this.sink.sound(event,startTime,endTime,key);
    this.scheduled.set(key,{startBeat,endBeat,startTime,voice});
   }
  }
  for(const[key,item]of this.scheduled)if(item.endBeat<beat-cycle.meter)this.scheduled.delete(key);
 }
 status(){if(!this.cycle)return null;const global=Math.min(this.beatAt(),this.total),pos=global%this.cycle.length;const pass=this.complete?this.repeats:Math.floor(global/this.cycle.length)+1;
  if(this.cycle.segments){
   const countIn=pos<this.cycle.lead&&!this.complete,segment=this.complete?this.cycle.segments.at(-1):this.cycle.segments.find(s=>pos>=s.offset&&pos<s.offset+s.duration);
   const scoreBeat=segment?segment.beat+(this.complete?segment.duration-.001:pos-segment.offset):this.cycle.start+pos-this.cycle.lead;
   return{global,pass,countIn,scoreBeat,freeTime:!countIn&&segment?.freeTime===true,beat:countIn?Math.floor(pos/this.cycle.pulse)+1:Math.floor((scoreBeat-(segment?.beat||0))/(4/(segment?.timeSignature.denominator||4)))+1,bar:countIn?0:segment?.number||1,timeSignature:segment?.timeSignature||this.ex.timeSignature,progress:this.complete?1:pos/this.cycle.length,playing:this.playing,complete:this.complete};
  }
  const countIn=pos<this.cycle.lead&&!this.complete,scoreBeat=this.complete?this.cycle.end-.001:this.cycle.start+pos-this.cycle.lead;
  return {global,pass,countIn,scoreBeat,beat:countIn?Math.floor(pos/this.cycle.pulse)+1:Math.floor(((scoreBeat%this.cycle.meter+this.cycle.meter)%this.cycle.meter)/this.cycle.pulse)+1,bar:countIn?0:Math.floor(scoreBeat/this.cycle.meter)+1,progress:this.complete?1:pos/this.cycle.length,playing:this.playing,complete:this.complete};
 }
}
// Original procedural pluck: additive string harmonics, no recorded samples.
function pluckSample(pitch,sampleRate=22050){
 const data=new Float32Array(sampleRate*8),frequency=440*2**((pitch-69)/12);
 for(let harmonic=1;harmonic<=12;harmonic++){
  if(frequency*harmonic>=sampleRate/2)break;
  const step=2*Math.PI*frequency*harmonic/sampleRate,decay=Math.exp(-1/(sampleRate*(2.5/Math.sqrt(harmonic)))),amplitude=Math.sin(harmonic*Math.PI*.23)/(harmonic*harmonic**.3);
  let envelope=amplitude,sine=0,cosine=1;const sn=Math.sin(step),cs=Math.cos(step);
  for(let i=0;i<data.length;i++){data[i]+=sine*envelope;const next=sine*cs+cosine*sn;cosine=cosine*cs-sine*sn;sine=next;envelope*=decay;}
 }
 let peak=0;for(const value of data)peak=Math.max(peak,Math.abs(value));
 for(let i=0;i<data.length;i++)data[i]*=.65/peak*Math.min(1,i/50,(data.length-1-i)/500);
 return data;
}
class AudioSystem{
 constructor(){this.ctx=null;this.buffers={};this.settings={melody:{on:false,volume:.72},bass:{on:true,volume:.8},click:{on:true,volume:.55}};}
 async ensure(){if(!this.ctx){const Audio=root.AudioContext||root.webkitAudioContext;if(!Audio)throw Error('This browser does not support Web Audio. Try a current desktop or mobile browser.');this.ctx=new Audio();const master=this.ctx.createGain();master.gain.value=.8;const limiter=this.ctx.createDynamicsCompressor();limiter.threshold.value=-10;limiter.knee.value=8;limiter.ratio.value=4;master.connect(limiter);limiter.connect(this.ctx.destination);this.channels={};for(const track of ['melody','bass','click']){const gain=this.ctx.createGain();gain.gain.value=this.settings[track].on?this.settings[track].volume:0;gain.connect(master);this.channels[track]=gain;}
  if(root.LG_SOUNDBANK){
   for(const instrument of ['melody','bass']){this.buffers[instrument]={};for(const[pitch,item]of Object.entries(root.LG_SOUNDBANK[instrument])){const binary=atob(item.pcm),buffer=this.ctx.createBuffer(1,binary.length/2,item.sampleRate),data=buffer.getChannelData(0);for(let i=0;i<data.length;i++){let v=binary.charCodeAt(i*2)|(binary.charCodeAt(i*2+1)<<8);if(v>32767)v-=65536;data[i]=v/32768;}this.buffers[instrument][pitch]=buffer;}}
  }else{
   const generated={};for(const pitch of [40,52,64,76]){const data=pluckSample(pitch),buffer=this.ctx.createBuffer(1,data.length,22050);buffer.getChannelData(0).set(data);generated[pitch]=buffer;}this.buffers.melody=this.buffers.bass=generated;
  }
 }await this.ctx.resume();}
 setTrack(track,on,volume){this.settings[track]={on,volume};if(this.ctx){const gain=this.channels[track].gain;gain.cancelScheduledValues(this.ctx.currentTime);gain.setTargetAtTime(on?volume:0,this.ctx.currentTime,.015);}}
 sound(event,start,end){const ctx=this.ctx,gain=ctx.createGain();gain.connect(this.channels[event.track]);let source,base;
  if(event.track==='click'){source=ctx.createOscillator();source.frequency.value=event.accent?1500:1050;source.type='sine';base=event.accent?.22:.15;gain.gain.setValueAtTime(0,start);gain.gain.linearRampToValueAtTime(base,start+.001);gain.gain.exponentialRampToValueAtTime(.0001,start+.035);source.connect(gain);source.start(start);source.stop(start+.04);return {cancel:now=>{try{gain.gain.cancelScheduledValues(now);gain.gain.setValueAtTime(0,now);source.stop(now);}catch{}},setEnd:()=>{}};
  }
  source=ctx.createBufferSource();const candidates=Object.keys(this.buffers[event.track]).map(Number);const nearest=candidates.reduce((a,b)=>Math.abs(a-event.pitch)<Math.abs(b-event.pitch)?a:b);source.buffer=this.buffers[event.track][nearest];source.playbackRate.value=2**((event.pitch-nearest)/12);source.connect(gain);base=(event.velocity??.8)*(event.track==='melody'?.95:1.05);gain.gain.setValueAtTime(0,start);gain.gain.linearRampToValueAtTime(base,start+.004);
  function setEnd(time,now){if(now!==undefined){gain.gain.cancelScheduledValues(now);gain.gain.setValueAtTime(base,now);}gain.gain.setValueAtTime(base,Math.max(start+.004,time-.025));gain.gain.linearRampToValueAtTime(0,time+.045);try{source.stop(time+.05);}catch{}}
  source.start(start);setEnd(end);source.onended=()=>{source.disconnect();gain.disconnect();};return {setEnd,cancel:now=>{try{gain.gain.cancelScheduledValues(now);gain.gain.setValueAtTime(0,now);source.stop(now+.005);}catch{}}};
 }
}
root.LG={makeCycle,measureBeat,measureAt,Transport,AudioSystem,pluckSample};if(typeof module!=='undefined')module.exports=root.LG;
})(typeof window!=='undefined'?window:globalThis);
