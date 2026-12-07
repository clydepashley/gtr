"""Deterministic MusicXML engraving export from the same events used for audio.

Written spelling and fingering are canonical data, never inferred by the renderer.
Events crossing barlines are split and tied here without changing playback events.
"""
from fractions import Fraction
from math import lcm
import xml.etree.ElementTree as ET

FIFTHS={'C major':0,'A minor':0,'G major':1,'E minor':1,'D major':2,'B minor':2,'A major':3,'F# minor':3,'E major':4,'C# minor':4,'B major':5,'G# minor':5,'F# major':6,'D# minor':6,'C# major':7,'A# minor':7,'F major':-1,'D minor':-1,'Bb major':-2,'G minor':-2,'Eb major':-3,'C minor':-3,'Ab major':-4,'F minor':-4,'Db major':-5,'Bb minor':-5,'Gb major':-6,'Eb minor':-6,'Cb major':-7,'Ab minor':-7}
TYPES=[(8,'breve'),(4,'whole'),(2,'half'),(1,'quarter'),(.5,'eighth'),(.25,'16th'),(.125,'32nd'),(.0625,'64th'),(.03125,'128th')]
def sub(parent,tag,text=None,**attrs):
 node=ET.SubElement(parent,tag,{k:str(v) for k,v in attrs.items()})
 if text is not None:node.text=str(text)
 return node

def duration_type(duration):
 for length,name in TYPES:
  for dots in range(3):
   if abs(duration-length*(2-2**(-dots)))<1e-7:return name,dots,None
 # Tuplet duration: retain exact playback rhythm, with a matching time modification.
 length,name=min(TYPES,key=lambda item:abs(item[0]-duration*1.5))
 ratio=Fraction(length/duration).limit_denominator(64)
 return name,0,(ratio.numerator,ratio.denominator)

def to_musicxml(ex):
 root=ET.Element('score-partwise',version='4.0')
 sub(sub(root,'work'),'work-title',ex['title'])
 identification=sub(root,'identification');sub(sub(identification,'encoding'),'software','LearningGuitar')
 part_list=sub(root,'part-list');score_part=sub(part_list,'score-part',id='P1');sub(score_part,'part-name','Guitar')
 instrument=sub(score_part,'score-instrument',id='I1');sub(instrument,'instrument-name','Classical Guitar')
 midi=sub(score_part,'midi-instrument',id='I1');sub(midi,'midi-channel',1);sub(midi,'midi-program',25)
 part=sub(root,'part',id='P1');notation=ex['notation'];staves=notation['staffCount']
 divisions=lcm(4,*[Fraction(n[k]).limit_denominator(960).denominator for events in ex['tracks'].values() for n in events for k in ['beat','duration']])
 meter=ex['meter'];pickup=ex['pickupBeats'];measures=([(-pickup,0,0)] if pickup else [])+[(i*meter,(i+1)*meter,i+1) for i in range(ex['measureCount'])]
 system_starts={system['bars'][0]['measure'] for system in ex['systems'][1:] if system['bars']}
 def ticks(beats):return round(beats*divisions)
 for mi,(begin,end,number) in enumerate(measures):
  measure=sub(part,'measure',number=number,**({'implicit':'yes'} if number==0 else {}))
  if number in system_starts:sub(measure,'print',**{'new-system':'yes'})
  if mi==0:
   attributes=sub(measure,'attributes');sub(attributes,'divisions',divisions)
   key=sub(attributes,'key');sub(key,'fifths',FIFTHS[ex['key']]);sub(key,'mode','minor' if 'minor' in ex['key'] else 'major')
   sig=ex['timeSignature'];time=sub(attributes,'time',**({'symbol':'common'} if sig=={'numerator':4,'denominator':4} else {}));sub(time,'beats',sig['numerator']);sub(time,'beat-type',sig['denominator'])
   if staves>1:sub(attributes,'staves',staves)
   for staff in range(1,staves+1):
    clef=sub(attributes,'clef',number=staff);sub(clef,'sign','G');sub(clef,'line',2)
   transpose=sub(attributes,'transpose');sub(transpose,'diatonic',0);sub(transpose,'chromatic',0);sub(transpose,'octave-change',notation['soundingOctaveShift'])
  first_voice=True
  for track,events in ex['tracks'].items():
   if track=='bass' and ex['arrangement']=='solo':continue
   staff=1 if track=='melody' else staves
   active=[(i,n) for i,n in enumerate(events) if n['beat']<end-1e-7 and n['beat']+n['duration']>begin+1e-7]
   voices=sorted({n['voice'] for _,n in active}) or [0]
   for voice in voices:
    if not first_voice:sub(sub(measure,'backup'),'duration',ticks(end-begin))
    first_voice=False
    voice_id=1+voice if track=='melody' else 10+voice
    notes=sorted([(i,n) for i,n in active if n['voice']==voice],key=lambda item:item[1]['beat'])
    cursor=begin
    def emit(index,n,start,stop,hidden=False):
     pitch=n['writtenPitch'] if n else None;duration=stop-start
     note=sub(measure,'note',**({'print-object':'no','print-spacing':'yes'} if hidden else {}))
     if pitch is None:
      rest=sub(note,'rest')
      # Explicit rest positions prevent a secondary voice being pushed below ledger lines.
      sub(rest,'display-step','G' if track=='bass' and voice==0 and len(voices)>1 else 'B')
      sub(rest,'display-octave',3 if track=='bass' and voice==0 and len(voices)>1 else 4)
     else:
      p=sub(note,'pitch');sub(p,'step',pitch['step'])
      if pitch['alter']:sub(p,'alter',pitch['alter'])
      sub(p,'octave',pitch['octave'])
     sub(note,'duration',ticks(duration))
     tied_from=n and pitch and start>n['beat']+1e-7;tied_to=n and pitch and stop<n['beat']+n['duration']-1e-7
     if tied_from:sub(note,'tie',type='stop')
     if tied_to:sub(note,'tie',type='start')
     sub(note,'voice',voice_id)
     name,dots,tuplet=duration_type(duration);sub(note,'type',name)
     for _ in range(dots):sub(note,'dot')
     if tuplet:
      time_mod=sub(note,'time-modification');sub(time_mod,'actual-notes',tuplet[0]);sub(time_mod,'normal-notes',tuplet[1])
     if pitch and name not in ['whole','breve']:
      if staves==1:stem='up' if track=='melody' and voice==0 else 'down'
      elif track=='bass' and len(voices)>1:stem='down' if voice==0 else 'up'
      else:stem='down' if (pitch['octave'], 'CDEFGAB'.index(pitch['step']))>=(4,6) else 'up'
      sub(note,'stem',stem)
     if staves>1:sub(note,'staff',staff)
     for beam in notation['beams']:
      if beam['track']==track and index is not None and beam['startEvent']<=index<=beam['endEvent'] and events[beam['startEvent']]['voice']==voice:
       if duration<=.5:sub(note,'beam','begin' if index==beam['startEvent'] else 'end' if index==beam['endEvent'] else 'continue',number=1)
     marks=[]
     if tied_from:marks.append(('tied',{'type':'stop'}))
     if tied_to:marks.append(('tied',{'type':'start'}))
     if n and pitch:
      for slur_index,slur in enumerate(notation['slurs']):
       if slur['track']!=track:continue
       if index==slur['startEvent'] and not tied_from:marks.append(('slur',{'type':'start','number':slur_index%6+1,'placement':slur['placement']}))
       if index==slur['endEvent'] and not tied_to:marks.append(('slur',{'type':'stop','number':slur_index%6+1}))
     finger=n and n.get('fingering') if not tied_from else None
     if marks or finger:
      node=sub(note,'notations')
      for tag,attrs in marks:sub(node,tag,**attrs)
      if finger:sub(sub(node,'technical'),'fingering',finger['text'],placement=finger['placement'])
    for index,n in notes:
     start=max(begin,n['beat']);stop=min(end,n['beat']+n['duration'])
     if start>cursor+1e-7:emit(None,None,cursor,start,hidden=len(voices)>1)
     emit(index,n,start,stop);cursor=stop
    if cursor<end-1e-7:emit(None,None,cursor,end,hidden=len(voices)>1)
  if number==ex['measureCount']:sub(sub(measure,'barline',location='right'),'bar-style','light-heavy')
 ET.indent(root,space='  ')
 return '<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(root,encoding='unicode')+'\n'
