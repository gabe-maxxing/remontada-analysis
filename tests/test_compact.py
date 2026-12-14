"""Delivery compression must fail closed on quality, timing or audio changes."""
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,skipUnless
from unittest.mock import patch

from remontada.compact import compact_video, _packets, _quality, _streams
from remontada.media import probe

TOOLS = shutil.which('ffmpeg') and shutil.which('ffprobe')


class CompactTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.src = Path(folder.name)/'original clip.mp4'
        self.dst = Path(folder.name)/'delivery.mp4'

    def fixture(self):
        subprocess.run(['ffmpeg','-nostdin','-v','error',
            '-f','lavfi','-i','testsrc2=s=320x240:r=24000/1001:d=1',
            '-f','lavfi','-i','sine=frequency=1100:sample_rate=48000:duration=1',
            '-c:v','libx264','-preset','ultrafast','-crf','0','-pix_fmt','yuv420p',
            '-c:a','aac','-ac','2','-metadata','comment=Test credit',str(self.src)],check=True)

    @skipUnless(TOOLS,'FFmpeg and ffprobe required')
    def test_video_audio_and_credit(self):
        self.fixture()
        original = self.src.read_bytes()
        info = compact_video(self.src,self.dst)
        self.assertTrue(info['changed'],info)
        self.assertEqual(info['input_bytes'],len(original))
        self.assertEqual(info['output_bytes'],self.dst.stat().st_size)
        self.assertLess(info['output_bytes'],len(original))
        self.assertGreaterEqual(info['ssim_y'],.99)
        self.assertGreaterEqual(info['min_ssim_y'],.96)
        self.assertEqual(probe(self.src),probe(self.dst))
        self.assertEqual(_packets(self.src),_packets(self.dst))
        self.assertEqual(_streams(self.dst)['format']['tags']['comment'],'Test credit')
        self.assertEqual(self.src.read_bytes(),original)

    @skipUnless(TOOLS,'FFmpeg and ffprobe required')
    def test_low_mean_or_bad_frame_preserves_original(self):
        self.fixture()
        for scores in [(.989,.98),(.999,.959)]:
            with patch('remontada.compact._quality',return_value=scores):
                info = compact_video(self.src,self.dst)
            self.assertFalse(info['changed'])
            self.assertEqual(info['reason'],'quality_floor')
            self.assertEqual(self.dst.read_bytes(),self.src.read_bytes())
            self.dst.unlink()

    def test_unavailable_tools_and_clobber_protection(self):
        self.src.write_bytes(b'local master')
        with patch('remontada.compact._read',side_effect=FileNotFoundError):
            info = compact_video(self.src,self.dst)
        self.assertEqual(info['reason'],'verification_unavailable')
        self.assertFalse(info['changed'])
        self.assertEqual(self.src.read_bytes(),self.dst.read_bytes())
        for target in [self.src,self.dst]:
            with self.assertRaises(FileExistsError):
                compact_video(self.src,target)
        with self.assertRaises(ValueError):
            compact_video(self.src,self.dst.with_suffix('.mov'))
        with self.assertRaises(FileNotFoundError):
            compact_video('https://example.org/input.mp4',self.dst)

    def test_incomplete_or_invalid_quality_log(self):
        for log in (b'n:1 Y:0.999',b'n:1 Y:nan\nn:2 Y:1',b'n:1 Y:1\nn:1 Y:1'):
            with patch('remontada.compact._read',return_value=log),self.assertRaises(ValueError):
                _quality(self.src,self.dst,2)
