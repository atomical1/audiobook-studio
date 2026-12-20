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
            for file in ['model.safetensors', 'config.json', 'tokenizer_config.json',
                         'preprocessor_config.json', 'speech_tokenizer/config.json',
                         'speech_tokenizer/model.safetensors']:
                (folder / file).parent.mkdir(exist_ok=True)
                (folder / file).write_bytes(b'local')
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

    def test_model_download_is_pinned_and_staged(self):
        repo = next(iter(gpu.REVISION))
        with patch.object(gpu, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                gpu.install_model(repo)
            args, directory = run.call_args.args
            self.assertIn(gpu.REVISION[repo], args)
            self.assertEqual(directory, gpu.PACKAGES)
            self.assertFalse(gpu.status()['installed'])
