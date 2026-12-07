"""One versioned contract shared by transcription, validation, compilation and playback."""
def obj(properties):return {'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}
def arr(items):return {'type':'array','items':items}
number={'type':'number'};integer={'type':'integer'};string={'type':'string'}
rect={'type':'array','items':number,'minItems':4,'maxItems':4}
def nullable(schema):return {'anyOf':[schema,{'type':'null'}]}
WRITTEN=obj({'step':{'type':'string','enum':list('CDEFGAB')},'alter':integer,'octave':integer})
FINGER=obj({'text':string,'placement':{'type':'string','enum':['above','below']},'kind':{'type':'string','enum':['ordinary','shift']}})
EVENT=obj({'beat':number,'duration':number,'pitch':{'type':['integer','null']},'voice':integer,'velocity':number,'writtenPitch':nullable(WRITTEN),'fingering':nullable(FINGER)})
SPAN={'track':{'type':'string','enum':['melody','bass']},'startEvent':integer,'endEvent':integer}
NOTATION=obj({'staffCount':{'type':'integer','enum':[1,2]},'soundingOctaveShift':{'type':'integer','enum':[-1]},'slurs':arr(obj({**SPAN,'placement':{'type':'string','enum':['above','below']}})),'beams':arr(obj(SPAN))})
SYSTEM=obj({'image':string,'imageWidth':integer,'imageHeight':integer,'crop':rect,'fingerings':arr(obj({'rect':rect,'kind':{'type':'string','enum':['ordinary','shift']}})),'bars':arr(obj({'measure':integer,'rect':rect}))})
EXERCISE=obj({'schemaVersion':{'type':'integer','enum':[2]},'arrangement':{'type':'string','enum':['solo','duet']},'id':string,'number':integer,'title':string,'subtitle':string,'bookId':string,'key':string,'meter':number,'timeSignature':obj({'numerator':integer,'denominator':integer}),'measureCount':integer,'pickupBeats':number,'defaultTempo':number,'tracks':obj({'melody':arr(EVENT),'bass':arr(EVENT)}),'notation':NOTATION,'systems':arr(SYSTEM),'quality':obj({'status':{'type':'string','enum':['unreviewed','reviewed']},'confidence':number,'issues':arr(string),'provenance':string})})
DISCOVERY=obj({'segments':arr(obj({'number':integer,'continuation':{'type':'boolean'},'crop':rect,'confidence':number,'issues':arr(string)}))})

# Vision models transcribe notation. Playback values are derived in Python,
# so an otherwise correct C-sharp cannot acquire a contradictory MIDI value.
from copy import deepcopy
TRANSCRIPTION=deepcopy(EXERCISE)
for track in ['melody','bass']:
 event=deepcopy(EVENT)
 TRANSCRIPTION['properties']['tracks']['properties'][track]['items']=event
 for field in ['pitch','velocity']:
  del event['properties'][field]
  event['required'].remove(field)
