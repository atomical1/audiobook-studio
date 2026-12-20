"""One isolated job. Qwen uses the bundle's own spawned GPU worker."""
import os, sys, functools, traceback, time, contextlib, json
import store as s
from store import book, batch, Path
from studio_platform import lock_exclusive
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1', DO_NOT_TRACK='1')

class Stopped(Exception):
    pass

def design(conn, refs, mode, text, prompt):
    book.AUDITIONS = {'custom': (text, [prompt])}
    book.design_worker(conn, refs, mode)

def single(conn, refs, mode):
    book.worker(conn, refs, mode, attention='flash_attention_2')

class FlashEngine(book.Engine):

    def run(self, job):
        group, paths, seed, timeout = job
        if len(group) != 1:
            raise ValueError('Flash mode requires a single clip.')
        x = group[0]
        start = time.monotonic()
        k, v = super().run((x['role'], x['text'], seed, paths[0], timeout))
        if k != 'ok':
            return (k, v)
        return ('ok', dict(rows=[dict(id=x['id'], seconds=v)], qwen_seconds=time.monotonic() - start, peak_reserved_gib=0.0))

def engine_for(b, refs):
    if b['attention'] == 'flash_attention_2':
        return FlashEngine(refs, 'original', target=single)
    return book.Engine(refs, 'original', target=batch.batch_worker)

# Commit accepted rows independently and divide only failures into smaller batches.
def adaptive(engine, hear, items, size, directory, check, commit):
    active = size

    def attempt(group, tries=0):
        nonlocal active
        check(batch=len(group), current=group[0]['id'], phase='Generating')
        paths = [directory / (x['id'] + '-' + s.uid() + '.wav') for x in group]
        rows, stats = batch.evaluate(engine, group, paths, hear, 120 if len(group) > 1 else 60)
        retry = []
        for row, path in zip(rows, paths, strict=True):
            x = row['item']
            if row['reason'] in ('transcript mismatch', 'word count mismatch') and s.alias_ok(x, row['heard'], row['seconds']):
                row.update(original_rejection=row['reason'], reason='', spelling_verified=True)
            if row['reason']:
                retry.append(x)
                print('Retry', x['id'], row['reason'], flush=True)
        commit(rows, paths, stats, len(group) == 1 and tries == 2)
        if retry and len(group) > 1:
            half = max(1, len(group) // 2)
            if len(retry) == len(group) and all((r['seconds'] == 0 for r in rows)):
                active = min(active, half)
            for sub in batch.batches(retry, half):
                attempt(sub)
        elif retry and tries < 2:
            attempt(retry, tries + 1)
    ordered = batch.ordered(items)
    i = 0
    while i < len(items):
        group = ordered[i:i + active]
        attempt(group)
        i += len(group)

def run_job(job, b, o, check, stats):
    import mix
    kind = job['kind']
    pid = b['id']
    nums = o['chapters']
    stats['run_count'] = stats.get('run_count', 0) + 1
    if kind == 'scan':
        check(phase='Checking legacy PCM and signatures')
        s.scan(b, job['id'])
        return
    if kind != 'design':
        folder = s.output_dir(b, job)
    if kind in ('assemble', 'partial', 'preview', 'master'):
        o=dict(o,job=job['id'])
        mix.build(b, o, kind, folder, check)
        return
    if kind in ('design', 'clone'):
        isdesign = kind == 'design'
        name = o['name']
        text = o['text'].strip()
        if not text:
            raise ValueError('Provide test dialogue.')
        refs = {} if isdesign else {'custom': s.voice(o['voice'])}
        prompt = o['prompt'].strip()
        if isdesign and (not prompt):
            raise ValueError('Enter a delivery prompt.')
        target = functools.partial(design, text=text, prompt=prompt) if isdesign else book.worker
        engine = book.Engine(refs, 'original', target=target)
        check(phase='Loading Whisper')
        hear = book.recognizer('gpu')
        count = o['count'] if isdesign else 1
        try:
            for i in range(stats.get('done', 0), count):
                check(phase='Voice audition', total=count, current=chr(65 + i))
                seed = int.from_bytes(os.urandom(4), 'big')
                if isdesign:
                    option = f"design-{job['id']:04d}-{chr(65+i)}"
                    path = s.reference_dir(name, option) / 'reference.wav'
                else:
                    path = folder / 'test.wav'
                result, sec = engine.run(('custom', 0 if isdesign else text, seed, str(path), 60))
                if result != 'ok':
                    raise ValueError(str(sec))
                heard = hear(path) if sec < 29 else ''
                reason = book.grade({'text': text}, sec, heard)
                if isdesign:
                    path.with_suffix('.txt').write_text(text, encoding='utf8')
                    s.addvoice(name, path, text, prompt=prompt + book.STYLE, seed=seed, option=chr(65 + i), model=book.DESIGN_MODEL, attention='sdpa', heard=heard, reason=reason, job=job['id'])
                else:
                    s.asset(pid, 'clone', path, name + ' • test', voice=o['voice'], heard=heard, text=text, reason=reason, seed=seed)
                print(chr(65 + i), reason or 'Transcript passed', heard, flush=True)
                stats['done'] = i + 1
        finally:
            engine.close()
        return
    vh = s.vhash(b)
    work = {}
    reset = set(o['ids'])
    done = set(stats.get('finished', []))
    for n in nums:
        rows = s.status(b, n, vh)[str(n)]
        todo = []
        for item, r in zip(s.clips(b, n), rows, strict=True):
            if reset and item['id'] not in reset:
                continue
            entry = f"{n}/{item['id']}"
            if kind == 'render' and r['take'] and (not reset or entry in done):
                continue
            done.discard(entry)
            if s.silent(item):
                if kind == 'render':
                    path = folder / (s.uid() + '.wav')
                    pcm = bytes(round(s.RATE * 0.15) * 2)
                    book.write_pcm(path, pcm)
                    s.record(b, n, item, vh, path, dict(item=item, hash=book.digest(pcm), seconds=0.15, reason='Punctuation pause'), True)
                continue
            todo.append(item)
        work[n] = todo
    roles = {x['role'] for xs in work.values() for x in xs}
    if not roles:
        print('No speech pending. Verified takes have been reused.', flush=True)
        return
    missing = sorted((r for r in roles if not vh.get(r)))
    if missing:
        raise ValueError('Assign references in Voice Studio for ' + ', '.join(missing))
    refs = {r: s.voice(b['cast'][r]) for r in roles}
    total = sum(map(len, work.values())) + len(done)
    check(phase='Loading Whisper', total=total, done=len(done))
    hear = book.recognizer('gpu')
    for r, (f, t) in refs.items():
        check(phase='Checking ' + r)
        if book.similarity(t, hear(f)) < 0.72:
            raise ValueError('Check the reference transcript for ' + r)
    engine = engine_for(b, refs)
    size = o['batch']
    if b['attention'] != 'sdpa':
        if kind == 'benchmark':
            raise ValueError('Switch to SDPA to benchmark native batches.')
        size = 1
    try:
        if not size or kind == 'benchmark':
            check(phase='Benchmarking')

            class Checked:

                def run(self, j):
                    check(batch=len(j[0]))
                    return engine.run(j)

                def close(self):
                    engine.close()
            report = batch.benchmark(Checked(), refs, batch.sample(work, nums), hear, folder, 120)
            s.asset(pid, 'benchmark', next(folder.glob('batch_benchmark/*/summary.json')), results=report['results'], selected=report['selected_size'])
            size = report['selected_size']
            if kind == 'benchmark':
                return
        for n, xs in work.items():
            if not xs:
                continue
            check(chapter=n, phase='Preparing batch')
            dest = s.mkdir(folder / str(n) / 'takes')

            def commit(rows, paths, metrics, last):
                for row, path in zip(rows, paths, strict=True):
                    item = row['item']
                    good = not row['reason']
                    if path.is_file():
                        row['hash'] = book.digest(book.read_pcm(path))
                        book.save_json(path.with_suffix('.json'), row)
                    elif good:
                        raise RuntimeError('Missing generated WAV')
                    row['job'] = job['id']
                    s.record(b, n, item, vh, path if path.is_file() else None, row, good)
                    with (dest.parent / 'attempts.jsonl').open('a', encoding='utf8') as f:
                        print(s.dumps(row), file=f)
                    if good or last:
                        done.add(f"{n}/{item['id']}")
                    label = 'accepted' if good else 'rejected'
                    stats[label] = stats.get(label, 0) + 1
                    if not good:
                        field = 'failed' if last else 'retries'
                        stats[field] = stats.get(field, 0) + 1
                stats.update(done=len(done), finished=sorted(done), calls=stats.get('calls', 0) + 1)
                for k in ('qwen_seconds', 'verification_seconds'):
                    stats[k] = stats.get(k, 0) + metrics[k]
                print(f"Chapter {n} • {len(done)}/{total} • batch {len(rows)} • {metrics['qwen_seconds']:.2f}s Qwen • {metrics['verification_seconds']:.2f}s verification", flush=True)
                book.save_json(dest.parent / 'metrics.json', stats)
                check()
            adaptive(engine, hear, xs, size, dest, check, commit)
    finally:
        engine.close()

@contextlib.contextmanager
def locks():
    with contextlib.ExitStack() as stack:
        for p in (s.HOME / 'gpu.lock', s.mkdir(s.LEGACY) / 'render.lock', s.ROOT / 'output/heirs_v3_3/render.lock'):
            if not p.parent.is_dir():
                continue
            f = stack.enter_context(s.safe(p).open('a'))
            try:
                lock_exclusive(f)
            except BlockingIOError:
                raise ValueError('Another renderer is active. Finish it and resume this job.')
        yield

def main(i, attempt=None):
    job = s.one('select * from jobs where id=?', i)
    if attempt is None:
        attempt = job['attempt']
    try:
        with s.worker_attempt(i, attempt):
            execute_job(job)
    except s.StaleAttempt:
        print('This job attempt is no longer active.', flush=True)


def execute_job(job):
    i = job['id']
    stats = json.loads(job['stats'])
    start = time.monotonic()
    prev = stats.get('elapsed', 0)

    def check(**kw):
        stats.update(kw, elapsed=prev + time.monotonic() - start)
        s.execute('update jobs set stats=? where id=?', s.dumps(stats), i)
        st = s.one('select state from jobs where id=?', i)['state']
        if st != 'running':
            raise Stopped(st)
    state = 'complete'
    err = ''
    try:
        with locks():
            check(phase='Starting')
            b = s.load(job['p'])
            if job['rev'] != b['rev']:
                raise ValueError('Project changed. Start a fresh job.')
            run_job(job, b, json.loads(job['opts']), check, stats)
            if stats.get('failed'):
                state = 'review'
    except s.StaleAttempt:
        raise
    except Stopped as e:
        state = 'paused' if str(e) == 'pausing' else 'cancelled'
    except (Exception, SystemExit) as e:
        traceback.print_exc()
        state = 'failed'
        err = str(e) or type(e).__name__
    stats['elapsed'] = prev + time.monotonic() - start
    s.execute('update jobs set state=?,stats=?,ended=?,error=? where id=?', state, s.dumps(stats), s.stamp(), err, i)
if __name__ == '__main__':
    main(int(sys.argv[1]), int(sys.argv[2]))
