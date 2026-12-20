"""Synthetic projects and audio. Never imported by the normal app."""
import json, math, struct, wave

def plan():

    def line(i, text, role='narrator', par=1):
        return dict(id=f'{i:03}-01', text=text, source=text, role=role, par=par, gap=0.15)
    return dict(title='The Night Crossing', schema_version=1, chapters={'1': dict(clips=[line(1, 'The fog lifted above the inlet.'), line(2, 'Are we there?', 'iris', 2), line(3, 'she asked.', par=2), line(4, 'Nearly.', 'rowan', 3), line(5, '…', par=4)]), '2': dict(clips=[line(1, 'Beyond the shore, the light returned.'), line(2, 'Look!', 'iris', 2)])})

def tone(path, sec=1.4, hz=330):
    path.parent.mkdir(exist_ok=True, parents=True)
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, 24000, 0, 'NONE', 'not compressed'))
        w.writeframes(b''.join((struct.pack('<h', int(4000 * math.sin(i * hz * math.pi / 12000))) for i in range(round(sec * 24000)))))

def narrator_assembly(book, folder, items):
    """Reproduce the legacy narrator A WAV and matching millisecond timing file."""
    data = bytearray()
    timings = []
    for index, item in enumerate(items):
        start = len(data) / (2 * book.RATE)
        timings.append(f"{start:.3f}\t{item['id']}\t{item['role']}\t{item['text']}")
        data.extend(book.read_pcm(folder / (item['id'] + '.wav')))
        if index + 1 < len(items):
            gap = item['gap']
            if items[index + 1]['role'] != item['role']:
                gap += 0.15
            data.extend(bytes(2 * round(book.RATE * gap)))
    book.write_pcm(folder / 'Heirs_Chapter_01_Narrator_A.wav', data)
    (folder / 'Heirs_Chapter_01_Narrator_A_timing.tsv').write_text('\n'.join(timings), encoding='utf8')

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
        hashes = {role: b.voice_hash((s.ROOT / 'voices' / role / 'reference.wav', 'The fog lifted.'))
                  for role in {item['role'] for item in items}}
        signature = dict(model=b.MODEL, mode='original', attention='sdpa',
                         renderer=b.RENDERER, clips=items, voice_hashes=hashes)
        key = b.digest(json.dumps(signature, sort_keys=True, ensure_ascii=False).encode())[:16]
        base = s.LEGACY / f'chapter_{int(n):02d}' / ('sdpa-' + key)
        (base / 'takes').mkdir(parents=True, exist_ok=True)
        b.save_json(base / 'plan.json', items)
        b.save_json(base / 'signature.json', signature)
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
