"""Offline contrast tests including decoded output and exact audio timestamps."""
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase,skipUnless

import numpy as np

from remontada.compact import _packets
from remontada.kitview import contrast_frame, contrast_video, MODES


def player(x=20,team='A',key='1.24'):
    return dict(id=key,team=team,team_confidence=.8,box=[x,30,x+40,130],xy=[x+20,130])


class KitTests(TestCase):
    def setUp(self):
        self.bgr = np.full((144,200,3),(20,110,30),dtype=np.uint8)
        self.people = [player(),player(115,'B','1.25')]
        for x in (20,115):
            self.bgr[51:67,x+10:x+30] = (120,120,120)
            self.bgr[67:84,x+10:x+30] = (50,50,50)

    def test_palette_contrast_folds_badges_and_turf(self):
        base,people = self.bgr.copy(),deepcopy(self.people)
        modes = set()
        for mode in MODES:
            view = contrast_frame(self.bgr,self.people,mode)
            modes.add(view.tobytes())
            self.assertGreater(view[57,40].mean(),view[75,40].mean())
            self.assertGreater(view[57,135].mean(),view[75,135].mean())
            self.assertGreater(view[75,40].mean()-view[57,135].mean(),60)
            np.testing.assert_array_equal(view[51:84,28],base[51:84,28])
            np.testing.assert_array_equal(view[85:],base[85:])
            self.assertTrue((base[:30]!=view[:30]).any())
            self.assertFalse(np.shares_memory(view,self.bgr))
        self.assertEqual(len(modes),4)
        self.assertEqual(self.people,people)
        np.testing.assert_array_equal(self.bgr,base)

    def test_ambiguous_shirts_and_overlaps(self):
        for p in (player(team=None),dict(player(),team_confidence=.1)):
            np.testing.assert_array_equal(contrast_frame(self.bgr,[p]),self.bgr)
            view = contrast_frame(self.bgr,[p],focus='1.24',owner='1.24')
            np.testing.assert_array_equal(view[51:84],self.bgr[51:84])
        other = player(40,None,'1.25')
        view = contrast_frame(self.bgr,[player(),other])
        np.testing.assert_array_equal(view[51:84,40:],self.bgr[51:84,40:])
        self.assertFalse(np.array_equal(view[58,36],self.bgr[58,36]))

    def test_green_kit_requires_distinct_chroma_and_reliable_turf(self):
        original = np.full_like(self.bgr,(80,140,60))
        p = player(40)
        for colour in ((80,140,60),(100,175,75),(40,70,30),(78,140,54)):
            original[51:84,50:70] = colour
            view = contrast_frame(original,[p])
            np.testing.assert_array_equal(view[51:84],original[51:84])
        original[51:84,50:70] = (55,120,5)
        view = contrast_frame(original,[p])
        self.assertGreater(view[65,60,2],200)
        np.testing.assert_array_equal(view[51:84,47:50],original[51:84,47:50])
        occluded = contrast_frame(original,[p,player(63,None,'1.3')])
        np.testing.assert_array_equal(occluded[51:84,63:],original[51:84,63:])
        original[:,85:120] = (128,128,128)
        uncertain = contrast_frame(original,[p])
        np.testing.assert_array_equal(uncertain[51:84],original[51:84])

    def test_flags_missing_boxes_and_bad_input(self):
        p = player()
        plain = contrast_frame(self.bgr,[p])
        for option in (dict(focus='1.24'),dict(owner='1.24')):
            self.assertFalse(np.array_equal(plain,contrast_frame(self.bgr,[p],**option)))
        p.pop('box')
        view = contrast_frame(self.bgr,[p])
        np.testing.assert_array_equal(view[51:84],self.bgr[51:84])
        for box in ([1,1,1,2],[5,float('nan'),8,9],[1,2]):
            with self.assertRaises(ValueError):
                contrast_frame(self.bgr,[dict(p,box=box)])
        with self.assertRaises(ValueError):
            contrast_frame(self.bgr,[p],mode='invisible')
        with self.assertRaises(ValueError):
            contrast_frame(self.bgr.astype(float),[p])

    @skipUnless(find_spec('cv2') and shutil.which('ffmpeg') and shutil.which('ffprobe'),'Video tools required')
    def test_scaled_clip_audio_sync_integrity_and_refusals(self):
        import cv2
        with TemporaryDirectory() as d:
            src,dest = Path(d)/'input.mp4',Path(d)/'view.mp4'
            subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',
                            'color=gray:s=400x288:r=24000/1001:d=0.25','-f','lavfi','-i',
                            'sine=frequency=1100:sample_rate=48000:duration=0.25',
                            '-c:v','libx264','-c:a','aac',str(src)],check=True)
            frames = [dict(frame=i,owner='1.24',people=self.people) for i in range(6)]
            report = dict(width=200,height=144,fps=24000/1001,frames=frames)
            for change in (dict(fps=25),dict(width=210),dict(frames=frames[:-1]),dict(frames=frames[1:])):
                with self.assertRaises(ValueError):
                    contrast_video(src,dict(report,**change),dest)
            with self.assertRaises(ValueError):
                contrast_video(src,report,dest,focus='9.9')
            self.assertFalse(dest.exists())
            self.assertEqual(contrast_video(src,report,dest,focus='1.24'),dest)
            self.assertEqual(_packets(src),_packets(dest))
            clip = cv2.VideoCapture(str(dest))
            try:
                ok,view = clip.read()
                self.assertTrue(ok)
                self.assertGreater(view[120,80].mean()-view[120,270].mean(),90)
            finally:
                clip.release()
            with self.assertRaises(FileExistsError):
                contrast_video(src,report,dest)
