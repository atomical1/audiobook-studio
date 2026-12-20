"""Regression checks shared by Windows and Linux. All projects are disposable."""
import os
import sys
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from tests.test_studio import app, approve_all, call, imported, mix, plan, s, setup, tone, worker
from engine.studio_platform import lock_exclusive, physical_memory


class PortabilityTests(unittest.TestCase):
    def setUp(self):
        setup()

    def test_library_lock_is_exclusive_until_closed(self):
        path = s.HOME / 'server.lock'
        with path.open('a') as first:
            lock_exclusive(first)
            with path.open('a') as other, self.assertRaises(BlockingIOError):
                lock_exclusive(other)
        with path.open('a') as reopened:
            lock_exclusive(reopened)
        self.assertGreater(physical_memory(), 0)

    def test_studio_12_speech_key_and_path_round_trip(self):
        b = s.create(plan())
        clip = s.clips(b, 1)[0]
        key = s.speechkey(b, 1, clip, {'narrator': 'fixture'})
        # A fixed 1.2 key, independent of which line endings Git checks out.
        self.assertEqual(key, '1-9295f345d082a9cfba42dc38c42d313bb1055c5163c5c15880387b3b7778a935')
        track = s.ROOT / 'music' / 'L’été.wav'
        tone(track)
        self.assertEqual(s.rel(track), 'music/L’été.wav')
        aid = s.asset(b['id'], 'music', track)
        self.assertEqual(s.getasset(b['id'], aid), track)
        self.assertEqual(s.asset(b['id'], 'music', 'music/L’été.wav'), aid)

    def test_local_model_directories_keep_logical_model_ids(self):
        models = s.ROOT / 'local models'
        with patch.dict(os.environ, STUDIO_MODELS=str(models)):
            for model in (s.book.MODEL, s.book.DESIGN_MODEL, s.book.ASR):
                with self.assertRaises(FileNotFoundError):
                    s.book.model_source(model)
                path = s.mkdir(models / model.split('/')[-1])
                self.assertEqual(s.book.model_source(model), str(path))
        with patch.dict(os.environ, STUDIO_MODELS=''):
            self.assertEqual(s.book.model_source(s.book.MODEL), s.book.MODEL)

    def test_private_gpu_packages_only_visible_to_workers(self):
        packages = s.ROOT / 'GPU runtime'
        with patch.dict(os.environ, STUDIO_GPU_PACKAGES=str(packages),
                        STUDIO_WEB_DEPS='1', PYTHONPATH='web'):
            self.assertNotIn('PYTHONPATH', app.worker_env())
            s.mkdir(packages)
            (packages / 'qwen_tts.py').write_text("raise AssertionError('must not import')")
            self.assertEqual(app.worker_env()['PYTHONPATH'], str(packages))
            self.assertTrue(app.system()['modules']['qwen_tts'])
            self.assertNotIn(str(packages), sys.path)
            self.assertEqual(os.environ['PYTHONPATH'], 'web')

    def test_unavailable_selection_blocks_export_despite_older_accepted_take(self):
        b, _ = imported()
        approve_all(b)
        clip = s.clips(b, 2)[0]
        original = s.status(b, 2)['2'][0]['take']
        path = s.ROOT / 'alternate.wav'
        tone(path, hz=660)
        chosen = s.record(b, 2, clip, s.vhash(b), path, {}, accepted=True)
        s.approval(b, 2, chosen)
        self.assertEqual(s.status(b, 2)['2'][0]['take'], chosen)
        tone(path, hz=770)
        for problem in ('modified', 'missing', 'lost database row'):
            with self.subTest(problem=problem):
                if problem == 'missing':
                    path.unlink()
                if problem == 'lost database row':
                    s.execute('delete from takes where id=?', chosen)
                rows = s.status(b, 2)['2']
                self.assertIsNone(rows[0]['take'])
                self.assertEqual(rows[0]['status'], 'review')
                with self.assertRaises(ValueError):
                    mix.checkrows(rows)
        s.approval(b, 2, original)
        mix.checkrows(s.status(b, 2)['2'])

    def test_speech_after_four_gib_retains_sample_positions_and_raw_format(self):
        b, _ = imported()
        approve_all(b)
        rows = s.status(b, 2)['2']
        base = 25 * 3600 * s.RATE
        self.assertGreater(base * 2, 2**32)
        chapter = bytearray()
        marks, total = mix.emit(chapter.extend, rows, base)
        self.assertEqual(marks[0]['sample'], base)
        self.assertEqual(total * 2, base * 2 + len(chapter))
        raw = s.ROOT / 'speech.s16le'
        raw.write_bytes(chapter)
        decoded = s.run('ffmpeg', '-v', 'error', *mix.speech_input(raw), '-f', 's16le', '-')
        self.assertEqual(decoded, chapter)

    def test_dry_and_stereo_use_automatic_rf64_and_preview_is_sample_exact(self):
        b, _ = imported()
        approve_all(b)
        with patch.object(mix.mastering, 'ffmpeg', wraps=mix.mastering.ffmpeg) as encode:
            call(kind='master', chapters=[2], format='wav', dry=True)
            self.assertEqual(encode.call_count, 2)
            for invocation in encode.call_args_list:
                self.assertEqual(invocation.args[-3:-1], ('-rf64', 'auto'))
        # Small files still carry ordinary RIFF headers.
        stereo = s.safe(s.assets('existing', 'master')[0]['path'])
        self.assertEqual(stereo.read_bytes()[:4], b'RIFF')
        speech = s.book.read_pcm(s.safe(s.assets('existing', 'dry')[0]['path']))
        job = call(kind='preview', chapters=[2], start=0.25, length=2, dry=True)
        asset, = [a for a in s.assets('existing', 'dry') if a['meta']['job'] == job['id']]
        preview = s.book.read_pcm(s.safe(asset['path']))
        start = s.RATE // 4
        self.assertEqual(preview, speech[start * 2:(start + 2 * s.RATE) * 2])

    def test_editor_preferences_survive_restart_without_invalidating_jobs(self):
        book = s.create(plan())
        other = s.create(plan())
        self.assertEqual(app.preferences(), {'theme': '', 'mixes': {}})
        mix = {'format': 'wav', 'speech': -19.5, 'dry': True}
        app.save_preferences(app.Preferences(book=book['id'], mix=mix, theme='dark'))
        app.save_preferences(app.Preferences(book=other['id'], mix={'gap': 2}))
        app.save_preferences(app.Preferences(theme='light'))
        with self.assertRaises(ValueError):
            app.save_preferences(app.Preferences(book='unknown', mix=mix, theme='dark'))
        s.init()
        self.assertEqual(app.preferences(), {
            'theme': 'light', 'mixes': {book['id']: mix, other['id']: {'gap': 2}},
        })
        self.assertEqual(s.load(book['id'])['rev'], book['rev'])

    def test_upgrade_preserves_old_job_and_allows_resume(self):
        b = s.create(plan())
        i = app.enqueue(b['id'], app.Job(kind='assemble', chapters=[1]))['id']
        s.execute("update jobs set state='running',started=? where id=?", s.stamp(), i)
        s.execute('alter table jobs drop column attempt')
        s.execute('pragma user_version=1')
        s.init()
        s.init()
        self.assertEqual(app.jobs()[0]['attempt'], 0)
        app.recover()
        self.assertEqual(app.control(i, 'resume')['state'], 'queued')
        self.assertEqual(app.claim()[0], i)
        self.assertIsNone(app.claim())

    def test_late_worker_cannot_publish_after_recovery_and_resume(self):
        b = s.create(plan())
        i = app.enqueue(b['id'], app.Job(kind='assemble', chapters=[1]))['id']
        _, first = app.claim()
        started = threading.Event()
        finish = threading.Event()

        def late_worker(*args):
            started.set()
            finish.wait(10)
            s.asset(b['id'], 'assembly', s.ROOT / 'old.wav')

        with patch.object(worker, 'run_job', side_effect=late_worker), ThreadPoolExecutor(1) as pool:
            future = pool.submit(worker.main, i, first)
            try:
                self.assertTrue(started.wait(5))
                app.recover()
                app.control(i, 'resume')
                _, second = app.claim()
                self.assertNotEqual(first, second)
                before = s.one('select * from jobs where id=?', i)
            finally:
                finish.set()
            future.result(timeout=5)
        # Even a process that starts late must not adopt the current attempt.
        worker.main(i, first)
        self.assertEqual(s.one('select * from jobs where id=?', i), before)
        self.assertFalse(s.query('select id from assets'))

    def test_shutdown_pauses_claimed_work_before_worker_exit(self):
        b = s.create(plan())
        i = app.enqueue(b['id'], app.Job(kind='assemble', chapters=[1]))['id']
        _, attempt = app.claim()
        stop = threading.Event()
        stop.set()
        # Simulate shutdown while a worker is loading, then run its checkpoint.
        def exit_after_load(proc):
            self.assertEqual(app.jobs()[0]['state'], 'pausing')
            worker.main(i, attempt)

        with patch.object(app.subprocess, 'Popen') as spawn, patch.object(
            app, 'stop_worker', side_effect=exit_after_load
        ):
            spawn.return_value.poll.return_value = None
            app.run_worker(i, attempt, stop)
        self.assertEqual(app.jobs()[0]['state'], 'paused')
        self.assertEqual(app.control(i, 'resume')['state'], 'queued')
