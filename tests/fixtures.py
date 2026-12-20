"""Synthetic projects and audio. Never imported by the normal app."""
import time, json, math, struct, wave
from types import SimpleNamespace

def plan():

    def line(i, text, role='narrator', par=1):
        return dict(id=f'{i:03}-01', text=text, source=text, role=role, par=par, gap=0.15)
    return dict(title='The Night Crossing', schema_version=1, chapters={'1': dict(clips=[line(1, 'The fog lifted above the inlet.'), line(2, 'Are we there?', 'iris', 2), line(3, 'she asked.', par=2), line(4, 'Nearly.', 'rowan', 3), line(5, '…', par=4)]), '2': dict(clips=[line(1, 'Beyond the shore, the light returned.'), line(2, 'Look!', 'iris', 2)])})

def tone(path, sec=1.4, hz=330):
    path.parent.mkdir(exist_ok=True, parents=True)
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, 24000, 0, 'NONE', 'not compressed'))
        w.writeframes(b''.join((struct.pack('<h', int(4000 * math.sin(i * hz * math.pi / 12000))) for i in range(round(sec * 24000)))))

def legacy(s):
    d = plan()
    for r in ['iris', 'rowan', 'narrator']:
        v = s.ROOT / 'voices' / r
        tone(v / 'reference.wav', 1.5)
        (v / 'reference.txt').write_text('The fog lifted.')
    s.PLAN.write_text(json.dumps(d))
    b = s.book
    for n, ch in d['chapters'].items():
        items = ch['clips']
        refs = {r: (str(s.ROOT / 'voices' / r / 'reference.wav'), 'The fog lifted.') for r in ['iris', 'rowan', 'narrator']}
        base, sig = b.make_base(int(n), items, refs, SimpleNamespace(mode='original', attention='sdpa'))
        for x in items:
            path = base / (x['id'] + '.wav')
            if x['role'] == 'iris':
                path = base / 'takes' / 'bad.wav'
                tone(path)
                (base / 'attempts.jsonl').write_text(json.dumps(dict(item=x, reason='transcript mismatch', heard='Where?', take=path.name)) + '\n')
            else:
                if x['text'] == '…':
                    b.write_pcm(path, bytes(7200))
                else:
                    tone(path)
                b.save_json(path.with_suffix('.json'), dict(item=x, hash=b.digest(b.read_pcm(path)), heard=x['text']))
    return base
