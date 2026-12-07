import json,sys,unittest,copy,io,tempfile
from contextlib import redirect_stdout
from types import SimpleNamespace
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'pipeline'))
from musicxml import to_musicxml
from validate import validate

def exercise(n):return json.loads((ROOT/f'data/exercises/{n}.json').read_text())

def read_notes(ex):
 root=ET.fromstring(to_musicxml(ex));result=[];divisions=None
 for measure in root.findall('part/measure'):
  if measure.find('attributes/divisions') is not None:divisions=int(measure.findtext('attributes/divisions'))
  number=int(measure.get('number'));begin=-ex['pickupBeats'] if number==0 else (number-1)*ex['meter'];cursor=begin
  for node in measure:
   if node.tag=='backup':cursor-=int(node.findtext('duration'))/divisions
   elif node.tag=='note':
    duration=int(node.findtext('duration'))/divisions
    if node.find('pitch') is not None:
     p=node.find('pitch');pitch=12*(int(p.findtext('octave'))+1+ex['notation']['soundingOctaveShift'])+{'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}[p.findtext('step')]+int(p.findtext('alter','0'))
     voice=int(node.findtext('voice'));track='melody' if voice<10 else 'bass';voice-=1 if track=='melody' else 10
     result.append((track,voice,round(cursor,6),duration,pitch))
    cursor+=duration
  expected=begin+(ex['pickupBeats'] if number==0 else ex['meter'])
  assert abs(cursor-expected)<1e-6,(number,cursor,expected)
 return root,result

class MusicXMLTests(unittest.TestCase):
 def test_exported_pitch_rhythm_and_voices_match_audio_for_every_exercise(self):
  for number in range(115,120):
   ex=exercise(number);_,actual=read_notes(ex)
   expected=[(track,n['voice'],n['beat'],n['duration'],n['pitch']) for track,events in ex['tracks'].items() for n in events if n['pitch'] is not None]
   self.assertEqual(sorted(actual),sorted(expected),number)
 def test_all_fingerings_and_only_two_minus_prefixes_export(self):
  total=0;shifts=[]
  for number in range(115,120):
   ex=exercise(number);root=ET.fromstring(to_musicxml(ex));fingers=root.findall('.//fingering');total+=len(fingers)
   expected=[n['fingering']['text'] for track in ex['tracks'].values() for n in track if n['fingering']]
   self.assertCountEqual([f.text for f in fingers],expected)
   self.assertTrue(all(f.get('placement') in ['above','below'] for f in fingers))
   shifts.extend(number for f in fingers if f.text.startswith('-'))
  self.assertEqual(total,171);self.assertEqual(shifts,[115,116])
 def test_slurs_are_preserved_without_turning_into_ties(self):
  for number in range(115,120):
   ex=exercise(number);root=ET.fromstring(to_musicxml(ex))
   self.assertEqual(len(root.findall('.//slur[@type="start"]')),len(ex['notation']['slurs']))
   self.assertEqual(len(root.findall('.//slur[@type="stop"]')),len(ex['notation']['slurs']))
   self.assertEqual(root.findall('.//tie'),[])
 def test_117_pickup_is_a_one_beat_implicit_measure(self):
  root,_=read_notes(exercise(117));m=root.find('part/measure');self.assertEqual(m.get('number'),'0');self.assertEqual(m.get('implicit'),'yes')
  self.assertEqual(len(root.findall('part/measure')),9)
 def test_118_is_one_staff_with_two_student_voices_and_no_bass_track(self):
  ex=exercise(118);root,notes=read_notes(ex);self.assertEqual(ex['arrangement'],'solo');self.assertEqual(ex['tracks']['bass'],[])
  self.assertEqual(root.findall('.//staves'),[]);self.assertEqual(len(root.findall('.//clef')),1)
  self.assertEqual(len(notes),40);self.assertEqual({n[0] for n in notes},{'melody'});self.assertEqual({n[1] for n in notes},{0,1})
 def test_a_held_note_crossing_a_barline_is_split_and_tied(self):
  ex=exercise(115);first=ex['tracks']['bass'][0];first['duration']=6;ex['tracks']['bass']=[first]
  root,_=read_notes(ex);self.assertEqual(len(root.findall('.//tie[@type="start"]')),1);self.assertEqual(len(root.findall('.//tie[@type="stop"]')),1)
 def test_bad_written_octave_and_fingering_kind_are_rejected(self):
  ex=exercise(115);ex['tracks']['melody'][0]['writtenPitch']['octave']+=1
  self.assertTrue(any('sounding pitch' in err for err in validate(ex)))
  ex=exercise(115);ex['tracks']['melody'][0]['fingering']['kind']='shift'
  self.assertTrue(any('prefix/kind' in err for err in validate(ex)))
 def test_new_imports_do_not_require_pixel_masks_or_bar_boxes(self):
  ex=exercise(115)
  for system in ex['systems']:system['fingerings']=[];system['bars']=[]
  self.assertEqual(validate(ex),[])
  self.assertEqual(len(ET.fromstring(to_musicxml(ex)).findall('.//fingering')),29)
 def test_bad_slur_endpoint_and_solo_bass_are_rejected(self):
  ex=exercise(117);ex['notation']['slurs'][0]['endEvent']=999
  self.assertTrue(any('endpoints' in err for err in validate(ex)))
  ex=exercise(118);ex['tracks']['bass']=[copy.deepcopy(ex['tracks']['melody'][0])]
  self.assertTrue(any('Solo' in err for err in validate(ex)))
 def test_model_benchmark_detects_wrong_fingering_with_correct_audio(self):
  from book import evaluate
  ex=exercise(115);ex['tracks']['melody'][0]['fingering']['text']='3';ex['key']='C major'
  with tempfile.TemporaryDirectory() as folder:
   Path(folder,'115.json').write_text(json.dumps(ex));output=io.StringIO()
   with redirect_stdout(output):evaluate(SimpleNamespace(golden=ROOT/'data/exercises',candidate=folder))
  result=json.loads(output.getvalue())[0]
  self.assertEqual(result['tracks']['melody']['exactNoteRecall'],1)
  self.assertEqual(result['notation']['fingerings']['missing'],1)
  self.assertEqual(result['notation']['fingerings']['extra'],1)
  self.assertFalse(result['metadata']['key']['matches'])
  self.assertTrue(result['keySignatureMatches'])
if __name__=='__main__':unittest.main()
