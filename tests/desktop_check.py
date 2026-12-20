"""Exercise the actual parent pipe and React UI, including the staged Windows build."""
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
from queue import Queue

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def desktop(root, bundle):
    service, python = ROOT, Path(sys.executable)
    env = dict(os.environ, STUDIO_ROOT=str(root), PYTHONNOUSERSITE='1')
    if bundle:
        base = ROOT / 'desktop/bundle'
        service, python = base / 'service', base / 'runtime/python.exe'
        env['PATH'] = str(base / 'tools') + os.pathsep + env['PATH']
        env['LOCALAPPDATA'] = str(root / 'local')
        env.pop('PYTHONPATH', None)
        env.pop('PYTHONHOME', None)
    child = subprocess.Popen([python, '-X', 'utf8', '-u', service / 'desktop_server.py'],
                             env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             text=True, cwd=service)
    lines = Queue()

    def read():
        for line in child.stdout:
            lines.put(line.strip())
        lines.put('EOF')

    Thread(target=read, daemon=True).start()
    try:
        ready = lines.get(timeout=40)
        assert ready.startswith('STUDIO_READY '), ready
        assert lines.get(timeout=10) == 'STUDIO_BUSY 0'
        yield 'http://127.0.0.1:' + str(int(ready.split()[1]))
    finally:
        child.stdin.close()
        try:
            assert child.wait(timeout=8) == 0
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
            raise
        finally:
            child.stdout.close()


def main(bundle):
    with tempfile.TemporaryDirectory(prefix='Studio é ') as path, sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        errors = []
        page.on('pageerror', lambda err: errors.append(err.stack or str(err)))
        # Exercise the same cancellable event used by the native close handler.
        may_close = "window.dispatchEvent(new Event('beforeunload', {cancelable: true}))"
        root = Path(path)
        with desktop(root, bundle) as base:
            page.goto(base + '/studio/')
            page.get_by_role('button', name='Import book').click()
            page.get_by_role('button', name='Paste text').click()
            page.get_by_label('Book title').fill('Le café')
            page.get_by_label('Manuscript').fill('A new day began.')
            assert not page.evaluate(may_close)
            page.keyboard.press('Escape')
            assert page.get_by_label('Manuscript').input_value() == 'A new day began.'
            page.get_by_role('button', name='Create project').click()
            page.get_by_role('heading', name='Le café').wait_for()
            page.get_by_role('link', name='Script', exact=True).click()
            text = page.locator('#edit textarea')
            assert text.input_value() == 'A new day began.'
            assert page.evaluate(may_close)
            text.fill('The sun rose.')
            assert not page.evaluate(may_close)
            page.get_by_role('button', name='Back to workspace').click()
            assert text.input_value() == 'The sun rose.'
            page.get_by_role('button', name='Save edits').click()
            page.get_by_text('Changes saved').wait_for()
            assert page.evaluate(may_close)
            page.get_by_role('button', name='Switch appearance').click()
            page.get_by_role('button', name='Mastering', exact=True).click()
            page.locator('#mix select[name=format]').select_option('wav')
            page.get_by_role('button', name='Back to workspace').click()
            page.get_by_role('heading', name='Le café').wait_for()
            info = page.request.get(base + '/api/system').json()
            assert info['tools']['ffmpeg'] and info['tools']['ffprobe'], info
            setup = page.request.get(base + '/api/desktop/setup').json()
            assert setup['state'] == 'idle'
            if bundle:
                assert setup['available'] and info['tools']['sox']
            assert page.request.post(base + '/api/desktop/setup', data={'models': False}).status == 403
        with desktop(root, bundle) as base:
            page.goto(base + '/studio/')
            page.get_by_role('link', name='Le café', exact=True).click()
            page.get_by_role('heading', name='Le café').wait_for()
            page.get_by_role('link', name='Mastering', exact=True).click()
            page.locator('#mix select[name=format] option[value=wav]:checked').wait_for(state='attached')
            assert page.locator('html').evaluate("el => el.classList.contains('light')")
            page.get_by_role('button', name='Script', exact=True).click()
            assert page.locator('#edit textarea').input_value() == 'The sun rose.'
        assert not errors, errors
        browser.close()
        print('Desktop launch, import, editor, shutdown and restart passed')


if __name__ == '__main__':
    main('--bundle' in sys.argv)
