"""Deterministic checks. Passing does not establish that pitches match the scan."""
import math,re
from pathlib import PurePosixPath

def validate(ex):
 if ex.get('schemaVersion')==3:
  from musicxml_import import validate_import
  return validate_import(ex)
 errors=[]
 def need(condition,message):
  if not condition:errors.append(message)
 try:
  need(ex['schemaVersion']==2,'Unsupported schema version: engraving requires version 2')
  need(bool(re.fullmatch(r'[a-z0-9][a-z0-9-]*',ex['id'])),'id must be a safe lowercase slug')
  meter=ex['meter'];bars=ex['measureCount'];pickup=ex['pickupBeats']
  sig=ex['timeSignature'];need(sig['denominator'] in [1,2,4,8,16,32] and 1<=sig['numerator']<=32,'Invalid time signature')
  need(abs(meter-sig['numerator']*4/sig['denominator'])<1e-6,'meter must equal the time signature duration in quarter-note beats')
  need(isinstance(bars,int) and 1<=bars<=1000,'Invalid measure count')
  need(0<=pickup<meter,'Pickup must be shorter than a bar')
  need(30<=ex['defaultTempo']<=200,'Default tempo outside player range')
  total=meter*bars
  notation=ex['notation']
  need(ex['arrangement'] in ['solo','duet'],'Invalid arrangement')
  if ex['arrangement']=='solo':need(not ex['tracks']['bass'],'Solo exercise must keep all voices in the guitar track')
  need(notation['staffCount'] in [1,2],'Invalid notation staff count')
  need(notation['soundingOctaveShift']==-1,'Guitar must sound one octave below written pitch')
  from musicxml import FIFTHS
  need(ex['key'] in FIFTHS,'Unsupported key signature')
  for track in ['melody','bass']:
   events=ex['tracks'][track];voices={}
   for i,e in enumerate(events):
    start=e['beat'];duration=e['duration'];pitch=e['pitch'];voice=e['voice'];label=f'{track} event {i+1}'
    need(all(isinstance(x,(int,float)) and math.isfinite(x) for x in [start,duration,e['velocity']]),label+': non-finite numeric field')
    need(duration>0,label+': duration must be positive')
    need(start>=-pickup-1e-6 and start+duration<=total+1e-6,label+': outside exercise')
    need(pitch is None or isinstance(pitch,int) and 0<=pitch<=127,label+': invalid MIDI pitch')
    need(isinstance(voice,int) and voice>=0,label+': invalid voice')
    need(0<=e['velocity']<=1,label+': velocity must be 0..1')
    written=e['writtenPitch'];finger=e['fingering']
    if pitch is None:
     need(written is None and finger is None,label+': rest cannot have pitch spelling or fingering')
    else:
     need(written is not None,label+': missing written pitch')
     if written is not None:
      step=written['step'];alter=written['alter'];octave=written['octave']
      need(step in 'CDEFGAB' and len(step)==1 and isinstance(alter,int) and -2<=alter<=2 and isinstance(octave,int),label+': invalid written spelling')
      if step in 'CDEFGAB' and len(step)==1:
       expected=12*(octave+1+notation['soundingOctaveShift'])+{'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}[step]+alter
       need(pitch==expected,label+': written pitch does not match sounding pitch')
    if finger:
     need(bool(re.fullmatch(r'-?[0-4]',finger['text'])),label+': invalid fingering text')
     need(finger['placement'] in ['above','below'],label+': invalid fingering placement')
     need(finger['kind']==('shift' if finger['text'].startswith('-') else 'ordinary'),label+': fingering prefix/kind mismatch')
    voices.setdefault(voice,[]).append((start,start+duration))
   for voice,ranges in voices.items():
    ordered=sorted(ranges)
    for a,b in zip(ordered,ordered[1:]):need(b[0]>=a[1]-1e-6,f'{track} voice {voice}: overlapping notes; use separate voices for chords')
   # Explicit null-pitch rests are required to fill gaps in the main melody.
   main=sorted(voices.get(0,[]));cursor=-pickup
   for start,end in main:
    if track=='melody':need(abs(start-cursor)<1e-5,f'Melody rhythm gap/overlap at beat {cursor:g}; include rests')
    cursor=end
   if track=='melody':need(abs(cursor-total)<1e-5,'Melody does not fill the complete exercise')
  for kind in ['slurs','beams']:
   for span in notation[kind]:
    events=ex['tracks'][span['track']];a=span['startEvent'];b=span['endEvent']
    need(isinstance(a,int) and isinstance(b,int) and 0<=a<b<len(events),f'Invalid {kind} endpoints')
    if 0<=a<b<len(events):
     need(events[a]['pitch'] is not None and events[b]['pitch'] is not None and events[a]['voice']==events[b]['voice'] and events[a]['beat']<events[b]['beat'],f'Invalid {kind} voice/order')
     if kind=='beams':
      from musicxml import duration_type
      first,last=events[a],events[b];voice=first['voice']
      group=[(i,n) for i,n in enumerate(events) if n['voice']==voice and first['beat']<=n['beat']<=last['beat']]
      ordered=sorted(group,key=lambda item:item[1]['beat'])
      need([i for i,_ in group]==[i for i,_ in ordered] and all(a<=i<=b for i,_ in group),'Invalid beams: event indices must follow musical order')
      need(all(n['pitch'] is not None and duration_type(n['duration'])[0] not in ['breve','whole','half','quarter'] for _,n in group),'Invalid beams: only eighth notes or shorter may be beamed')
      bar=math.floor(first['beat']/meter)
      need(all(math.floor(n['beat']/meter)==bar and n['beat']+n['duration']<=(bar+1)*meter+1e-6 for _,n in group),'Invalid beams: span crosses a measure boundary')
      need(all(abs(x['beat']+x['duration']-y['beat'])<1e-6 for (_,x),(_,y) in zip(ordered,ordered[1:])),'Invalid beams: rhythmic gap inside span')
    if kind=='slurs':need(span['placement'] in ['above','below'],'Invalid slur placement')
  seen=[]
  for i,s in enumerate(ex['systems']):
   path=PurePosixPath(s['image']);need(not path.is_absolute() and '..' not in path.parts and path.parts[0]=='assets' and path.suffix.lower() in ['.png','.jpg','.jpeg','.webp'],f'System {i+1}: unsafe image path')
   x,y,w,h=s['crop'];need(w>0 and h>0 and x>=0 and y>=0 and x+w<=s['imageWidth']+.01 and y+h<=s['imageHeight']+.01,f'System {i+1}: invalid crop')
   for f in s['fingerings']:
    fx,fy,fw,fh=f['rect'];need(fw>0 and fh>0 and x<=fx and y<=fy and fx+fw<=x+w and fy+fh<=y+h,f'System {i+1}: fingering outside crop')
    need(f['kind'] in ['ordinary','shift'],'Unknown fingering kind')
   for b in s['bars']:
    bx,by,bw,bh=b['rect'];need(bw>0 and bh>0 and x<=bx and y<=by and bx+bw<=x+w+.01 and by+bh<=y+h+.01,f'System {i+1}: bar box outside crop');seen.append(b['measure'])
  if seen:need(sorted(seen)==list(range(1,bars+1)),'Score bar regions must cover each measure exactly once')
  need(0<=ex['quality']['confidence']<=1,'Invalid confidence')
  need(ex['quality']['status'] in ['reviewed','unreviewed'],'Invalid review status')
 except (KeyError,TypeError,ValueError,IndexError) as error:errors.append('Malformed exercise: '+str(error))
 return errors

def check_voice_conventions(ex):
 """Review flags, not automatic pitch-based renumbering: voices can cross.

 A consistently inverted two-line passage is likely the wrong ID convention.
 Flag it for inspection instead of swapping every note by its height.
 """
 flags=[];meter=ex['meter']
 for track,events in ex['tracks'].items():
  for bar in range(-1 if ex['pickupBeats'] else 0,ex['measureCount']):
   active=[n for n in events if n['beat']<(bar+1)*meter and n['beat']+n['duration']>bar*meter]
   voices={n['voice'] for n in active}
   label='pickup' if bar<0 else f'measure {bar+1}'
   if len(voices)==1 and 0 not in voices:flags.append(f'{track} {label}: single line should use voice 0; check continuity')
   comparisons=[]
   for a in active:
    if a['voice']!=0 or a['pitch'] is None:continue
    for b in active:
     if b['voice']==0 or b['pitch'] is None:continue
     if max(a['beat'],b['beat'])<min(a['beat']+a['duration'],b['beat']+b['duration'])-1e-6 and a['pitch']!=b['pitch']:
      comparisons.append(a['pitch']>b['pitch'] if track=='bass' else a['pitch']<b['pitch'])
   if comparisons and all(comparisons):flags.append(f'{track} {label}: voice convention appears reversed; voice 0 is the '+('lower accompaniment' if track=='bass' else 'upper student line')+' (check for a genuine crossing)')
 return flags

def check_mask_ink(ex,resolve_image):
 """Flag erasures that intersect ink continuing outside the proposed rectangle.
 This is a review signal; it cannot identify all wrong or missing fingering masks.
 """
 from PIL import Image
 flags=[];images={}
 for system_index,system in enumerate(ex['systems']):
  path=resolve_image(system['image'])
  if path not in images:images[path]=Image.open(path).convert('L')
  image=images[path];pixels=image.load();width,height=image.size
  for mask_index,finger in enumerate(system['fingerings']):
   x,y,w,h=finger['rect'];left,top,right,bottom=math.floor(x),math.floor(y),math.ceil(x+w),math.ceil(y+h)
   if not(0<=left<right<=width and 0<=top<bottom<=height):continue
   seen=set();crossed=False
   for cy in range(top,bottom):
    if crossed:break
    for cx in range(left,right):
     if crossed:break
     if pixels[cx,cy]>175 or (cx,cy) in seen:continue
     queue=[(cx,cy)];seen.add((cx,cy))
     while queue:
      px,py=queue.pop()
      if not(left<=px<right and top<=py<bottom):crossed=True;break
      for ny in range(max(0,py-1),min(height,py+2)):
       for nx in range(max(0,px-1),min(width,px+2)):
        if (nx,ny) not in seen and pixels[nx,ny]<=175:seen.add((nx,ny));queue.append((nx,ny))
   if crossed:flags.append(f'System {system_index+1}, fingering {mask_index+1}: mask may cut a musical mark')
 return flags
