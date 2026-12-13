"""A small display list for RGB frames and self-contained SVGs."""
from base64 import b64encode
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image, ImageColor, ImageDraw, ImageFont


@lru_cache(maxsize=128)
def _font(path, size):
    try:
        return ImageFont.truetype(path or "DejaVuSans.ttf", size)
    except OSError:
        if path:
            raise
        return ImageFont.load_default(size=size)


@lru_cache(maxsize=16)
def _face(path):
    from fontTools.ttLib import TTFont
    face = TTFont(path)
    return face.getGlyphSet(), face.getBestCmap(), face["head"].unitsPerEm


@lru_cache(maxsize=2048)
def _outline(path, name):
    from fontTools.pens.svgPathPen import SVGPathPen
    glyphs, _, _ = _face(path)
    pen = SVGPathPen(glyphs)
    glyphs[name].draw(pen)
    return pen.getCommands()


_ANCHORS = {"start": ("ls", 0), "middle": ("ms", .5), "end": ("rs", 1)}


def _label(root, x, y, value, size, fill, font, anchor):
    # Keep Latin glyphs independent so that each SVG origin can match Pillow.
    face = _font(font, size)
    path = face.path
    try:
        if not isinstance(path, (str, Path)):
            raise ImportError
        _, cmap, em = _face(path)
    except ImportError:
        attrs = {"font-size": str(size), "text-anchor": anchor, "font-family": face.getname()[0]}
        ET.SubElement(root, "text", x=str(x), y=str(y), fill=fill, **attrs).text = value
        return
    group = ET.SubElement(root, "g", fill=fill, role="img", attrib={"aria-label": value})
    ET.SubElement(group, "title").text = value
    ratio = size / em
    layout = _layout(face)
    x -= _ANCHORS[anchor][1] * face.getlength(value, **layout)
    for i, char in enumerate(value):
        d = _outline(path, cmap.get(ord(char), ".notdef"))
        if d:
            # Include pair kerning between this glyph and its predecessor.
            offset = face.getlength(value[:i+1], **layout) - face.getlength(char, **layout)
            transform = f"translate({x+offset:.4f} {y}) scale({ratio:.9g} {-ratio:.9g})"
            ET.SubElement(group, "path", d=d, transform=transform)


def _layout(face):
    return {"features": ["-liga", "-clig"]} if face.layout_engine == ImageFont.Layout.RAQM else {}


class Scene:
    """Chain primitives in painting order. Coordinates use the top-left origin."""

    def __init__(self, width, height, background="#ffffff"):
        self.width, self.height = width, height
        self._items = []
        self.rect(0, 0, width, height, background)

    def _add(self, kind, color, *args):
        if color is not None:
            color = "#%02x%02x%02x" % ImageColor.getrgb(color)
        self._items.append((kind, color, args))
        return self

    def rect(self, x, y, w, h, fill, radius=0):
        return self._add("rect", fill, x, y, w, h, min(radius, w/2, h/2))

    def circle(self, x, y, r, fill):
        return self._add("circle", fill, x, y, r)

    def line(self, x1, y1, x2, y2, stroke, width=1):
        return self.polyline([(x1, y1), (x2, y2)], stroke, width)

    def polyline(self, points, stroke, width=1):
        return self._add("polyline", stroke, tuple(points), width)

    def polygon(self, points, fill):
        return self._add("polygon", fill, tuple(points))

    def text(self, x, y, value, size, fill, font=None, anchor="start"):
        if anchor not in _ANCHORS:
            raise ValueError(f"Unknown text anchor {anchor!r}")
        return self._add("text", fill, x, y, str(value), size, font, anchor)

    def bitmap(self, x, y, w, h, image):
        return self._add("image", None, x, y, w, h, image.convert("RGBA"))

    def image(self, scale=1):
        if scale <= 0:
            raise ValueError("Scale must be positive")
        def px(v):
            return round(scale * v)
        canvas = Image.new("RGB", (px(self.width), px(self.height)))
        draw = ImageDraw.Draw(canvas)
        for kind, color, args in self._items:
            if kind == "rect":
                x, y, w, h, r = args
                if px(x+w) > px(x) and px(y+h) > px(y):
                    box = (px(x), px(y), px(x+w)-1, px(y+h)-1)
                    draw.rounded_rectangle(box, radius=px(r), fill=color)
            elif kind == "circle":
                x, y, r = args
                draw.ellipse((px(x-r), px(y-r), px(x+r), px(y+r)), fill=color)
            elif kind in ("polyline", "polygon"):
                points = [(px(x), px(y)) for x, y in args[0]]
                if kind == "polygon" and len(points) >= 3:
                    draw.polygon(points, fill=color)
                elif kind == "polyline" and len(points) >= 2:
                    width = max(1, px(args[1]))
                    draw.line(points, fill=color, width=width, joint="curve")
                    if width > 1:
                        for x, y in (points[0], points[-1]):
                            r = (width-1)/2
                            draw.ellipse((x-r, y-r, x+r, y+r), fill=color)
            elif kind == "text":
                x, y, value, size, font, anchor = args
                face = _font(font, max(1, px(size)))
                draw.text((px(x), px(y)), value, font=face, fill=color, anchor=_ANCHORS[anchor][0], **_layout(face))
            elif kind == "image":
                x, y, w, h, source = args
                patch = source.resize((px(w), px(h)), Image.Resampling.LANCZOS)
                canvas.paste(patch, (px(x), px(y)), patch)
        return canvas

    def svg(self):
        root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", width=str(self.width),
                             height=str(self.height), viewBox=f"0 0 {self.width} {self.height}")
        for kind, color, args in self._items:
            if kind == "rect":
                x, y, w, h, r = map(str, args)
                ET.SubElement(root, kind, x=x, y=y, width=w, height=h, rx=r, fill=color)
            elif kind == "circle":
                x, y, r = map(str, args)
                ET.SubElement(root, kind, cx=x, cy=y, r=r, fill=color)
            elif kind in ("polyline", "polygon"):
                coords = " ".join(f"{x},{y}" for x, y in args[0])
                if kind == "polygon":
                    ET.SubElement(root, kind, points=coords, fill=color)
                else:
                    style = {"stroke-width": str(args[1]), "stroke-linecap": "round", "stroke-linejoin": "round"}
                    ET.SubElement(root, kind, points=coords, stroke=color, fill="none", **style)
            elif kind == "text":
                x, y, value, size, font, anchor = args
                _label(root, x, y, value, size, color, font, anchor)
            elif kind == "image":
                x, y, w, h = map(str, args[:4])
                buf = BytesIO()
                args[4].save(buf, format="PNG")
                href = "data:image/png;base64," + b64encode(buf.getvalue()).decode("ascii")
                ET.SubElement(root, kind, x=x, y=y, width=w, height=h, href=href, preserveAspectRatio="none")
        return ET.tostring(root, encoding="unicode")

    def save(self, path, scale=1):
        path = Path(path)
        if path.suffix.lower() == ".svg":
            path.write_text(self.svg(), encoding="utf-8")
        else:
            self.image(scale).save(path)
        return self
