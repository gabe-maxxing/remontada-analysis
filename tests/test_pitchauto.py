"""Deterministic full-pitch trials with held-out measured field coordinates."""
from importlib.util import find_spec
import json
from unittest import TestCase,skipUnless
import numpy as np

from remontada.pitchauto import detect_pitch


def fixture(index,*,clutter=True,centre=True):
    import cv2 as cv
    rng = np.random.default_rng(4110+index)
    field = np.zeros((273,421,3),np.uint8)
    field[:]=(45,118,36)
    field[:,::3]=(46,122,40)
    paint=(232,238,235)
    cv.rectangle(field,(0,0),(420,272),paint,4)
    cv.line(field,(210,0),(210,272),paint,2)
    if centre:
        cv.circle(field,(210,136),37,paint,2)
    for x,s in [(0,1),(420,-1)]:
        cv.rectangle(field,(x,55),(x+s*66,217),paint,2)
        cv.rectangle(field,(x,99),(x+s*22,173),paint,2)
    corners = np.float32([[rng.uniform(120,260),rng.uniform(30,130)],
                          [rng.uniform(700,840),rng.uniform(30,130)],
                          [rng.uniform(840,923),rng.uniform(400,505)],
                          [rng.uniform(36,120),rng.uniform(400,505)]])
    warp = cv.getPerspectiveTransform(np.float32([[0,0],[420,0],[420,272],[0,272]]),corners)
    image = cv.warpPerspective(field,warp,(960,540),borderValue=(53,90,35))
    if clutter:
        for i in range(34):
            x,y = rng.integers([30,34],[928,500])
            cv.circle(image,(x,y),int(rng.integers(3,8)),(25,34,170) if i%2 else paint,-1)
        cv.putText(image,'0 - 0',(15,25),cv.FONT_HERSHEY_SIMPLEX,.6,paint,2)
        image = np.clip(image.astype(np.int16)+rng.integers(-9,10,image.shape[:2]+(1,),dtype=np.int16),0,255).astype(np.uint8)
    # Interior points absent from the model's painted-line checks.
    world = np.float32([[13,12],[44,54],[28,22],[80,35],[96,53]])
    check = cv.perspectiveTransform((world*4)[None],warp)[0]
    return image,check,world


def stress():
    import cv2 as cv
    results = []
    for noisy in (False,True):
        errors = []
        for i in range(24):
            image,check,world = fixture(i,clutter=noisy)
            try:
                H = np.array(detect_pitch(image)['matrix'])
            except ValueError:
                continue
            mapped = cv.perspectiveTransform(check[None],H)[0]
            errors.extend(np.linalg.norm(mapped-world,axis=1).tolist())
        results.append(dict(clutter=noisy,accepted=len(errors)//5,attempted=24,
                            median_m=float(np.median(errors)) if errors else None,
                            worst_m=max(errors,default=None)))
    return results


@skipUnless(find_spec('cv2'),'Automatic pitch detection needs OpenCV')
class PitchTests(TestCase):
    def test_geometric_stress(self):
        for result in stress():
            self.assertGreaterEqual(result['accepted'],16)
            self.assertLess(result['worst_m'],1.0)

    def test_missing_lines_cut_view_and_blank(self):
        field,_,_ = fixture(1)
        for image in (fixture(0,centre=False)[0],field[:,200:800],np.zeros_like(field),field[:,:,0]):
            with self.assertRaises(ValueError):
                detect_pitch(image)

    def test_trace_conversion_and_no_mutation(self):
        import cv2 as cv
        image,check,world = fixture(0,clutter=False)
        scaled = cv.resize(image,(1920,1080))
        original = scaled.copy()
        result = detect_pitch(scaled)
        self.assertTrue(np.array_equal(original,scaled))
        self.assertEqual(result['trace_size'],[960,540])
        np.testing.assert_allclose(np.array(result['pixels']),np.array(result['trace_pixels'])*2+.5)
        points = cv.perspectiveTransform((check*2+.5)[None],np.array(result['matrix']))[0]
        self.assertLess(float(np.max(np.linalg.norm(points-world,axis=1))),1)
        json.dumps(result,allow_nan=False)


if __name__=='__main__':
    print(stress())
