import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pipeline'))
from musicxml_import import parse_score,canonical,validate_import,repeat_order

def note(step='C',duration=4,voice=1,extra='',octave=4):
    kind={1:'16th',2:'eighth',4:'quarter',8:'half',12:'half',16:'whole',20:'whole'}[duration];dot='<dot/>' if duration==12 else ''
    return f'<note>{extra}<pitch><step>{step}</step><octave>{octave}</octave></pitch><duration>{duration}</duration><voice>{voice}</voice><type>{kind}</type>{dot}</note>'
def score(measures):
    return '<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Guitar</part-name></score-part></part-list><part id="P1">'+''.join(measures)+'</part></score-partwise>'
ATTR='<attributes><divisions>4</divisions><key><fifths>0</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>'
def bar(content,number=1,implicit=False):return f'<measure number="{number}"'+(' implicit="yes"' if implicit else '')+'>'+content+'</measure>'

class XMLImportTests(unittest.TestCase):
    def test_ossia_and_cue_notes_stay_visible_without_doubling_playback(self):
        attrs=ATTR.replace('</attributes>','<staves>2</staves><staff-details number="2"><staff-type>ossia</staff-type></staff-details></attributes>')
        alternative=note('D',16,2).replace('</note>','<staff>2</staff></note>')
        ex=parse_score(score([bar(attrs+note('C',16)+'<backup><duration>16</duration></backup>'+alternative),bar(note('E',16)+'<backup><duration>16</duration></backup>'+alternative,2)]))
        self.assertEqual(ex['errors'],[]);self.assertEqual([n['writtenPitch']['step'] for n in ex['tracks']['melody']],['C','E'])
        self.assertIn('<staff>2</staff>',ex['musicXml']);self.assertTrue(any('Ossia' in s for s in ex['warnings']))
        cue=note('G',16,2,extra='<cue/>')
        ex=parse_score(score([bar(ATTR+note('C',16)+'<backup><duration>16</duration></backup>'+cue)]))
        self.assertEqual(len(ex['tracks']['melody']),1);self.assertIn('<cue',ex['musicXml'])
    def test_triplet_backup_serializes_exact_bar_start(self):
        attrs=ATTR.replace('<divisions>4</divisions>','<divisions>24</divisions>')
        triplet='<note><pitch><step>G</step><octave>4</octave></pitch><duration>8</duration><voice>1</voice><type>eighth</type><time-modification><actual-notes>3</actual-notes><normal-notes>2</normal-notes></time-modification></note>'
        bass='<note><pitch><step>C</step><octave>4</octave></pitch><duration>96</duration><voice>2</voice><type>whole</type></note>'
        ex=parse_score(score([bar(attrs+triplet*12+'<backup><duration>96</duration></backup>'+bass)]))
        self.assertEqual(ex['errors'],[]);self.assertEqual(min(n['beat'] for n in ex['tracks']['melody']),0)
        self.assertEqual(next(n['beat'] for n in ex['tracks']['melody'] if n['voice']==1),0)
    def test_validation_accepts_old_float_noise_but_rejects_rhythm_changes(self):
        job={'id':'test','number':1,'label':'1','sortOrder':1,'title':'Test','kind':'exercise','pages':[1]}
        ex=canonical({'musicxml':score([bar(ATTR+note('C',16))]),'arrangement':'solo','title':'Test','key':'C major','confidence':1,'issues':[]},job)
        ex['tracks']['melody'][0]['duration']+=1e-12
        self.assertEqual(validate_import(ex),[])
        ex['tracks']['melody'][0]['duration']+=.01
        self.assertIn('Playback differs from the canonical MusicXML',validate_import(ex))
    def test_unmeasured_opening_keeps_its_duration_until_explicit_meter(self):
        attrs=ATTR.replace('<beats>4</beats><beat-type>4</beat-type>','<senza-misura/>')
        ex=parse_score(score([bar(attrs+note('C',12)+note('D',12)),bar(note('E',4),2),bar('<attributes><time><beats>3</beats><beat-type>4</beat-type></time></attributes>'+note('G',12),3)]))
        self.assertEqual(ex['errors'],[]);self.assertEqual(ex['pickupBeats'],0);self.assertTrue(ex['freeTime'])
        self.assertEqual([m['duration'] for m in ex['measures']],[6,1,3])
        self.assertEqual([m.get('freeTime',False) for m in ex['measures']],[True,True,False])
    def test_chord_and_continuing_upper_voice_stay_on_one_guitar(self):
        xml=score([bar(ATTR+note('E',8)+note('G',8,extra='<chord/>')+note('F',8)+'<backup><duration>16</duration></backup>'+note('C',16,2,octave=3))])
        ex=parse_score(xml);self.assertEqual(ex['errors'],[]);self.assertEqual(ex['tracks']['bass'],[])
        self.assertEqual([(n['beat'],n['pitch'],n['voice']) for n in ex['tracks']['melody']],[(0,52,0),(0,55,0),(0,36,1),(2,53,0)])
    def test_pickup_partial_final_bar_and_meter_change(self):
        xml=score([bar(ATTR+note('E'),0,True),bar(note('C',16),1),bar('<attributes><time><beats>3</beats><beat-type>4</beat-type></time></attributes>'+note('D',12),2),bar(note('E',8),3,True)])
        ex=parse_score(xml);self.assertEqual(ex['errors'],[]);self.assertEqual(ex['pickupBeats'],1)
        self.assertEqual([(m['number'],m['beat'],m['duration']) for m in ex['measures']],[(0,-1,1),(1,0,4),(2,4,3),(3,7,2)])
    def test_first_and_second_endings(self):
        left='<barline location="left"><repeat direction="forward"/></barline>'
        first='<barline location="left"><ending number="1" type="start"/></barline>'
        close='<barline location="right"><ending number="1" type="stop"/><repeat direction="backward"/></barline>'
        second='<barline location="left"><ending number="2" type="start"/></barline>'
        xml=score([bar(ATTR+left+note('C',16)),bar(first+note('D',16)+close,2),bar(second+note('E',16)+'<barline><ending number="2" type="stop"/></barline>',3)])
        self.assertEqual(parse_score(xml)['playOrder'],[1,2,1,3])
    def test_ties_merge_while_slurs_do_not(self):
        xml=score([bar(ATTR+note('C',16).replace('</note>','<tie type="start"/></note>')),bar(note('C',8).replace('</note>','<tie type="stop"/></note>')+note('D',8),2)])
        ex=parse_score(xml);self.assertEqual(ex['errors'],[]);self.assertEqual([n['duration'] for n in ex['tracks']['melody']],[6,2])
    def test_chord_tone_can_continue_as_an_inner_voice(self):
        first=note('G',16)+note('B',16,extra='<chord/>').replace('</note>','<tie type="start"/></note>')
        second=note('A',16)+'<backup><duration>16</duration></backup>'+note('B',16,2).replace('</note>','<tie type="stop"/></note>')
        ex=parse_score(score([bar(ATTR+first),bar(second,2)]))
        self.assertEqual(ex['errors'],[])
        self.assertEqual([n['duration'] for n in ex['tracks']['melody'] if n['writtenPitch']['step']=='B'],[8])
    def test_tie_start_can_follow_its_stop_in_xml_voice_order(self):
        rest='<note><rest/><duration>8</duration><voice>1</voice><type>half</type></note>'
        stop=note('C',8).replace('</note>','<tie type="stop"/></note>')
        start=note('C',8,2).replace('</note>','<tie type="start"/></note>')
        ex=parse_score(score([bar(ATTR+rest+stop+'<backup><duration>16</duration></backup>'+start+rest.replace('<voice>1</voice>','<voice>2</voice>'))]))
        self.assertEqual(ex['errors'],[]);self.assertEqual([n['duration'] for n in ex['tracks']['melody'] if n['pitch'] is not None],[4])
    def test_later_tie_start_cannot_overwrite_an_earlier_cross_voice_stop(self):
        start=note('C',16).replace('</note>','<tie type="start"/></note>')
        rest='<note><rest/><duration>8</duration><voice>1</voice><type>half</type></note>'
        later=note('C',8).replace('</note>','<tie type="start"/></note>')
        stop=note('C',8,2).replace('</note>','<tie type="stop"/></note>')
        end=note('C',16).replace('</note>','<tie type="stop"/></note>')
        ex=parse_score(score([bar(ATTR+start),bar(rest+later+'<backup><duration>16</duration></backup>'+stop+rest.replace('<voice>1</voice>','<voice>2</voice>'),2),bar(end,3)]))
        self.assertEqual(ex['errors'],[]);self.assertEqual([(n['beat'],n['duration']) for n in ex['tracks']['melody'] if n['pitch'] is not None],[(0,6),(6,6)])
    def test_first_ending_tie_returns_to_an_explicit_stop_at_repeat_start(self):
        rest='<note><rest/><duration>8</duration><voice>1</voice><type>half</type></note>'
        start=note('C',8).replace('</note>','<tie type="start"/></note>')
        stop=note('C',8).replace('</note>','<tie type="stop"/></note>')
        repeat='<barline location="left"><repeat direction="forward"/></barline>'
        ending1='<barline location="left"><ending number="1" type="start"/></barline>'
        back='<barline location="right"><ending number="1" type="stop"/><repeat direction="backward"/></barline>'
        ending2='<barline location="left"><ending number="2" type="start"/></barline>'
        ex=parse_score(score([bar(ATTR+rest+start),bar(repeat+stop+note('D',8),2),bar(ending1+rest+start+back,3),bar(ending2+note('E',16),4)]))
        self.assertEqual(ex['errors'],[]);self.assertEqual(ex['playOrder'],[1,2,3,2,4])
        self.assertEqual([(n['beat'],n['duration'],n.get('tieToBeat')) for n in ex['tracks']['melody'] if n['pitch']==48],[(2,4,None),(10,2,4)])
    def test_cross_voice_tie_does_not_guess_between_two_matching_starts(self):
        first=note('C',16).replace('</note>','<tie type="start"/></note>')+'<backup><duration>16</duration></backup>'+note('C',16,2).replace('</note>','<tie type="start"/></note>')
        second=note('C',16,3).replace('</note>','<tie type="stop"/></note>')
        ex=parse_score(score([bar(ATTR+first),bar(second,2)]))
        self.assertTrue(any('unmatched' in e for e in ex['errors']))
    def test_sequential_repeats_restart_ending_pass_numbers(self):
        def m(n,start=False,end=0,endings=None):return {'number':n,'repeatStart':start,'repeatEnd':end,'endings':endings or [],'navigation':{}}
        measures=[m(1,True),m(2,end=2),m(3,True),m(4,end=2,endings=[1]),m(5,endings=[2])]
        self.assertEqual(repeat_order(measures),[1,2,1,2,3,4,3,5])
    def test_nested_repeat_replays_the_inner_section_on_each_outer_pass(self):
        def m(n,start=False,end=0):return {'number':n,'repeatStart':start,'repeatEnd':end,'endings':[],'navigation':{}}
        measures=[m(1,True),m(2,True),m(3,end=2),m(4,end=2)]
        self.assertEqual(repeat_order(measures),[1,2,3,2,3,4,1,2,3,2,3,4])
    def test_da_capo_waits_for_the_section_repeat_and_stops_at_fine(self):
        def m(n,start=False,end=0,nav=None):return {'number':n,'repeatStart':start,'repeatEnd':end,'endings':[],'navigation':nav or {}}
        measures=[m(1,True),m(2,end=2,nav={'fine':'yes'}),m(3,True),m(4,end=2,nav={'dacapo':'yes'})]
        self.assertEqual(repeat_order(measures),[1,2,1,2,3,4,3,4,1,2])
    def test_da_capo_coda_can_enter_third_ending(self):
        def m(n,start=False,end=0,endings=None,nav=None):return {'number':n,'repeatStart':start,'repeatEnd':end,'endings':endings or [],'navigation':nav or {}}
        measures=[m(1,True),m(2,end=2),m(3,True,nav={'tocoda':'final'}),
                  m(4,end=2,endings=[1]),m(5,endings=[2],nav={'dacapo':'yes'}),
                  m(6,endings=[3],nav={'coda':'final'}),m(7,endings=[3]),m(8)]
        self.assertEqual(repeat_order(measures),[1,2,1,2,3,4,3,5,1,2,3,6,7,8])
    def test_bad_bar_and_unmatched_tie_are_errors(self):
        xml=score([bar(ATTR+note('C',20).replace('</note>','<tie type="stop"/></note>'))])
        errors=parse_score(xml)['errors'];self.assertTrue(any('exceeds' in e for e in errors));self.assertTrue(any('unmatched' in e for e in errors))
    def test_written_rhythm_must_agree_with_playback(self):
        xml=score([bar(ATTR+note('C',16).replace('<type>whole</type>','<type>half</type>'))])
        self.assertTrue(any('note value implies' in e for e in parse_score(xml)['errors']))
    def test_sustained_half_note_cannot_be_an_eighth_note_beam_member(self):
        xml=score([bar(ATTR+note('C',8).replace('</note>','<beam number="1">begin</beam></note>')+note('D',8))])
        self.assertTrue(any('cannot be a beam member' in e for e in parse_score(xml)['errors']))
    def test_backup_cannot_hide_overlap_inside_one_voice(self):
        xml=score([bar(ATTR+note('C',16)+'<backup><duration>12</duration></backup>'+note('D',4)+'<forward><duration>8</duration></forward>')])
        self.assertTrue(any('overlapping non-chord' in e for e in parse_score(xml)['errors']))
    def test_barre_plucking_strings_and_ornaments_survive(self):
        xml=score([bar(ATTR+'<direction><direction-type><words>½CII</words><bracket type="start" number="1" line-end="none"/></direction-type></direction>'+note('C',16).replace('</note>','<notations><technical><fingering placement="below">-2</fingering><pluck>p</pluck><string>3</string></technical><ornaments><trill-mark/></ornaments></notations></note>'))])
        job={'id':'test','number':1,'label':'1','sortOrder':1,'title':'Test','kind':'exercise','pages':[1]}
        ex=canonical({'musicxml':xml,'arrangement':'solo','title':'Test','key':'C major','confidence':.95,'issues':[]},job)
        self.assertEqual(validate_import(ex),[]);self.assertIn('½CII',ex['musicXml']);self.assertIn('<pluck>p</pluck>',ex['musicXml'])
        self.assertEqual(ex['tracks']['melody'][0]['fingering']['kind'],'shift');self.assertTrue(ex['quality']['issues'])
        ex['tracks']['melody'][0]['pitch']+=1;self.assertTrue(validate_import(ex))
    def test_grace_cluster_borrows_time_without_extending_bar(self):
        grace='<note><grace slash="yes"/><pitch><step>D</step><octave>4</octave></pitch><voice>1</voice><type>eighth</type></note>'
        ex=parse_score(score([bar(ATTR+grace+note('C',16))]));self.assertEqual(ex['errors'],[])
        self.assertEqual(sum(n['duration'] for n in ex['tracks']['melody']),4);self.assertEqual(ex['tracks']['melody'][1]['beat'],.25)
    def test_explicit_harmonic_interval_changes_audio_without_moving_written_note(self):
        for shift in [12,19]:
            xml=score([bar(ATTR+note('D',16,octave=3).replace('</note>',f'<notations><technical><harmonic><natural/><base-pitch/></harmonic></technical></notations><play><other-play type="guitar-harmonic-semitones">{shift}</other-play></play></note>'))])
            ex=parse_score(xml);self.assertEqual(ex['errors'],[]);self.assertEqual(ex['warnings'],[])
            n=ex['tracks']['melody'][0];self.assertEqual(n['writtenPitch']['octave'],3);self.assertEqual(n['pitch'],38+shift)

if __name__=='__main__':unittest.main()
