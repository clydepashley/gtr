"""Derive playback data from canonical written notation; never guess a note."""
from copy import deepcopy

ENCODING_VERSION=1
STEPS={'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}

def sounding_pitch(written,shift=-1):
 if shift!=-1:raise ValueError('Guitar must sound one octave below written pitch')
 if written is None:return None
 step=written['step'];alter=written['alter'];octave=written['octave']
 if step not in STEPS or type(alter) is not int or not -2<=alter<=2 or type(octave) is not int:
  raise ValueError('Invalid written pitch')
 pitch=12*(octave+1+shift)+STEPS[step]+alter
 if not 0<=pitch<=127:raise ValueError('Written pitch is outside the MIDI range')
 return pitch

def derive_playback(transcription):
 """Return a copy, preserving event order and span indices exactly.

 Melody voice 0 is the student's upper line. Bass voice 0 is the
 principal lower accompaniment; higher IDs are its secondary voices.
 Existing pitch/velocity fields, if present, are replaced deterministically.
 """
 result=deepcopy(transcription)
 for track,events in result['tracks'].items():
  for note in events:
   note['pitch']=sounding_pitch(note['writtenPitch'],result['notation']['soundingOctaveShift'])
   note['velocity']=(.82 if track=='melody' else .80) if note['voice']==0 else .60
 return result
