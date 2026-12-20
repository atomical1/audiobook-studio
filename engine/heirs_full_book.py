#!/usr/bin/env python3
"""Full-book renderer for the personal audiobook project.
Put this file and Heirs_of_the_Force_Full_Voice_Script.json in ~/audiobook-project.
Run with --plan before rendering. Existing chapters/voice references are not overwritten.
Default attention is SDPA; use FlashAttention only after verifying the installation.
"""
import argparse, difflib, hashlib, json, multiprocessing as mp, os, re, subprocess, time, wave
from collections import Counter
from functools import partial
from pathlib import Path
from studio_platform import lock_exclusive, CONSOLE_FLAGS
import numpy as np

ROOT = Path(__file__).resolve().parent
MODEL = 'Qwen/Qwen3-TTS-12Hz-1.7B-Base'
DESIGN_MODEL = 'Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign'
ASR = 'openai/whisper-base.en'
# The original Studio 1.2 renderer digest is the compatibility ID for this
# speech pipeline. Keep it stable across packaging, OS and line-ending changes.
# Assign a new ID when generation semantics change incompatibly.
RENDERER = '29cbb236048b63419f97530eca77aefeef686d1af72da839770973e7beff213b'
RATE = 24000
OUT = ROOT / 'output' / 'heirs_full_book'
VOICE_SCRIPT = ROOT / 'Heirs_of_the_Force_Full_Voice_Script.json'
ALIASES = {'tenel_ka': ('tenel_ka','tenelka','tenel'), 'luke': ('luke','luke_skywalker'),
           'han': ('han','han_solo'), 'em_teedee': ('em_teedee','emteedee','mt_droid'), 'qorl': ('qorl',), 'tionne': ('tionne',)}

def model_source(model_id):
    """Resolve local model files without changing model IDs in project metadata."""
    folder = os.environ.get('STUDIO_MODELS')
    if not folder:
        return model_id
    path = Path(folder).expanduser().resolve() / model_id.rsplit('/', 1)[-1]
    if not path.is_dir():
        raise FileNotFoundError(f'Model directory missing: {path}')
    return str(path)


def digest(data):
    return hashlib.sha256(data).hexdigest()

def words(s):
    s = s.replace('long be fore the twins','long before the twins')
    s = s.lower().replace('’', "'").replace("'", "")
    return re.findall(r"[a-z0-9]+",re.sub(r"\b4\b","four",s))

def read_pcm(p):
    with wave.open(str(p),'rb') as w:
        if (w.getnchannels(),w.getframerate(),w.getsampwidth())!=(1,RATE,2):
            raise ValueError('Expected mono 24 kHz 16-bit PCM')
        data=w.readframes(w.getnframes())
        if not data or len(data)!=2*w.getnframes(): raise ValueError('Truncated WAV')
    return data

def write_pcm(p,data):
    tmp=p.with_suffix('.tmp.wav')
    with wave.open(str(tmp),'wb') as w:
        w.setparams((1,2,RATE,0,'NONE','not compressed'))
        w.writeframes(data)
    tmp.replace(p)

def save_json(p,obj):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')
    tmp.replace(p)

def audio_pcm(samples,sr):
    a=np.asarray(samples,dtype=np.float32).reshape(-1)
    if sr!=RATE or len(a)<0.1*RATE or not np.all(np.isfinite(a)) or np.max(abs(a))<0.001:
        raise ValueError('Invalid or silent audio')
    # Retain a natural margin around speech. Avoid abrupt joins.
    active=np.flatnonzero(abs(a)>max(0.0005,np.max(abs(a))*0.002))
    a=a[max(0,active[0]-1440):active[-1]+2160].copy()
    if len(a)<2400: raise ValueError('Too little active audio')
    a/=max(1.0,float(np.max(abs(a)))/0.98)
    fade=np.linspace(0,1,96)
    a[:96]*=fade
    a[-96:]*=fade[::-1]
    return np.rint(a*32767).astype('<i2').tobytes()

def worker(conn,refs,mode,attention="sdpa"):
    try:
        import torch
        from qwen_tts import Qwen3TTSModel
        if not torch.cuda.is_available(): raise RuntimeError('CUDA unavailable in active Python environment')
        model=Qwen3TTSModel.from_pretrained(model_source(MODEL),device_map='cuda:0',dtype=torch.bfloat16,attn_implementation=attention)
        conn.send(('ready',torch.cuda.get_device_name(0)))
        prompts={}
        while True:
            job=conn.recv()
            if job is None: break
            role,text,seed,path,seconds=job
            if role not in prompts:
                ref,script=refs[role]
                prompts[role]=model.create_voice_clone_prompt(ref_audio=ref,
                    ref_text=script if mode=='original' else None,x_vector_only_mode=mode=='embedding')
            torch.manual_seed(seed)
            deadline=time.monotonic()+seconds
            def check_time(*_):
                if time.monotonic()>deadline: raise TimeoutError('Speech generation exceeded time budget')
            talker=getattr(getattr(model,'model',None),'talker',None)
            hook=talker.register_forward_hook(check_time) if talker is not None else None
            try:
                with torch.inference_mode():
                    wavs,sr=model.generate_voice_clone(text=text,language='English',non_streaming_mode=False,
                        voice_clone_prompt=prompts[role],temperature=0.75,top_p=0.95,repetition_penalty=1.05)
                data=audio_pcm(wavs[0],sr)
                write_pcm(Path(path),data)
                conn.send(('ok',len(data)/2/RATE))
            except (TimeoutError,ValueError) as e:
                conn.send(('retry',str(e)))
            finally:
                if hook is not None: hook.remove()
    except (KeyboardInterrupt,EOFError,BrokenPipeError): pass
    except Exception:
        import traceback
        conn.send(('fatal',traceback.format_exc()))
    finally: conn.close()

class Engine:
    def __init__(self,refs,mode,target=worker):
        self.refs,self.mode,self.target=refs,mode,target
        self.proc=self.pipe=None
    def close(self,force=False):
        if self.proc is None:return
        if not force and self.proc.is_alive():
            try:self.pipe.send(None)
            except (OSError,EOFError):pass
            self.proc.join(5)
        if self.proc.is_alive():
            self.proc.terminate()
            self.proc.join(4)
        if self.proc.is_alive():
            self.proc.kill()
            self.proc.join(5)
        if self.proc.is_alive():raise RuntimeError('Worker failed to exit')
        self.proc.join()
        self.proc.close()
        self.pipe.close()
        self.proc=self.pipe=None
    def run(self,job,grace=20):
        if self.proc is None:
            ctx=mp.get_context('spawn')
            self.pipe,child=ctx.Pipe()
            self.proc=ctx.Process(target=self.target,args=(child,self.refs,self.mode))
            self.proc.start()
            child.close()
            if not self.pipe.poll(300):raise RuntimeError('Qwen model load timed out')
            msg,value=self.pipe.recv()
            if msg!='ready':raise RuntimeError(value)
            print('Qwen ready on',value,flush=True)
        try:
            self.pipe.send(job)
            if not self.pipe.poll(job[-1]+grace):
                self.close(force=True)
                return 'retry','Unresponsive worker stopped'
            kind,value=self.pipe.recv()
        except (EOFError,OSError):
            self.close(force=True)
            return 'retry','Worker exited unexpectedly'
        if kind=='fatal':raise RuntimeError(value)
        return kind,value

def recognizer(device='gpu'):
    import torch
    if device=='gpu' and not torch.cuda.is_available():
        raise SystemExit('Whisper needs CUDA. Check your virtual environment or use --whisper cpu for verification.')

    from transformers import pipeline
    gpu=device=='gpu'
    print('Loading Whisper on',device.upper(),flush=True)
    asr=pipeline('automatic-speech-recognition',model=model_source(ASR),device=0 if gpu else -1)
    actual=next(asr.model.parameters()).device
    if actual.type!=('cuda' if gpu else 'cpu'):
        raise RuntimeError(f'Unexpected Whisper device {actual}')
    print('Whisper ready on',torch.cuda.get_device_name(0) if gpu else 'CPU',actual,flush=True)
    def hear(p):
        raw=subprocess.check_output(['ffmpeg','-nostdin','-loglevel','error','-i',str(p),'-ac','1','-ar','16000','-f','f32le','-'], creationflags=CONSOLE_FLAGS)
        audio=np.frombuffer(raw,dtype='<f4').copy()
        if len(audio)>30*16000: raise ValueError(f'{p} exceeds 30 seconds')
        if len(audio)<32000:audio=np.pad(audio,(3200,32000-len(audio)))
        return asr(audio,generate_kwargs={'do_sample':False})['text'].strip()
    return hear

def similarity(expected,actual):
    def normalize(s):
        a=' '.join(words(s))
        a=re.sub(r'\bjasons\b','jacens',a)
        for x,y in [('jason','jacen'),('jaina','jana'),('jaya','jana'),('rayner','raynar'),('yav in','yavin')]:
            a=re.sub(r'\b'+x+r'\b',y,a)
        return a.replace(' ','')
    return difflib.SequenceMatcher(None,normalize(expected),normalize(actual),autojunk=False).ratio()

def grade(item,sec,heard):
    n=len(words(item['text']))
    if sec<max(0.14,n*0.15) or sec>max(3.2,n*0.69+1.5):return 'unusual duration'
    if not words(heard):return 'no speech detected'
    if similarity(item['text'],heard)<(0.65 if n<=3 else 0.84):return 'transcript mismatch'
    if abs(len(words(heard))-n)>max(1,n*0.25):return 'word count mismatch'
    return ''

def cached(base,item):
    f=base/(item['id']+'.wav')
    try:
        meta=json.loads(f.with_suffix('.json').read_text(encoding='utf8'))
        return meta.get('item')==item and meta.get('hash')==digest(read_pcm(f))
    except (OSError,ValueError,TypeError,EOFError,wave.Error):return False

def assemble(base,items,name,extra_ms=150):
    if not items or not all(cached(base,x) for x in items):raise RuntimeError('Missing or changed audio. Assembly stopped.')
    data=bytearray()
    timings=[]
    for i,x in enumerate(items):
        stamp=len(data)/2/RATE
        timings.append(f"{stamp:.3f}\t{x['id']}\t{x['role']}\t{x['text']}")
        data.extend(read_pcm(base/(x['id']+'.wav')))
        if i+1<len(items):
            gap=x['gap']
            if items[i+1]['role'] != x['role']:
                gap += extra_ms/1000
            data.extend(bytes(2*round(RATE*gap)))
    write_pcm(base/(name+'.wav'),data)
    (base/(name+'_timing.tsv')).write_text('\n'.join(timings),encoding='utf8')
    print('Saved',base/(name+'.wav'),flush=True)

def render(base,items,engine,hear,timeout,redo):
    failed=[]
    for i,x in enumerate(items,1):
        key=x['id']
        print(f"[{i}/{len(items)}] {key} {x['role']}",flush=True)
        if key not in redo and cached(base,x):
            print('  verified cache',flush=True)
            continue
        f=base/(key+'.wav')
        if f.exists():
            f.replace(base/'takes'/(key+'-previous-'+str(time.time_ns())+'.wav'))
        for attempt in range(3):
            seed=int.from_bytes(os.urandom(4),'big')
            p=base/'takes'/f'{key}-{time.time_ns()}.wav'
            now=time.monotonic()
            kind,detail=engine.run((x['role'],x['text'],seed,str(p),timeout))
            elapsed=time.monotonic()-now
            verify=0.0
            heard=''
            if kind=='ok':
                sec=len(read_pcm(p))/2/RATE
                if sec<29:
                    start=time.perf_counter()
                    heard=hear(p)
                    verify=time.perf_counter()-start
                reason=grade(x,sec,heard)
            else:
                reason=str(detail)
                sec=0
            record=dict(item=x,seed=seed,verification_seconds=verify,elapsed=elapsed,seconds=sec,heard=heard,reason=reason,take=p.name)
            with (base/'attempts.jsonl').open('a',encoding='utf8') as log:
                print(json.dumps(record,ensure_ascii=False),file=log)
            print(f"  Take {attempt+1} | {elapsed:.1f}s Qwen | {verify:.2f}s verification | {sec:.1f}s audio | {reason or 'passed'}",flush=True)
            if not reason:
                record['hash']=digest(read_pcm(p))
                p.replace(f)
                save_json(f.with_suffix('.json'),record)
                break
            if heard:print('  Heard:',heard,flush=True)
            if p.exists():print('  Review file:',p.name,flush=True)
        else:
            failed.append(key)
            print('  Needs review:',x['text'],flush=True)
            if len(failed)>=3:break
    if failed:raise SystemExit('No new assembly. Review failed IDs '+', '.join(failed)+' in '+str(base/'attempts.jsonl'))

def reuse(base,items,previous):
    count=0
    for item in items:
        if cached(base,item):continue
        for folder in previous:
            if not cached(folder,item):continue
            f=folder/(item['id']+'.wav')
            meta=json.loads(f.with_suffix('.json').read_text(encoding='utf8'))
            data=read_pcm(f)
            if meta.get('item')!=item or meta.get('hash')!=digest(data):continue
            write_pcm(base/f.name,data)
            save_json(base/f.with_suffix('.json').name,meta)
            count+=1
            break
    return count

# Original audition material, not dialogue from the novel. A/B/C share identical words.
AUDITIONS = {
    'han': (
        "Look, this old ship has gotten us out of worse trouble than this. Give me a minute with the controls. We'll get there, and then you can tell me all about it.",
        ["A confident middle-aged male adventure pilot, warm mid-low register, lightly weathered, dry humor and easy American cadence. A restrained smile beneath his words.",
         "A middle-aged male pilot, leaner resonant mid-register, informal American diction, quick wit and a quietly protective warmth; relaxed until a decision is needed.",
         "A rugged middle-aged male freighter captain, low baritone with a subtle gravelly edge, plainspoken, affectionate and self-assured, not theatrical."]),
    'em_teedee': (
        "Oh, goodness. I believe there has been a misunderstanding. If you would kindly turn me around, I could take a much more accurate reading. Thank you very much.",
        ["A small, precise male-sounding translator droid, light bright upper-middle register, refined English accent, conscientious and mildly flustered. Slight mechanical regularity without harsh effects.",
         "A fussy, polite male-presenting translator droid, clear higher-mid tenor, crisp English diction, quick nervous reactions and fastidious pauses. Keep every word intelligible.",
         "A formal miniature service droid with a slightly nasal mid-high register, cultivated English articulation, delicate comic timing and genuine concern. No heavy distortion."]),
    'tionne': (
        "Every student learns in a different way. Listen to the story, and take from it what you need. When we meet again tomorrow, you may discover something you did not notice today.",
        ["A composed adult female teacher, clear warm mezzo, melodic but natural speech, gentle curiosity and quiet wisdom. Neutral English accent, intimate delivery.",
         "A kind adult female scholar, soft resonant alto, thoughtful pacing, precise diction and a reassuring smile. Understated musical cadence.",
         "An expressive adult female historian, light clear middle register, serene authority, gentle humor and an unforced conversational rhythm."]),
    'qorl': (
        "I have been waiting for a very long time. There was a mission, and I was given orders. Until I hear otherwise, I will see it through. That is all you need to know.",
        ["A weathered older male soldier, dry low baritone, controlled and terse, a rough edge from years speaking rarely; disciplined pauses and contained tension.",
         "A gruff older male military survivor, mid-low speaking register, quiet scratchy texture and deliberate words. Restrained emotion, not a growling caricature.",
         "A gaunt older male officer, clipped consonants, lean dark tenor, formal phrasing and a brittle intensity beneath the calm. Clear natural speech."]),
}
STYLE = " Original close-miked audiobook acting; realistic human-like connected speech, no music, dry studio audio, clear words and natural pacing."


def load_plans():
    if not VOICE_SCRIPT.is_file():
        raise SystemExit(f'Missing {VOICE_SCRIPT.name}. Put both downloaded files in the same folder.')
    data=json.loads(VOICE_SCRIPT.read_text(encoding='utf-8-sig'))
    if data.get('schema_version')!=1:
        raise SystemExit('Unexpected script schema')
    plans={int(k):v['clips'] for k,v in data['chapters'].items()}
    if set(plans)!=set(range(1,23)):
        raise SystemExit('Expected exactly chapters 1 through 22')
    for n,items in plans.items():
        ids=set()
        for x in items:
            if set(x)!= {'id','par','role','source','text','gap'} or not re.fullmatch(r'\d{3,}-\d{2,}',x['id']) or x['id'] in ids:
                raise SystemExit(f'Invalid clip in chapter {n}')
            if not re.fullmatch(r'[a-z][a-z_]*',x['role']) or not x['text'].strip() or not 0<=x['gap']<=5:
                raise SystemExit(f'Invalid clip text/role/gap in chapter {n}')
            ids.add(x['id'])
        if not ids:raise SystemExit(f'Empty chapter {n}')
    return plans


def reference_dir(role):
    for name in ALIASES.get(role,(role,)):
        d=ROOT/'voices'/name
        if (d/'reference.wav').is_file() and (d/'reference.txt').is_file():return d
    return None


def references(roles):
    import soundfile as sf
    missing=[r for r in sorted(roles) if reference_dir(r) is None]
    if missing:
        raise SystemExit('Missing complete approved reference.wav / reference.txt pair(s): '+', '.join(missing)
                         +'\nRun --check-voices or --auditions. No chapter audio was changed.')
    refs={}
    for r in sorted(roles):
        d=reference_dir(r); f=d/'reference.wav'; t=d/'reference.txt'
        a,sr=sf.read(f,dtype='float32')
        transcript=t.read_text(encoding='utf-8-sig').strip()
        if a.ndim!=1 or not .5<=len(a)/sr<=29 or not np.isfinite(a).all() or np.max(abs(a))<.001 or not transcript:
            raise SystemExit('Check mono reference WAV (0.5–29s) and exact transcript: '+str(d))
        refs[r]=(str(f),transcript)
    return refs


def voice_hash(ref):
    f,text=ref
    return digest(Path(f).read_bytes()+b'\x00'+text.encode('utf8'))


def make_base(number,items,refs,a):
    # Include reference content and generation options, not unrelated chapters.
    signature={'model':MODEL,'mode':a.mode,'attention':a.attention,
               'renderer':RENDERER,'clips':items,
               'voice_hashes':{r:voice_hash(refs[r]) for r in sorted({x['role'] for x in items})}}
    key=digest(json.dumps(signature,sort_keys=True,ensure_ascii=False).encode())[:16]
    base=OUT/f'chapter_{number:02d}'/(a.attention+'-'+key)
    (base/'takes').mkdir(parents=True,exist_ok=True)
    save_json(base/'plan.json',items)
    save_json(base/'signature.json',signature)
    return base,signature


def reuse_matching_voices(base,items,signature):
    """Only reuse exact-plan, exact-reference, same-settings verified clips."""
    count=0
    for sibling in sorted(base.parent.iterdir()):
        if sibling==base or not sibling.is_dir():continue
        try: old=json.loads((sibling/'signature.json').read_text(encoding='utf8'))
        except (OSError,ValueError):continue
        if any(old.get(k)!=signature[k] for k in ('model','mode','attention','renderer')):continue
        exact=[x for x in items if old.get('voice_hashes',{}).get(x['role'])==signature['voice_hashes'][x['role']]]
        count+=reuse(base,exact,[sibling])
    return count


def approve_take(base,items,take):
    if take!=Path(take).name or not take.endswith('.wav'):raise SystemExit('Supply the rejected take filename only')
    log=base/'attempts.jsonl'
    if not log.is_file():raise SystemExit('No attempts log for this chapter configuration')
    rec=next((r for r in map(json.loads,log.read_text(encoding='utf8').splitlines()) if r.get('take')==take),None)
    if not rec or not rec.get('reason') or rec.get('item') not in items:raise SystemExit('Not a logged rejected take')
    item=rec['item']
    if cached(base,item):raise SystemExit('An accepted clip already exists; use --redo if you truly want a different take.')
    pcm=read_pcm(base/'takes'/take)
    rec.update(hash=digest(pcm),approved_by_listener=True)
    path=base/(item['id']+'.wav')
    write_pcm(path,pcm);save_json(path.with_suffix('.json'),rec)
    print('Accepted',item['id'],flush=True)


def design_worker(conn,refs,mode,attention='sdpa'):
    try:
        import torch
        from qwen_tts import Qwen3TTSModel
        if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable')
        model=Qwen3TTSModel.from_pretrained(model_source(DESIGN_MODEL),device_map='cuda:0',dtype=torch.bfloat16,attn_implementation=attention)
        conn.send(('ready',torch.cuda.get_device_name(0)))
        while True:
            job=conn.recv()
            if job is None:break
            role,option,seed,path,timeout=job
            text,directions=AUDITIONS[role]
            torch.manual_seed(seed)
            with torch.inference_mode():
                wavs,sr=model.generate_voice_design(text=text,language='English',instruct=directions[option]+STYLE)
            try:
                raw=audio_pcm(wavs[0],sr);write_pcm(Path(path),raw)
                conn.send(('ok',len(raw)/2/RATE))
            except ValueError as exc:conn.send(('retry',str(exc)))
    except (KeyboardInterrupt,EOFError,BrokenPipeError):pass
    except Exception:
        import traceback
        conn.send(('fatal',traceback.format_exc()))
    finally:conn.close()


def audition(roles,a):
    hear=recognizer(a.whisper)
    engine=Engine({},'original',target=partial(design_worker,attention=a.attention))
    stamp=OUT/'auditions'/(a.attention+'-'+digest(json.dumps(AUDITIONS,ensure_ascii=False,sort_keys=True).encode())[:12])
    failures=[]
    try:
        for role in roles:
            text,directions=AUDITIONS[role]
            ready=[]
            for idx,letter in enumerate('ABC'):
                d=stamp/role/letter;d.mkdir(parents=True,exist_ok=True)
                f=d/'reference.wav';t=d/'reference.txt'
                meta=d/'reference.json'
                sig={'text':text,'direction':directions[idx]+STYLE,'model':DESIGN_MODEL,'attention':a.attention}
                try:
                    prior=json.loads(meta.read_text(encoding='utf8'))
                    if prior['signature']==sig and prior['hash']==digest(read_pcm(f)) and t.read_text(encoding='utf8').strip()==text:
                        ready.append((letter,f));continue
                except (OSError,ValueError,KeyError,wave.Error,EOFError):pass
                for attempt in range(3):
                    seed=int.from_bytes(os.urandom(4),'big'); p=d/f'take-{time.time_ns()}.wav'
                    print(f'Audition {role} {letter} take {attempt+1}',flush=True)
                    kind,detail=engine.run((role,idx,seed,str(p),a.timeout))
                    if kind!='ok':print(detail,flush=True);continue
                    pcm=read_pcm(p);sec=len(pcm)/2/RATE;heard=hear(p) if sec<29 else ''
                    reason=grade({'text':text},sec,heard)
                    print(f'{sec:.1f}s | {reason or "passed"} | {heard}',flush=True)
                    if reason:continue
                    p.replace(f);t.write_text(text+'\n',encoding='utf8')
                    save_json(meta,{'signature':sig,'hash':digest(pcm),'heard':heard,'seed':seed})
                    ready.append((letter,f));break
                else:failures.append(role+':'+letter)
            if ready:
                group=stamp/role
                write_pcm(group/'Compare.wav',bytes(2*RATE).join(read_pcm(f) for _,f in ready))
                (group/'Compare_order.txt').write_text('Order: '+', '.join(x[0] for x in ready)+'\n',encoding='utf8')
                print('Listen:',group/'Compare.wav',flush=True)
    finally:engine.close()
    print('Auditions saved in',stamp,flush=True)
    print('Choose a letter per character, then copy only its reference.wav and reference.txt into voices/<role>/. Existing references were not changed.')
    if failures:raise SystemExit('Needs more takes: '+', '.join(failures)+'. Rerun the same command to resume.')


def benchmark(items,refs,a):
    """Paired, same-seed benchmark, separate from production. Failures remain visible."""
    count=min(a.benchmark_count,len(items))
    indices=[round(i*(len(items)-1)/max(1,count-1)) for i in range(count)]
    selected=[items[i] for i in indices];warm=selected[0]
    out=OUT/'benchmark'/str(time.time_ns());out.mkdir(parents=True)
    hear=recognizer(a.whisper)
    results={}
    for backend in ('sdpa','flash_attention_2'):
        folder=out/backend;folder.mkdir()
        engine=Engine(refs,a.mode,target=partial(worker,attention=backend))
        rows=[]
        try:
            kind,detail=engine.run((warm['role'],warm['text'],42,str(folder/'warmup.wav'),a.timeout))
            if kind!='ok':raise RuntimeError('Warm-up failed: '+str(detail))
            for i,x in enumerate(selected):
                p=folder/(x['id']+'.wav')
                start=time.perf_counter()
                kind,detail=engine.run((x['role'],x['text'],1000+i,str(p),a.timeout))
                gen=time.perf_counter()-start;seconds=0;vs=0;heard=''
                if kind=='ok':
                    seconds=len(read_pcm(p))/2/RATE
                    if seconds<29:
                        start=time.perf_counter();heard=hear(p);vs=time.perf_counter()-start
                    reason=grade(x,seconds,heard)
                else:reason=str(detail)
                row={'id':x['id'],'seed':1000+i,'role':x['role'],'qwen_seconds':gen,'verification_seconds':vs,
                     'audio_seconds':seconds,'heard':heard,'reason':reason}
                rows.append(row)
                save_json(folder/'results.json',rows)
                print(f'{backend} {i+1}/{count} | {gen:.2f}s | {seconds:.2f}s audio | {reason or "passed"}',flush=True)
            results[backend]=rows
        except Exception as exc:
            print(backend,'could not finish:',exc,flush=True)
            results[backend]={'error':str(exc),'partial':rows}
        finally:engine.close()
    summary={}
    for backend,rows in results.items():
        if not isinstance(rows,list):summary[backend]=rows;continue
        passing=[r for r in rows if not r['reason']]
        summary[backend]={'clips':len(rows),'passed':len(passing),'qwen_seconds':sum(r['qwen_seconds'] for r in rows),
                          'verification_seconds':sum(r['verification_seconds'] for r in rows),
                          'accepted_audio_seconds':sum(r['audio_seconds'] for r in passing)}
    save_json(out/'summary.json',summary)
    print(json.dumps(summary,indent=2),'\nSaved',out,flush=True)
    print('Compare pass rates and listen to matching clips before choosing a backend. Benchmark clips never enter production caches.')


def parse_chapters(values):
    result=[]
    for v in values or []:
        if re.fullmatch(r'\d+',v):result.append(int(v))
        elif re.fullmatch(r'\d+-\d+',v):
            a,b=map(int,v.split('-'))
            if a>b:raise ValueError('Reversed chapter range')
            result.extend(range(a,b+1))
        else:raise ValueError('Use chapter numbers or ranges like 4-22')
    if len(result)!=len(set(result)) or any(x not in range(1,23) for x in result):
        raise ValueError('Choose distinct chapters from 1 to 22')
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--chapter',nargs='+',metavar='N',help='Chapter numbers or ranges, e.g. 2 3 or 4-22')
    ap.add_argument('--all',action='store_true',help='Explicitly select all 22 chapters (not automatic)')
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--plan',action='store_true',help='Print counts without loading any model')
    group.add_argument('--check-voices',action='store_true',help='List approved voice reference pairs')
    group.add_argument('--benchmark',action='store_true',help='Compare paired SDPA and FlashAttention samples')
    group.add_argument('--auditions',nargs='*',choices=sorted(AUDITIONS),help='Create A/B/C choices for missing later characters; specify roles or omit to audition all four')
    group.add_argument('--approve',metavar='TAKE.wav',help='After listening, accept a rejected take for a single selected chapter')
    ap.add_argument('--benchmark-count',type=int,default=20)
    ap.add_argument('--attention',choices=['sdpa','flash_attention_2'],default='sdpa')
    ap.add_argument('--whisper',choices=['gpu','cpu'],default='gpu')
    ap.add_argument('--mode',choices=['original','embedding'],default='original')
    ap.add_argument('--timeout',type=int,default=60)
    ap.add_argument('--pause-ms',type=int,default=150)
    ap.add_argument('--redo',nargs='+',default=[],help='Clip IDs to redo (one chapter)')
    ap.add_argument('--reuse-from',type=Path,help='Explicit approved earlier clip folder (one chapter; exact clip metadata required)')
    a=ap.parse_args()
    if a.all and a.chapter:ap.error('Choose --all or --chapter, not both.')
    try:numbers=list(range(1,23)) if a.all else parse_chapters(a.chapter)
    except ValueError as e:ap.error(str(e))
    if not 0<=a.pause_ms<=5000 or a.timeout<10 or not 1<=a.benchmark_count<=100:ap.error('Invalid pause, timeout or benchmark count')
    if (a.approve or a.redo or a.reuse_from) and len(numbers)!=1:ap.error('Select exactly one chapter for approval, redo or explicit reuse')
    if (a.redo or a.reuse_from) and (a.plan or a.check_voices or a.benchmark or a.auditions is not None or a.approve):ap.error('Use editing options only with normal rendering')
    plans=load_plans()
    if a.plan or a.check_voices or (not numbers and not a.benchmark and a.auditions is None):
        numbers=numbers or list(plans)
        roles=set()
        for n in numbers:
            items=plans[n];roles.update(x['role'] for x in items)
            print(f'Chapter {n:02d}: {len(items):3d} clips | '+', '.join(sorted({x['role'] for x in items})))
        print('Total:',sum(len(plans[n]) for n in numbers),'clips')
        if a.check_voices:
            for r in sorted(roles):print(r, reference_dir(r) or 'MISSING (approved WAV + TXT)')
        return
    if a.benchmark:
        numbers=numbers or [1]
        if len(numbers)!=1:ap.error('Select one chapter for the benchmark')
    if a.auditions is not None and numbers:ap.error('Use auditions without chapter selection')
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'render.lock').open('a') as lock:
        try:lock_exclusive(lock)
        except BlockingIOError:raise SystemExit('Another full-book render or audition is active')
        if a.auditions is not None:
            audition(a.auditions or list(AUDITIONS),a)
            return
        roles={x['role'] for n in numbers for x in plans[n]}
        refs=references(roles)
        if a.benchmark:
            benchmark(plans[numbers[0]],refs,a);return
        if a.redo and set(a.redo)-{x['id'] for x in plans[numbers[0]]}:ap.error('Unknown clip ID')
        engine=None;hear=None
        try:
            for n in numbers:
                items=plans[n];base,sig=make_base(n,items,refs,a)
                print(f'Chapter {n:02d} output:',base,flush=True)
                if a.approve:
                    approve_take(base,items,a.approve);return
                copied=reuse_matching_voices(base,items,sig)
                if a.reuse_from:
                    if not a.reuse_from.is_dir():raise SystemExit('Explicit approved clip folder not found')
                    # The listener explicitly selects this prior performance.
                    copied+=reuse(base,items,[a.reuse_from.resolve()])
                if copied:print('Reused',copied,'verified clips',flush=True)
                name=f'Heirs_Chapter_{n:02d}_pause_{a.pause_ms}ms'
                pending=any(x['id'] in a.redo or not cached(base,x) for x in items)
                if pending:
                    if hear is None:
                        hear=recognizer(a.whisper)
                        for role,(f,text) in refs.items():
                            heard=hear(f)
                            print(role,'reference:',heard,flush=True)
                            if a.mode=='original' and similarity(text,heard)<.72:
                                raise SystemExit('Check reference transcript for '+role)
                        engine=Engine(refs,a.mode,target=partial(worker,attention=a.attention))
                    render(base,items,engine,hear,a.timeout,set(a.redo))
                assemble(base,items,name,a.pause_ms)
                print(f'Finished {n:02d}. Review before moving to music.',flush=True)
        finally:
            if engine:engine.close()


if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:raise SystemExit('Interrupted. Run the same command to resume completed clips.')
