import copy,json,sys,unittest,io,tempfile
from contextlib import redirect_stdout
from types import SimpleNamespace
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'pipeline'))
from encoding import derive_playback,sounding_pitch
from schema import EXERCISE,TRANSCRIPTION
from validate import validate,check_voice_conventions
from musicxml import to_musicxml
import xml.etree.ElementTree as ET

def ex(n):return json.loads((ROOT/f'data/exercises/{n}.json').read_text())
class EncodingTests(unittest.TestCase):
 def test_model_schema_omits_computed_playback_values_on_both_tracks(self):
  for track in ['melody','bass']:
   for field in ['pitch','velocity']:
    self.assertNotIn(field,TRANSCRIPTION['properties']['tracks']['properties'][track]['items']['properties'])
    self.assertIn(field,EXERCISE['properties']['tracks']['properties'][track]['items']['properties'])
 def test_accidentals_and_octave_are_computed_from_written_pitch(self):
  self.assertEqual(sounding_pitch({'step':'C','alter':1,'octave':5}),61)
  self.assertEqual(sounding_pitch({'step':'G','alter':1,'octave':3}),44)
  self.assertEqual(sounding_pitch({'step':'B','alter':-1,'octave':4}),58)
  self.assertEqual(sounding_pitch({'step':'F','alter':2,'octave':4}),55)
  self.assertIsNone(sounding_pitch(None))
  with self.assertRaises(ValueError):sounding_pitch({'step':'C','alter':0,'octave':5},0)
 def test_encoding_preserves_input_spans_rests_and_event_order(self):
  raw=ex(119)
  for notes in raw['tracks'].values():
   for note in notes:note.pop('pitch');note.pop('velocity')
  before=copy.deepcopy(raw);actual=derive_playback(raw)
  self.assertEqual(raw,before)
  self.assertEqual(actual['notation'],before['notation'])
  for track in ['melody','bass']:
   self.assertEqual([n['beat'] for n in actual['tracks'][track]],[n['beat'] for n in before['tracks'][track]])
   self.assertEqual([n['pitch'] for n in actual['tracks'][track]],[n['pitch'] for n in ex(119)['tracks'][track]])
  self.assertEqual(validate(actual),[])
 def test_existing_midi_value_cannot_override_written_pitch(self):
  raw=ex(119);note=raw['tracks']['melody'][12];self.assertEqual(note['writtenPitch'],{'step':'C','alter':1,'octave':5});note['pitch']=60
  self.assertEqual(derive_playback(raw)['tracks']['melody'][12]['pitch'],61)
 def test_revalidation_recomputes_midi_and_requires_fresh_review(self):
  from book import revalidate
  score=ex(119);score['quality']['status']='reviewed';score['quality']['confidence']=.7
  score['tracks']['melody'][12]['pitch']=60
  with tempfile.TemporaryDirectory() as folder:
   target=Path(folder)/'results/119.json';target.parent.mkdir();target.write_text(json.dumps({'exercise':score,'confidenceThreshold':.9}))
   with redirect_stdout(io.StringIO()):revalidate(SimpleNamespace(book=folder,exercise=119))
   result=json.loads(target.read_text())
  self.assertEqual(result['exercise']['tracks']['melody'][12]['pitch'],61)
  self.assertEqual(result['exercise']['quality']['status'],'unreviewed')
  self.assertIn('Transcription confidence below threshold',result['reviewFlags'])
 def test_voice_convention_controls_stems_and_levels(self):
  canonical=derive_playback(ex(116));notes=canonical['tracks']['bass']
  self.assertEqual(next(n['velocity'] for n in notes if n['voice']==0),.8)
  self.assertEqual(next(n['velocity'] for n in notes if n['voice']==1),.6)
  root=ET.fromstring(to_musicxml(canonical));m=root.find("part/measure[@number='3']")
  for note in m.findall('note'):
   if note.findtext('staff')=='2' and note.find('pitch') is not None:
    self.assertEqual(note.findtext('stem'),'down' if note.findtext('voice')=='10' else 'up')
  self.assertEqual(check_voice_conventions(canonical),[])
  for n in notes:
   if 8<=n['beat']<16:n['voice']=1-n['voice']
  self.assertEqual(len(check_voice_conventions(canonical)),2)
 def test_beam_rejects_quarter_note_endpoint(self):
  score=ex(117);score['notation']['beams'][0]['endEvent']=3
  self.assertTrue(any('eighth notes' in s for s in validate(score)))
 def test_119_continuing_accompaniment_keeps_its_upper_voice(self):
  canonical=derive_playback(ex(119));notes=canonical['tracks']['bass']
  continuing=next(n for n in notes if n['beat']==2 and n['pitch']==57)
  self.assertEqual(continuing['voice'],1);self.assertEqual(continuing['velocity'],.6)
  root=ET.fromstring(to_musicxml(canonical));m=root.find("part/measure[@number='1']")
  printed=next(n for n in m.findall('note') if n.findtext('staff')=='2' and n.findtext('pitch/step')=='A')
  self.assertEqual(printed.findtext('voice'),'11');self.assertEqual(printed.findtext('stem'),'up')
 def test_beam_rejects_crossing_barline(self):
  score=ex(117);a=score['tracks']['melody'][17];b=score['tracks']['melody'][18];a['beat']=3.5;b['beat']=4;b['duration']=.5
  score['notation']['beams']=[{'track':'melody','startEvent':17,'endEvent':18}]
  self.assertTrue(any('measure boundary' in s for s in validate(score)))
 def test_beam_rejects_gaps_and_quarter_triplets_but_accepts_dotted_eighths(self):
  score=ex(117);a,b=score['tracks']['melody'][1:3];a['duration']=.25
  self.assertTrue(any('rhythmic gap' in s for s in validate(score)))
  a['duration']=2/3;b['beat']=2/3;b['duration']=1/3
  self.assertTrue(any('eighth notes' in s for s in validate(score)))
  a['duration']=.75;b['beat']=.75;b['duration']=.25
  self.assertFalse(any('beams:' in s for s in validate(score)))
if __name__=='__main__':unittest.main()
