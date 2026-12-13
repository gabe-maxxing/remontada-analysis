"""Local, synthetic FFmpeg round trips without footage or model downloads."""
import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from remontada.media import contact_sheet, encode, extract_frame, probe


class MediaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "- test clip.mp4"
        self.frame = Image.new("RGBA", (81, 49), "red")

    def test_validate_before_launch(self):
        with self.assertRaises(FileNotFoundError):
            probe("https://example.org/clip.mp4")
        with self.assertRaises(ValueError):
            encode([], self.path)
        with self.assertRaises(ValueError):
            encode([self.frame], self.path, fps=0)
        with self.assertRaises(ValueError):
            contact_sheet(self.path, columns=0)
        self.assertFalse(self.path.exists())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_stream_and_inspect(self):
        images = (Image.new("RGB", (81, 49), colour) for colour in ["red", "green", "blue"])
        info = encode(images, self.path, fps=3)
        self.assertEqual(info, probe(self.path))
        self.assertEqual((info["frames"], info["width"], info["height"]), (3, 82, 50))
        self.assertEqual((info["codec"], info["pix_fmt"]), ("h264", "yuv420p"))
        self.assertAlmostEqual(info["duration"], 1)
        self.assertFalse(info["frames_estimated"])
        video = self.path.read_bytes()
        self.assertLess(video.index(b"moov"), video.index(b"mdat"))
        self.assertGreater(extract_frame(self.path, 0).getpixel((20, 20))[0], 200)
        sheet = contact_sheet(self.path, count=3, columns=2, width=82)
        self.assertEqual(sheet.size, (164, 140))
        self.assertGreater(sheet.getpixel((20, 90))[2], 200)
        with self.assertRaises(FileExistsError):
            encode([self.frame], self.path)
        self.assertEqual(encode([self.frame], self.path, overwrite=True)["frames"], 1)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required")
    def test_failure_is_atomic(self):
        self.path.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            encode([self.frame, self.frame.resize((80, 48))], self.path, overwrite=True)
        self.assertEqual(self.path.read_bytes(), b"existing")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])


if __name__ == "__main__":
    unittest.main()
