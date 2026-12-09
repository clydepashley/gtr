"""MusicXML is the extensible notation source; derive playback deterministically.

Schema 3 keeps original engraved semantics (chords, barre directions, ornaments,
right-hand plucking, strings, ties, endings and meter changes) instead of asking
the model to flatten them into the original two-voice exercise schema.
"""
import copy, re
import xml.etree.ElementTree as ET
from fractions import Fraction
from encoding import sounding_pitch

def num(node, name, default=0):
    value=node.findtext(name)
    return float(Fraction(value)) if value is not None else default

def resolve_ties(events,track,measures=()):
    """Resolve in musical time, independent of MusicXML's voice block order.

    A stop in voice 1 may precede its earlier-in-time start in voice 3 in
    the XML. Likewise, a later start must not overwrite an earlier pending
    tie before another voice's stop has been visited.
    """
    ties={};out=[];errors=[]
    stops=[dict(e) for e in events if 'stop' in e.get('_tieTypes',[])]
    for e in sorted(events,key=lambda e:(e['beat'],0 if 'stop' in e.get('_tieTypes',[]) else 1,e['voice'])):
        kinds=e.pop('_tieTypes',set());measure=e.pop('_measure',None)
        key=(e['voice'],e['pitch']);tie_key=key;prior=ties.get(key)
        if 'stop' in kinds:
            if prior is None:
                candidates=[(k,v) for k,v in ties.items() if k[1]==e['pitch'] and v['_notationOnly']==e['_notationOnly'] and abs(v['beat']+v['duration']-e['beat'])<=1e-5]
                if len(candidates)==1:tie_key,prior=candidates[0]
            if prior is None or abs(prior['beat']+prior['duration']-e['beat'])>1e-5:
                errors.append(f'{track}, measure {measure}: unmatched or discontinuous tie');out.append(e)
            else:prior['duration']+=e['duration'];e=prior
            ties.pop(tie_key,None)
        else:out.append(e)
        if 'start' in kinds:
            if key in ties:errors.append(f'{track}, measure {measure}: new tie starts before the previous tie closes')
            ties[key]=e
    # A first ending can tie back to the repeat's first note, whose stop is
    # also reached linearly from the preceding section. Keep this explicit
    # relation for the player instead of extending across the second ending.
    if ties and measures:
        order=repeat_order(measures);by_number={m['number']:m for m in measures}
        for key,e in list(ties.items()):
            targets=set()
            for a,b in zip(order,order[1:]):
                previous,destination=by_number[a],by_number[b]
                boundary=previous['beat']+previous['duration']
                if abs(boundary-e['beat']-e['duration'])>1e-5 or abs(boundary-destination['beat'])<1e-5:continue
                candidates=[n for n in stops if n['pitch']==e['pitch'] and n['_notationOnly']==e['_notationOnly'] and abs(n['beat']-destination['beat'])<1e-5]
                if len(candidates)==1:targets.add(destination['beat'])
            if len(targets)==1:e['tieToBeat']=targets.pop();ties.pop(key)
    if ties:errors.append(f'{track}: unclosed ties')
    return out,errors

def parse_score(xml, arrangement='solo'):
    if '<!ENTITY' in xml or '<!DOCTYPE' in xml:raise ValueError('MusicXML must omit external entities and DTD declarations')
    root=ET.fromstring(xml)
    if root.tag!='score-partwise':raise ValueError('Expected score-partwise MusicXML')
    parts=root.findall('part')
    if len(parts)!=(1 if arrangement=='solo' else 2):raise ValueError('Use one MusicXML part per guitar/player')
    tracks={'melody':[],'bass':[]}; measures=[]; warnings=[]; errors=[]
    for pi,part in enumerate(parts):
        track='melody' if pi==0 else 'bass'; divisions=1; sig={'numerator':4,'denominator':4}; free_time=False; offset=0; active_endings=[]; grace={}; staff_types={}
        for mi,measure in enumerate(part.findall('measure')):
            attrs=measure.find('attributes')
            if attrs is not None:
                divisions=num(attrs,'divisions',divisions)
                if divisions<=0:raise ValueError('Divisions must be positive')
                for details in attrs.findall('staff-details'):
                    if details.find('staff-type') is not None:
                        staff_types[details.get('number','1')]=details.findtext('staff-type')
                time=attrs.find('time')
                if time is not None:
                    free_time=time.find('senza-misura') is not None
                    if not free_time:
                        beats=time.findtext('beats','4'); denominator=int(time.findtext('beat-type','4'))
                        if not re.fullmatch(r'\d+(\+\d+)*',beats):raise ValueError('Unsupported time signature: '+beats)
                        sig={'numerator':sum(map(int,beats.split('+'))),'denominator':denominator}
                transpose=attrs.find('transpose')
                if transpose is not None and (num(transpose,'chromatic')!=0 or num(transpose,'octave-change',-1)!=-1):
                    errors.append(f'{track}, measure {mi+1}: unexpected guitar transposition')
            meter=sig['numerator']*4/sig['denominator']; cursor=0; extent=0; previous_onset=0; local=[];voice_intervals={}
            for node in measure:
                if node.tag in ['backup','forward']:
                    cursor+=num(node,'duration')/divisions*(-1 if node.tag=='backup' else 1)
                    if cursor<-.00001:errors.append(f'{track}, measure {mi+1}: backup before bar start')
                    extent=max(extent,cursor)
                if node.tag!='note':continue
                is_grace=node.find('grace') is not None; duration=num(node,'duration')/divisions
                chord=node.find('chord') is not None
                onset=previous_onset if chord else cursor
                voice_text=node.findtext('voice','1')
                try:voice=int(voice_text)-1
                except ValueError:raise ValueError('MusicXML voice IDs must be positive integers')
                if voice<0:raise ValueError('MusicXML voice IDs must be positive integers')
                if not is_grace and duration<=0:errors.append(f'{track}, measure {mi+1}: note/rest has no positive duration')
                if not is_grace:
                    intervals=voice_intervals.setdefault(voice,[])
                    if any(abs(a-onset)>1e-5 and min(b,onset+duration)>max(a,onset)+1e-5 for a,b in intervals):
                        errors.append(f'{track}, measure {mi+1}: overlapping non-chord events in voice {voice+1}')
                    intervals.append((onset,onset+duration))
                if not is_grace:
                    values={'long':16,'breve':8,'whole':4,'half':2,'quarter':1,'eighth':.5,'16th':.25,'32nd':.125,'64th':.0625,'128th':.03125}
                    kind=node.findtext('type');base=values.get(kind)
                    if node.find('beam') is not None and kind in ['long','breve','whole','half','quarter']:
                        errors.append(f'{track}, measure {mi+1}: {kind} note cannot be a beam member')
                    whole_rest=node.find('rest') is not None and (node.find('rest').get('measure')=='yes' or kind=='whole' and abs(duration-meter)<1e-5)
                    if base is not None and not whole_rest:
                        written_duration=base*sum(.5**i for i in range(len(node.findall('dot'))+1))
                        modification=node.find('time-modification')
                        if modification is not None:written_duration*=num(modification,'normal-notes',1)/num(modification,'actual-notes',1)
                        tremolo=node.find('notations/ornaments/tremolo')
                        if tremolo is not None and tremolo.get('type') in ['start','stop']:written_duration/=2
                        if abs(duration-written_duration)>1e-5:errors.append(f'{track}, measure {mi+1}: {kind} note value implies {written_duration:g} beats but duration encodes {duration:g}')
                p=node.find('pitch'); written=None
                if p is not None:written={'step':p.findtext('step'),'alter':int(num(p,'alter')),'octave':int(num(p,'octave'))}
                elif node.find('rest') is None:errors.append(f'{track}, measure {mi+1}: unsupported unpitched note')
                pitch=sounding_pitch(written)
                harmonic=node.find('notations/technical/harmonic')
                harmonic_shift=node.find('play/other-play[@type="guitar-harmonic-semitones"]')
                if harmonic_shift is not None:
                    shift=int(harmonic_shift.text)
                    if harmonic is None or pitch is None or shift not in [0,12,19,24,28]:
                        raise ValueError('Harmonic playback needs a pitched harmonic and a supported explicit interval')
                    pitch+=shift
                fing=node.find('notations/technical/fingering')
                finger=None if fing is None else {'text':fing.text or '', 'placement':fing.get('placement','above'),'kind':'shift' if (fing.text or '').startswith(('-','−')) else 'ordinary'}
                e={'beat':offset+onset,'duration':duration,'pitch':pitch,'writtenPitch':written,'voice':voice,'velocity':(.82 if track=='melody' else .80) if voice==0 else .60,'fingering':finger}
                # Ossia staves show an alternative realization, not another
                # player. Validate and engrave their notes, but do not layer
                # them over the main reading in audio/MIDI.
                e['_notationOnly']=node.find('cue') is not None or staff_types.get(node.findtext('staff','1'))=='ossia'
                if e['_notationOnly']:
                    warnings.append('Ossia/cue notes retained in score; playback uses the main staff.')
                if harmonic is not None:
                    if harmonic_shift is None and harmonic.find('sounding-pitch') is None:
                        warnings.append(f'{track}, measure {mi+1}: harmonic shown; audio uses the written pitch (check sounding octave)')
                orn=node.find('notations/ornaments')
                if orn is not None:
                    names=[n.tag for n in orn if n.tag!='accidental-mark']
                    if names:warnings.append(f'{track}, measure {mi+1}: {", ".join(names)} retained in score; playback uses the principal notes')
                if is_grace:
                    grace.setdefault(voice,[]).append(e)
                else:
                    if voice in grace:
                        cluster=grace.pop(voice); borrowed=min(.25,duration/4); each=borrowed/len(cluster)
                        for k,g in enumerate(cluster):g.update(beat=e['beat']+k*each,duration=each);local.append(g)
                        e['beat']+=borrowed;e['duration']-=borrowed
                    e['_tieTypes']={t.get('type') for t in node.findall('tie')};e['_measure']=mi+1
                    local.append(e)
                    extent=max(extent,onset+duration)
                if not chord and not is_grace:previous_onset=cursor;cursor+=duration
            implicit=measure.get('implicit')=='yes'; pickup=not free_time and mi==0 and extent<meter-1e-5 and (implicit or measure.get('number')=='0')
            duration=extent if implicit or pickup or free_time else meter
            if extent>meter+1e-5 and not implicit and not free_time:errors.append(f'{track}, measure {mi+1}: {extent:g} beats exceeds {meter:g}')
            if duration<=0:errors.append(f'{track}, measure {mi+1}: empty measure')
            if extent<meter-1e-5 and not implicit and not free_time:errors.append(f'{track}, measure {mi+1}: underfilled bar ({extent:g}/{meter:g}) needs explicit rests or implicit="yes"')
            repeat_start=False;repeat_end=0;ending_stop=False
            for barline in measure.findall('barline'):
                ending=barline.find('ending')
                if ending is not None:
                    if ending.get('type')=='start':active_endings=[int(s) for s in re.findall(r'\d+',ending.get('number',''))]
                    else:ending_stop=True
                repeat=barline.find('repeat')
                if repeat is not None:
                    if repeat.get('direction')=='forward':repeat_start=True
                    else:repeat_end=int(repeat.get('times','2'))
            navigation={}
            for sound in measure.findall('.//sound'):
                for key in ['dacapo','dalsegno','tocoda','coda','segno','fine']:
                    if key in sound.attrib:navigation[key]=sound.get(key)
            info={'number':mi+1,'beat':offset,'duration':duration,'meter':meter,'timeSignature':copy.deepcopy(sig),'pickup':pickup,'repeatStart':repeat_start,'repeatEnd':repeat_end,'endings':active_endings[:],'navigation':navigation}
            if free_time:info['freeTime']=True
            if pi==0:measures.append(info)
            elif mi>=len(measures) or any(abs(info[k]-measures[mi][k])>1e-5 for k in ['beat','duration']):errors.append(f'Accompaniment measure {mi+1} is not aligned with melody')
            tracks[track].extend(local);offset+=duration
            if ending_stop:active_endings=[]
        if grace:errors.append(f'{track}: grace notes without a following main note')
        tracks[track],tie_errors=resolve_ties(tracks[track],track,measures);errors.extend(tie_errors)
        if pi and len(part.findall('measure'))!=len(measures):errors.append('Parts have different measure counts')
    if not measures:raise ValueError('Empty MusicXML score')
    # Triplet divisions followed by backup can leave a residual such as
    # -1.8e-15 at the bar start. Canonical playback must serialize a true zero,
    # not a negative event that a strict local-library importer rejects.
    for m in measures:
        for field in ['beat','duration','meter']:m[field]=round(m[field],12)
    pickup=measures[0]['duration'] if measures[0]['pickup'] else 0
    # Match the original app: bar 1 follows a negative-beat pickup bar 0.
    for i,m in enumerate(measures):m['beat']=round(m['beat']-pickup,12);m['number']=i if pickup else i+1
    for track in tracks:
        tracks[track]=[e for e in tracks[track] if not e.pop('_notationOnly',False)]
    for events in tracks.values():
        for e in events:
            e['beat']=round(e['beat']-pickup,12);e['duration']=round(e['duration'],12)
            if 'tieToBeat' in e:e['tieToBeat']=round(e['tieToBeat']-pickup,12)
        events.sort(key=lambda e:(e['beat'],e['voice']))
    # Normalize MusicXML measure numbers for click-to-seek and retain all notation.
    for part in parts:
        for i,m in enumerate(part.findall('measure')):m.set('number',str(measures[i]['number']))
        first=part.find('measure');attrs=first.find('attributes')
        if attrs is None:attrs=ET.Element('attributes');first.insert(0,attrs)
        for t in attrs.findall('transpose'):attrs.remove(t)
        trans=ET.SubElement(attrs,'transpose');ET.SubElement(trans,'diatonic').text='0';ET.SubElement(trans,'chromatic').text='0';ET.SubElement(trans,'octave-change').text='-1'
    order=repeat_order(measures)
    if any('dacapo' in m['navigation'] or 'dalsegno' in m['navigation'] for m in measures) and not any('fine' in m['navigation'] or 'tocoda' in m['navigation'] for m in measures):
        warnings.append('D.C./D.S. has no encoded Fine or coda destination: playback takes written repeats, then returns once and continues to the end. Check the source for the intended stopping point.')
    return {'tracks':tracks,'measures':measures,'playOrder':order,'pickupBeats':pickup,'measureCount':sum(not m['pickup'] for m in measures),'meter':measures[0]['meter'],'timeSignature':measures[0]['timeSignature'],'musicXml':ET.tostring(root,encoding='unicode'),'warnings':sorted(set(warnings)),'errors':errors,**({'freeTime':True} if measures[0].get('freeTime') else {})}

def repeat_order(measures):
    """Expand written repeats/endings and common D.C./D.S./coda navigation."""
    order=[];i=0;passes={};current_pass=1;jumped=False;visits={};n=len(measures)
    stack=[];targets={};fallback=0
    for j,m in enumerate(measures):
        if m['repeatStart']:stack.append(j)
        if m['repeatEnd']:
            targets[j]=stack.pop() if stack else fallback;fallback=j+1
    starts={start:end for end,start in reversed(list(targets.items()))}
    segnos={m['navigation']['segno']:j for j,m in enumerate(measures) if 'segno' in m['navigation']}
    codas={m['navigation']['coda']:j for j,m in enumerate(measures) if 'coda' in m['navigation']}
    while 0<=i<n:
        visits[i]=visits.get(i,0)+1
        if visits[i]>16 or len(order)>10000:raise ValueError('Repeat/navigation does not terminate')
        m=measures[i]
        if i in starts:current_pass=passes.get(starts[i],1)
        eligible=not m['endings'] or current_pass in m['endings']
        if eligible:order.append(m['number'])
        nav=m['navigation']
        if eligible and jumped and 'fine' in nav:break
        if eligible and jumped and 'tocoda' in nav:
            if nav['tocoda'] not in codas:raise ValueError('Missing coda destination')
            i=codas[nav['tocoda']]
            # A coda can itself be a later numbered ending (e.g. a third
            # ending reached only after D.C.). Its explicit destination wins
            # over the first-pass counter used on the no-repeats return.
            if measures[i]['endings']:current_pass=measures[i]['endings'][0]
            continue
        if m['repeatEnd'] and not jumped:
            times=m['repeatEnd'];p=passes.get(i,1)
            if p<times:
                passes[i]=p+1;current_pass=p+1;target=targets[i]
                for inner in list(passes):
                    if target<=inner<i:passes.pop(inner)
                i=target;continue
            # Keep current pass for a second ending immediately after the repeat.
        if eligible and not jumped and ('dacapo' in nav or 'dalsegno' in nav):
            if 'dalsegno' in nav and nav['dalsegno'] not in segnos:raise ValueError('Missing segno destination')
            i=0 if 'dacapo' in nav else segnos[nav['dalsegno']];jumped=True;current_pass=1;passes={};continue
        if not m['endings'] and not m['repeatEnd'] and i>0 and measures[i-1]['endings']:current_pass=1
        i+=1
    return order

def canonical(result,job):
    if not 0<=result['confidence']<=1:raise ValueError('Confidence must be between 0 and 1')
    parsed=parse_score(result['musicxml'],result['arrangement'])
    if parsed['errors']:raise ValueError('; '.join(parsed['errors']))
    if result['confidence']<.95:parsed['warnings'].append(f'Transcription confidence {result["confidence"]:.0%}; check the source before relying on this score')
    return {'schemaVersion':3,'id':job['id'],'number':job['number'],'displayNumber':job['label'],'sortOrder':job['sortOrder'],'title':result.get('title') or job['title'],'subtitle':job['kind'].title(),'bookId':'guitar-studies','key':result['key'],'arrangement':result['arrangement'],'defaultTempo':80,'systems':[], 'sourcePages':job['pages'],'sourceImages':job.get('sourceImages',[]),'notation':{'staffCount':1 if result['arrangement']=='solo' else 2,'soundingOctaveShift':-1,'slurs':[],'beams':[]},'quality':{'status':'validated','confidence':result['confidence'],'issues':sorted(set(result['issues']+parsed.pop('warnings'))),'provenance':'GPT-6.2 Sol; machine-validated import, not a complete manual score audit'},**{k:v for k,v in parsed.items() if k!='errors'}}

def validate_import(ex):
    try:
        p=parse_score(ex['musicXml'],ex['arrangement']);errors=p['errors']
        # Older libraries stored raw floating-point triplet arithmetic. Accept
        # sub-nanobeat serialization noise, while keeping pitches, voices and
        # all other musical fields exact.
        def same(a,b,key=None):
            if isinstance(a,dict) and isinstance(b,dict):return a.keys()==b.keys() and all(same(v,b[k],k) for k,v in a.items())
            if isinstance(a,list) and isinstance(b,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
            if key in ['beat','duration','meter','pickupBeats'] and isinstance(a,(int,float)) and isinstance(b,(int,float)):return abs(a-b)<1e-9
            return a==b
        def ordered(tracks):return {k:sorted(events,key=lambda e:(round(e['beat'],9),e['voice'])) for k,events in tracks.items()}
        if not same(ordered(p['tracks']),ordered(ex['tracks'])):errors.append('Playback differs from the canonical MusicXML')
        for field in ['measureCount','pickupBeats','measures','playOrder']:
            if not same(p[field],ex[field],field):errors.append('MusicXML-derived '+field+' differs')
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]*',ex['id']):errors.append('Unsafe id')
        return errors
    except (ValueError,KeyError,TypeError,ET.ParseError,IndexError) as e:return [str(e)]
