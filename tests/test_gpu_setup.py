"""Exercise setup without network access, packages, drivers or physical GPUs."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import gpu_setup as gpu


class GpuSetupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        context = patch.multiple(gpu, DATA=self.root, PACKAGES=self.root / 'packages',
                                 MODELS=self.root / 'models', state=('idle', ''))
        context.start()
        self.addCleanup(context.stop)

    def test_existing_model_is_preserved_and_incomplete_folder_is_reported(self):
        repo = next(iter(gpu.REVISION))
        folder = gpu.MODELS / Path(repo).name
        folder.mkdir(parents=True)
        with patch.object(gpu, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                gpu.install_model(repo)
            for file in ['model.safetensors', 'config.json', 'generation_config.json',
                         'tokenizer_config.json', 'vocab.json', 'merges.txt',
                         'preprocessor_config.json', 'speech_tokenizer/config.json',
                         'speech_tokenizer/model.safetensors']:
                (folder / file).parent.mkdir(exist_ok=True)
                (folder / file).write_bytes(b'local')
            self.assertFalse(gpu.status()['installed'])
            (folder / 'speech_tokenizer/preprocessor_config.json').write_bytes(b'local')
            gpu.install_model(repo)
            run.assert_not_called()
            self.assertEqual(gpu.status()['installed'], [folder.name])

    def test_interrupted_install_never_exposes_partial_runtime(self):
        def interrupt(args, packages=None):
            if packages:
                raise RuntimeError('interrupted')
            Path(args[args.index('--target') + 1]).mkdir()

        with patch.object(gpu, 'run', side_effect=interrupt):
            with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                gpu.install_runtime()
        self.assertFalse(gpu.status()['runtime'])
        self.assertFalse(gpu.PACKAGES.exists())
        with patch.object(gpu, 'run') as run:
            gpu.install_runtime()
            self.assertIn('--require-hashes', run.call_args_list[0].args[0])
            self.assertTrue(gpu.status()['runtime'])

    def test_cuda_failure_survives_restart_and_retry_reuses_installed_packages(self):
        def fail_cuda(args, packages=None):
            if packages is None:
                Path(args[args.index('--target') + 1]).mkdir()
            elif packages == gpu.PACKAGES:
                raise RuntimeError('CUDA unavailable')

        with patch.object(gpu, 'run', side_effect=fail_cuda):
            with self.assertRaisesRegex(RuntimeError, 'CUDA unavailable'):
                gpu.install_runtime()
        gpu.state = ('idle', '')  # restart
        self.assertTrue(gpu.status()['runtime'])
        self.assertEqual(gpu.status()['state'], 'failed')
        with patch.object(gpu, 'run') as run:
            gpu.install_runtime()
            run.assert_called_once()
            self.assertIn('cuda:0', run.call_args.args[0][-1])
        gpu.state = ('idle', '')
        self.assertEqual(gpu.status()['state'], 'idle')

    def test_model_download_is_pinned_and_staged(self):
        repo = next(iter(gpu.REVISION))
        with patch.object(gpu, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                gpu.install_model(repo)
            args, directory = run.call_args.args
            self.assertIn(gpu.REVISION[repo], args)
            self.assertEqual(directory, gpu.PACKAGES)
            self.assertFalse(gpu.status()['installed'])
