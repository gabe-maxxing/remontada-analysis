import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from PIL import Image, ImageChops, ImageFont
from remontada.scene import Scene


class TestScene(unittest.TestCase):
    def test_primitives(self):
        s = Scene(120, 80).rect(5, 5, 10, 10, "#f00", radius=3)
        s.line(25, 30, 45, 30, "#0080ff", width=5).circle(55, 30, 5, "#abc")
        s.polygon([(30, 40), (50, 60), (30, 60)], "#00f")
        s.polyline([(80, 20), (95, 10), (100, 25)], "#000", 4)
        im = s.image(scale=2)
        self.assertEqual(im.size, (240, 160))
        self.assertEqual(im.getpixel((0, 0)), (255, 255, 255))
        self.assertEqual(im.getpixel((20, 20)), (255, 0, 0))
        self.assertEqual(im.getpixel((47, 60)), (0, 128, 255))
        self.assertEqual(im.getpixel((110, 60)), (170, 187, 204))
        self.assertEqual(im.getpixel((70, 110)), (0, 0, 255))
        root = ET.fromstring(s.svg())
        self.assertEqual(root.attrib["viewBox"], "0 0 120 80")
        self.assertEqual(root.find("{*}polyline").get("stroke-linecap"), "round")

    def test_text(self):
        value = 'Barça < "A" & B >'
        path = ImageFont.truetype("DejaVuSans.ttf", 16).path
        for anchor in ("start", "middle", "end"):
            s = Scene(400, 50).text(200, 30, value, 16, "#000", path, anchor)
            diff = ImageChops.difference(s.image(), Image.new("RGB", (400, 50), "white"))
            x0, _, x1, _ = diff.getbbox()
            metric = {"start": x0, "middle": (x0+x1)/2, "end": x1}[anchor]
            self.assertAlmostEqual(metric, 200, delta=3)
            root = ET.fromstring(s.svg())
            self.assertEqual("".join(root.itertext()), value)
            self.assertIsNotNone(root.find(".//{*}path"))
        with self.assertRaises(ValueError):
            s.text(0, 0, "oops", 12, "#000", anchor="left")

    def test_bitmap_and_save(self):
        patch = Image.new("RGBA", (2, 2), (255, 0, 0, 128))
        s = Scene(20, 10).bitmap(2, 2, 5, 5, patch)
        self.assertEqual(s.image().getpixel((4, 4)), (255, 127, 127))
        with TemporaryDirectory() as d:
            png, svg = Path(d)/"out.png", Path(d)/"out.svg"
            s.save(png, scale=3).save(svg)
            with Image.open(png) as im:
                self.assertEqual(im.size, (60, 30))
            node = ET.parse(svg).find("{*}image")
            self.assertTrue(node.get("href").startswith("data:image/png;base64,"))


if __name__ == "__main__":
    unittest.main()
