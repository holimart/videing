import importlib.util
import pathlib
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-video-depth-anything-local.py"
SPEC = importlib.util.spec_from_file_location("video_depth_runner", SCRIPT)
runner = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(runner)

class VideoDepthAnythingRunnerTests(unittest.TestCase):
    def test_commands_are_local_and_convert_raw_npz_to_canonical_maps(self):
        run, convert = runner.commands(pathlib.Path('/venv/python'), pathlib.Path('/repo'), pathlib.Path('/input/clip.mp4'), pathlib.Path('/raw'), pathlib.Path('/maps'), pathlib.Path('/model'), 'vits', 2, 640, pathlib.Path('/repo/checkpoints/video_depth_anything_vits.pth'))
        self.assertIn('--save_npz', run); self.assertIn('--grayscale', run); self.assertIn('--target_fps', run)
        self.assertEqual('/raw/clip_depths.npz', convert[2])
        self.assertIn('convert-video-depth-anything-output.py', convert[1])
        self.assertEqual(['/repo/checkpoints/video_depth_anything_vits.pth'], [value for index, value in enumerate(convert) if convert[index - 1] == '--checkpoint'])
        self.assertEqual(['/input/clip.mp4'], [value for index, value in enumerate(convert) if convert[index - 1] == '--source-video'])

    def test_runner_environment_keeps_imports_and_cache_in_invocation_paths(self):
        environment = runner.runner_environment(pathlib.Path('/repo'), pathlib.Path('/raw'), {'PYTHONPATH': '/shared'})
        self.assertEqual('/repo:/shared', environment['PYTHONPATH'])
        self.assertEqual('/raw/.matplotlib', environment['MPLCONFIGDIR'])
