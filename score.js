/* OSMD owns engraving; the exercise data remains the source for audio and notation. */
(function(root){
'use strict';
const NS='http://www.w3.org/2000/svg';
class ScoreRenderer{
 constructor(container,{onSeek,onRender}={}){
  this.container=container;this.onSeek=onSeek;this.onRender=onRender;this.generation=0;this.currentBar=0;
  this.osmd=new opensheetmusicdisplay.OpenSheetMusicDisplay(container,{
   backend:'svg',autoResize:true,drawTitle:false,drawComposer:false,drawCredits:false,
   // Printed line/page breaks do not fit a responsive screen and may be
   // incomplete in imported scores. Let OSMD flow the music to this width;
   // keep a short final system at natural spacing instead of stretching it.
   drawPartNames:false,drawPartAbbreviations:false,drawMeasureNumbers:false,
   newSystemFromXML:false,newSystemFromNewPageInXML:false,newPageFromXML:false,stretchLastSystemLine:false,
   useXMLMeasureNumbers:true,disableCursor:true,autoBeam:false,drawingParameters:'compact',
   fingeringInsideStafflines:false,onRender:()=>this.decorate()
  });
  this.osmd.EngravingRules.FingeringPositionFromXML=true;
  this.osmd.EngravingRules.FingeringTextSize=1.5;
  this.osmd.EngravingRules.MinimumDistanceBetweenSystems=6;
  this.osmd.EngravingRules.RenderMeasureNumbersForImplicitMeasures=false;
  this.osmd.Zoom=.95;
 }
 async load(exercise,mode='all'){
  const generation=++this.generation;this.exercise=exercise;
  this.container.setAttribute('aria-busy','true');
  this.container.setAttribute('aria-label',`${exercise.title}, engraved musical notation`);
  try{
   const xml=new DOMParser().parseFromString(exercise.musicXml,'application/xml');
   if(xml.querySelector('parsererror'))throw Error('The score could not be read. Recompile this exercise’s MusicXML.');
   // OSMD turns senza-misura into a visible 4/4. Let it synthesize its hidden
   // fallback signature only in the display copy, preserving free time
   // in the canonical XML and playback. Unmeasured system breaks are not bars.
   for(const measure of xml.querySelectorAll('part > measure')){
    const info=exercise.measures?.find(m=>String(m.number)===measure.getAttribute('number'));
    if(!info?.freeTime)continue;
    const time=measure.querySelector('attributes > time');
    if(time?.querySelector('senza-misura'))time.remove();
    if(!measure.querySelector('barline')){
     const line=xml.createElement('barline'),style=xml.createElement('bar-style');line.setAttribute('location','right');style.textContent='none';line.append(style);measure.append(line);
    }
   }
   // Our accompaniment convention is lower=1, upper=2. OSMD positions rests
   // assuming upper=1, lower=2; swap only its display IDs to keep rests on staff.
   if(exercise.arrangement==='duet'){
    const accompaniment=xml.querySelectorAll('score-partwise > part')[1];
    for(const voice of accompaniment?.querySelectorAll('voice')||[]){
     if(voice.textContent==='1')voice.textContent='2';else if(voice.textContent==='2')voice.textContent='1';
    }
    // Schema-2 seeds use one two-staff part, with accompaniment IDs 10/11.
    if(!accompaniment)for(const voice of xml.querySelectorAll('voice')){
     if(voice.textContent==='10')voice.textContent='6';else if(voice.textContent==='11')voice.textContent='5';
    }
   }
   // OSMD supports words with dashes but ignores direction brackets. Adapt
   // guitar barre spans in the display copy; retain the exact XML for export.
   for(const bracket of xml.querySelectorAll('direction-type > bracket')){
    const dashes=xml.createElement('dashes');
    for(const name of ['type','number'])if(bracket.hasAttribute(name))dashes.setAttribute(name,bracket.getAttribute(name));
    bracket.replaceWith(dashes);
   }
   for(const dashes of xml.querySelectorAll('direction-type > dashes')){
    const parent=dashes.parentElement;
    if(parent.children.length>1){
     const separate=xml.createElement('direction-type');separate.append(dashes);parent.after(separate);
    }
   }
   // A rehearsal letter can start a technique span without a word label.
   // OSMD still needs a words anchor to draw its dashes.
   for(const direction of xml.querySelectorAll('direction')){
    if(direction.querySelector('rehearsal')&&direction.querySelector('dashes[type="start"]')&&!direction.querySelector('words')){
     const type=xml.createElement('direction-type'),words=xml.createElement('words');
     words.textContent='\u200b';type.append(words);direction.insertBefore(type,direction.querySelector('direction-type:has(dashes)'));
    }
   }
   // OSMD otherwise displays hidden harmonic techniques as extra "0" marks.
   for(const harmonic of xml.querySelectorAll('technical > harmonic[print-object="no"]'))harmonic.remove();
   // OSMD's default classical-string renderer substitutes violin-style Roman
   // numerals. Guitar string indications are circled Arabic digits.
   for(const string of xml.querySelectorAll('technical > string')){
    if(/^[1-6]$/.test(string.textContent.trim()))string.textContent=String.fromCodePoint(0x245f+Number(string.textContent));
   }
   // Teaching count labels over held notes otherwise stack at one OSMD anchor.
   for(const measure of xml.querySelectorAll('measure')){
    const counts=[...measure.children].filter(n=>n.tagName==='direction'&&/^\d+$/.test(n.querySelector('direction-type > words')?.textContent||''));
    if(counts.length>=3&&counts.every((n,i)=>+n.querySelector('words').textContent===i+1)){
     counts[0].querySelector('words').textContent=counts.map(n=>n.querySelector('words').textContent).join('  ');
     counts.slice(1).forEach(n=>n.remove());
    }
   }
   // OSMD renders fingering text, but does not yet draw MusicXML pluck.
   // Retain pluck in the canonical XML and adapt only this display copy.
   for(const pluck of xml.querySelectorAll('pluck')){
    const finger=xml.createElement('fingering');finger.textContent=pluck.textContent;
    finger.setAttribute('placement',pluck.getAttribute('placement')||'above');pluck.replaceWith(finger);
   }
   for(const finger of xml.querySelectorAll('fingering')){
    if(mode==='none'||mode==='shifts'&&!/^[-−]/.test(finger.textContent))finger.remove();
   }
   await this.osmd.load(new XMLSerializer().serializeToString(xml));
   if(generation!==this.generation)return;
   this.osmd.render();
   this.container.dataset.fingering=mode;
   this.container.dataset.exercise=exercise.id;
   this.container.dataset.fingeringCount=xml.querySelectorAll('fingering').length;
  }catch(error){if(generation===this.generation)throw error;}
  finally{if(generation===this.generation)this.container.setAttribute('aria-busy','false');}
 }
 decorate(){
  this.container.querySelectorAll('.bar-target').forEach(el=>el.remove());
  for(const measures of this.osmd.GraphicSheet?.MeasureList||[]){
   const measure=measures.find(m=>m?.getSVGGElement());if(!measure)continue;
   const number=measure.MeasureNumber;if(number<1||number>this.exercise.measureCount)continue;
   const groups=measures.map(m=>m?.getSVGGElement()).filter(Boolean),svg=groups[0].ownerSVGElement;
   const boxes=groups.map(g=>g.getBoundingClientRect());
   const inverse=svg.getScreenCTM()?.inverse();if(!inverse)continue;
   const point=(x,y)=>new DOMPoint(x,y).matrixTransform(inverse);
   const a=point(Math.min(...boxes.map(b=>b.left)),Math.min(...boxes.map(b=>b.top))-8);
   const b=point(Math.max(...boxes.map(b=>b.right)),Math.max(...boxes.map(b=>b.bottom))+8);
   const rect=document.createElementNS(NS,'rect');
   const attrs={x:a.x,y:a.y,width:b.x-a.x,height:b.y-a.y,rx:3,class:'bar-target','data-measure':number,tabindex:0,role:'button','aria-label':`Start at bar ${number}`};
   for(const[k,v]of Object.entries(attrs))rect.setAttribute(k,v);
   rect.addEventListener('click',()=>this.onSeek?.(number));
   rect.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();this.onSeek?.(number);}});
   svg.append(rect);
  }
  this.highlight(this.currentBar);this.onRender?.();
 }
 highlight(number){this.currentBar=number;this.container.querySelectorAll('.bar-target').forEach(el=>el.classList.toggle('active',+el.dataset.measure===number));}
}
root.LG.ScoreRenderer=ScoreRenderer;
})(window);
