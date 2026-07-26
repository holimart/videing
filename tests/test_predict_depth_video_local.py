import importlib.util
import pathlib
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "predict-depth-video-local.py"
SPEC = importlib.util.spec_from_file_location("predict_depth_video", SCRIPT)
video = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(video)


class LocalVideoDepthAdapterTests(unittest.TestCase):
    def test_source_frames_filters_images_and_is_deterministically_ordered(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            for name in ("0010.png", "0002.jpg", "notes.txt", "0001.jpeg"):
                (directory / name).write_bytes(b"x")
            self.assertEqual(["0001.jpeg", "0002.jpg", "0010.png"], [path.name for path in video.source_frames(directory)])

    def test_source_frames_rejects_an_empty_or_non_image_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary); (directory / "notes.txt").write_text("x", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no PNG/JPEG"):
                video.source_frames(directory)

    def test_source_video_provenance_reads_local_extractor_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            (directory / "reference-video-sampling.json").write_text('{"source_video": "/source.mp4", "source_sha256": "abc"}', encoding="utf-8")
            self.assertEqual({"path": "/source.mp4", "sha256": "abc"}, video.source_video_provenance(directory))
