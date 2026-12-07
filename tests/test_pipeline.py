import copy,json,sys,tempfile,unittest,subprocess,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'pipeline'))
from validate import validate,check_mask_ink
from compile import compile_catalog
from schema import EXERCISE
class ValidationTests(unittest.TestCase):
 def setUp(self):self.ex=json.loads((ROOT/'data/exercises/117.json').read_text())
 def test_seed_catalog_valid(self):
  for p in (ROOT/'data/exercises').glob('*.json'):self.assertEqual(validate(json.loads(p.read_text())),[],p.name)
 def test_masks_do_not_cut_musical_ink(self):
  for p in (ROOT/'data/exercises').glob('*.json'):
   self.assertEqual(check_mask_ink(json.loads(p.read_text()),lambda name:ROOT/name),[],p.name)
 def test_melody_gap_flagged(self):
  self.ex['tracks']['melody'][1]['duration']=.25;self.assertTrue(any('gap' in x for x in validate(self.ex)))
 def test_wrong_octave_range_flagged(self):
  self.ex['tracks']['melody'][0]['pitch']=128;self.assertTrue(validate(self.ex))
 def test_note_overlap_flagged(self):
  self.ex['tracks']['melody'][1]['duration']=1;self.assertTrue(any('overlap' in x for x in validate(self.ex)))
 def test_mask_outside_score_flagged(self):
  self.ex['systems'][0]['fingerings'][0]['rect'][0]=-10;self.assertTrue(any('fingering' in x for x in validate(self.ex)))
 def test_missing_bar_flagged(self):
  self.ex['systems'][0]['bars'].pop();self.assertTrue(any('each measure' in x for x in validate(self.ex)))
 def test_safe_asset_path_required(self):
  self.ex['systems'][0]['image']='../../private.png';self.assertTrue(any('unsafe' in x for x in validate(self.ex)))
 def test_time_signature_consistent(self):
  self.ex['timeSignature']['denominator']=8;self.assertTrue(any('time signature' in x for x in validate(self.ex)))
 def test_unreviewed_not_compiled(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);(root/'data/exercises').mkdir(parents=True);self.ex['quality']['status']='unreviewed';(root/'data/exercises/test.json').write_text(json.dumps(self.ex));self.assertEqual(compile_catalog(root),0)
 def test_strict_schema_has_no_implicit_optional_fields(self):
  def visit(s):
   if s.get('type')=='object':self.assertEqual(set(s['required']),set(s['properties']));self.assertFalse(s['additionalProperties']);[visit(v) for v in s['properties'].values()]
   if s.get('type')=='array':visit(s['items'])
   for option in s.get('anyOf',[]):visit(option)
  visit(EXERCISE)
class PipelineIntegration(unittest.TestCase):
 def test_resumable_model_adapter_pipeline(self):
  try:import pymupdf as fitz
  except ImportError:self.skipTest('PyMuPDF is optional for browser playback')
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);pdf=root/'book.pdf';doc=fitz.open();page=doc.new_page(width=200,height=200);page.insert_text((20,30),'Exercise 201');doc.save(pdf)
   book=root/'book';app=root/'app';(app/'data/exercises').mkdir(parents=True)
   adapter=root/'mock_model.py';adapter.write_text('''#!/usr/bin/env python3
import json,sys
r=json.load(sys.stdin)
if 'segments' in r['schema']['properties']:
 print(json.dumps({'segments':[{'number':201,'continuation':False,'crop':[10,10,180,180],'confidence':1,'issues':[]}]}))
else:
 job=json.loads(r['prompt'].split('JOB METADATA:\\n')[1]);s=job['segments'][0]
 payload={'schemaVersion':2,'arrangement':'duet','notation':{'staffCount':2,'soundingOctaveShift':-1,'slurs':[],'beams':[]},'id':job['id'],'number':201,'title':'Exercise 201','subtitle':'Test','bookId':job['bookId'],'key':'C major','meter':4,'timeSignature':{'numerator':4,'denominator':4},'measureCount':1,'pickupBeats':0,'defaultTempo':80,'tracks':{'melody':[{'beat':0,'duration':4,'pitch':60,'voice':0,'velocity':.8,'writtenPitch':{'step':'C','alter':0,'octave':5},'fingering':None}],'bass':[{'beat':0,'duration':4,'pitch':48,'voice':0,'velocity':.8,'writtenPitch':{'step':'C','alter':0,'octave':4},'fingering':None}]},'systems':[{'image':s['image'],'imageWidth':s['imageWidth'],'imageHeight':s['imageHeight'],'crop':s['crop'],'fingerings':[],'bars':[{'measure':1,'rect':s['crop']}]}],'quality':{'status':'unreviewed','confidence':1,'issues':[],'provenance':'Mock adapter'}}
 for notes in payload['tracks'].values():
  for note in notes:note.pop('pitch');note.pop('velocity')
 print(json.dumps(payload))
''');adapter.chmod(0o755)
   def run(*args):return subprocess.check_output([sys.executable,str(ROOT/'pipeline/book.py'),*map(str,args)],text=True)
   run('prepare',pdf,'--book',book,'--dpi',72,'--book-id','test-book')
   run('discover','--book',book,'--model','cheap-test-model','--adapter',adapter)
   before=(book/'discovery/0001.json').stat().st_mtime_ns
   run('discover','--book',book,'--model','cheap-test-model','--adapter',adapter)
   self.assertEqual(before,(book/'discovery/0001.json').stat().st_mtime_ns)
   run('make-jobs','--book',book)
   run('transcribe','--book',book,'--model','cheap-test-model','--adapter',adapter)
   result=json.loads((book/'results/201.json').read_text());self.assertEqual(result['validationErrors'],[]);self.assertEqual(result['exercise']['quality']['status'],'unreviewed')
   self.assertEqual(result['exercise']['tracks']['melody'][0]['pitch'],60);self.assertEqual(result['exercise']['tracks']['melody'][0]['velocity'],.82)
   self.assertNotIn('pitch',json.loads((book/'raw/201.json').read_text())['transcription']['tracks']['melody'][0])
   before=(book/'results/201.json').stat().st_mtime_ns
   run('transcribe','--book',book,'--model','cheap-test-model','--adapter',adapter)
   self.assertEqual(before,(book/'results/201.json').stat().st_mtime_ns)
   run('publish','--book',book,'--app',app);self.assertFalse(list((app/'data/exercises').glob('*.json')))
   run('approve','--book',book,'--exercise',201,'--note','Checked fixture')
   run('publish','--book',book,'--app',app);self.assertTrue((app/'data/exercises/test-book-201.json').exists());self.assertTrue((app/'assets/test-book/page-0001.png').exists())
if __name__=='__main__':unittest.main()
