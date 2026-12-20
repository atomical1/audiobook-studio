"""Explicit desktop-only installation. No package or model downloads at startup."""
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import threading
import traceback

SERVICE = Path(__file__).resolve().parent
LOCK = SERVICE / 'windows/gpu.lock'
TOOLS = SERVICE.parent / 'tools'
UV = TOOLS / 'uv.exe'
DATA = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'com.audiobookstudio.desktop'
MODELS = Path(os.environ.get('STUDIO_MODELS') or DATA / 'models').expanduser().resolve()
REVISION = {
    'Qwen/Qwen3-TTS-12Hz-1.7B-Base': 'fd4b254389122332181a7c3db7f27e918eec64e3',
    'Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign': '5ecdb67327fd37bb2e042aab12ff7391903235d3',
    'openai/whisper-base.en': '911407f4214e0e1d82085af863093ec0b66f9cd6',
}
# New lock files get new directories, leaving the previous runtime usable on rollback.
VERSION = hashlib.sha256(LOCK.read_bytes()).hexdigest()[:12]
PACKAGES = DATA / ('gpu-' + VERSION)
state = ('idle', '')
mutex = threading.Lock()


def configure():
    if os.name == 'nt' and UV.is_file():
        os.environ.update(STUDIO_GPU_PACKAGES=str(PACKAGES), STUDIO_MODELS=str(MODELS))


def model_ready(folder):
    files = ['model.safetensors', 'config.json', 'generation_config.json',
             'tokenizer_config.json', 'preprocessor_config.json']
    if folder.name.startswith('Qwen'):
        files += ['speech_tokenizer/model.safetensors', 'speech_tokenizer/config.json',
                  'speech_tokenizer/preprocessor_config.json']
    if (folder / 'tokenizer.json').is_file():
        files.append('tokenizer.json')
    else:
        files += ['vocab.json', 'merges.txt']
    try:
        for name in files:
            info = (folder / name).stat()
            if not stat.S_ISREG(info.st_mode) or not info.st_size:
                return False
    except OSError:
        return False
    return True


def running():
    return state[0] == 'running'


def status():
    phase, message = state
    if phase == 'idle' and (PACKAGES / '.cuda-pending').is_file():
        phase = 'failed'
        message = 'CUDA validation did not finish successfully. Check your NVIDIA driver and retry.'
    return dict(available=os.name == 'nt' and UV.is_file(),
                state=phase, message=message, models=str(MODELS),
                runtime=(PACKAGES / '.complete').is_file(),
                installed=[Path(repo).name for repo in REVISION if model_ready(MODELS / Path(repo).name)])


def run(args, packages=None):
    env = dict(os.environ, HF_HUB_DISABLE_TELEMETRY='1', HF_HUB_DISABLE_IMPLICIT_TOKEN='1',
               HF_HUB_DISABLE_PROGRESS_BARS='1', UV_NO_PROGRESS='1')
    if packages:
        env['PYTHONPATH'] = str(packages)
    subprocess.run(args, env=env, check=True, stdin=subprocess.DEVNULL,
                   stdout=sys.stderr, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def install_runtime():
    global state
    if not (PACKAGES / '.complete').is_file():
        state = ('running', 'Installing the Windows CUDA and speech libraries…')
        staging = PACKAGES.with_suffix('.partial')
        run([UV, '--no-config', 'pip', 'install', '--python', sys.executable,
             '--target', staging, '--torch-backend', 'cu128', '--require-hashes',
             '--reinstall', '-r', LOCK])
        run([sys.executable, '-c', 'import torch, torchaudio, qwen_tts, transformers'], staging)
        (staging / '.complete').touch()
        (staging / '.cuda-pending').touch()
        staging.rename(PACKAGES)
    else:
        (PACKAGES / '.cuda-pending').touch()
    state = ('running', 'Checking CUDA on this computer…')
    run([sys.executable, '-c',
         "import torch; torch.ones(1, device='cuda:0').add_(1); torch.cuda.synchronize()"], PACKAGES)
    (PACKAGES / '.cuda-pending').unlink()


def install_model(repo):
    global state
    target = MODELS / Path(repo).name
    if model_ready(target):
        return
    if target.exists():
        raise ValueError(f'Incomplete model folder. Move it aside or restore the files in {target}.')
    MODELS.mkdir(parents=True, exist_ok=True)
    staging = target.with_suffix(target.suffix + '.partial')
    state = ('running', 'Downloading ' + target.name + '…')
    run([sys.executable, '-c',
         'import sys; from huggingface_hub import snapshot_download; '
         'snapshot_download(sys.argv[1], revision=sys.argv[2], local_dir=sys.argv[3], '
         'allow_patterns=["*.json","*.txt","*.safetensors"], max_workers=3)',
         repo, REVISION[repo], staging], PACKAGES)
    if not model_ready(staging):
        raise ValueError('Model files incomplete. Retry setup for ' + target.name)
    staging.rename(target)


def install(models):
    global state
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        from engine.studio_platform import lock_exclusive
        with (DATA / 'setup.lock').open('a') as lock:
            lock_exclusive(lock)
            install_runtime()
            if models:
                for repo in REVISION:
                    install_model(repo)
        state = ('complete', 'GPU setup complete.')
    except Exception as exc:
        traceback.print_exc()
        reason = str(exc) if isinstance(exc, ValueError) else 'Check your driver, connection and free space.'
        state = ('failed', f'{state[1]} {reason} See {DATA / "desktop.log"}.')


def start(models):
    global state
    with mutex:
        if not status()['available']:
            raise RuntimeError('GPU setup requires the installed Windows application.')
        if running():
            raise RuntimeError('Setup is already running.')
        state = ('running', 'Preparing GPU setup…')
        threading.Thread(target=install, args=(models,), daemon=True).start()
        return status()
