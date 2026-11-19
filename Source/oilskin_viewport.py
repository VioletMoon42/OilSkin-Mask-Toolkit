"""Canvas geometry shared by the DDS editor and the read-only mask preview."""
from math import ceil, floor
import sys
from PIL import Image


def wheel_steps(event):
    if getattr(event, "num", None) in (4, 5):
        return 1 if event.num == 4 else -1
    return event.delta if sys.platform == "darwin" else event.delta / 120


class AtlasViewport:
    """Position in canvas pixels, scale in canvas pixels per source texel."""

    def __init__(self, image_size, canvas_size):
        self.image_size = image_size
        self.canvas_size = tuple(max(1, v) for v in canvas_size)
        self.x_ramp = Image.new("I", (image_size[0], 1))
        self.y_ramp = Image.new("I", (1, image_size[1]))
        self.x_ramp.putdata(range(image_size[0]))
        self.y_ramp.putdata(range(image_size[1]))
        self.fit()

    @property
    def fit_scale(self):
        return min(screen / texels for screen, texels in zip(self.canvas_size, self.image_size))

    def fit(self):
        self.fitting = True
        self.scale = self.fit_scale
        self._position([(screen - texels * self.scale) / 2
                        for screen, texels in zip(self.canvas_size, self.image_size)])

    def resize(self, size):
        size = tuple(max(1, v) for v in size)
        if size != self.canvas_size:
            old = self.canvas_size
            self.canvas_size = size
            if self.fitting:
                self.fit()
            else:
                self._position([p + (n - o) / 2 for p, n, o in zip(self.origin, size, old)])

    def scale_to(self, scale, anchor=None):
        new = min(max(64, self.fit_scale * 4), max(min(1 / 16, self.fit_scale / 4), scale))
        if anchor is None:
            anchor = tuple(v / 2 for v in self.canvas_size)
        else:
            anchor = (anchor[0] + 0.5, anchor[1] + 0.5)
        # Use the displayed crop, including its rasterized outer edges, as the
        # anchor. This also works on a very narrow atlas fitted into the frame.
        source_anchor = [lo + (pixel - offset) * (hi - lo) / span
                         for pixel, offset, span, lo, hi in
                         zip(anchor, self.offset, self.view_size, self.box[:2], self.box[2:])]
        self.fitting = False
        self.scale = new
        self._position([a - texel * new for a, texel in zip(anchor, source_anchor)])

    def zoom_step(self, steps, anchor=None):
        if steps:
            self.scale_to(self.scale * 1.25 ** max(-32, min(32, steps)), anchor)

    def pan_by(self, dx, dy):
        if dx or dy:
            self.fitting = False
            self._position((self.origin[0] + dx, self.origin[1] + dy))

    def _position(self, proposed):
        origin, offset, size, start, end = [], [], [], [], []
        for pos, texels, screen in zip(proposed, self.image_size, self.canvas_size):
            extent = texels * self.scale
            # The image can be dragged past the frame edge to inspect its border,
            # but at least half the smaller of the image and the frame stays visible.
            visible = min(screen, extent) / 2
            pos = max(visible - extent, min(screen - visible, pos))
            if self.scale == 1:
                pos = round(pos)
            lo, hi = max(0, ceil(pos)), min(screen, floor(pos + extent))
            if self.fitting:
                displayed = min(screen, max(1, round(extent)))
                lo = (screen - displayed) // 2
                hi, a, b = lo + displayed, 0.0, float(texels)
            elif hi <= lo:  # One-pixel slivers on narrow, zoomed-out atlases.
                lo = max(0, min(screen - 1, floor(pos + extent / 2)))
                hi, a, b = lo + 1, 0.0, float(texels)
            else:
                a = max(0.0, (lo - pos) / self.scale)
                b = min(float(texels), (hi - pos) / self.scale)
            origin.append(pos)
            offset.append(lo)
            size.append(hi - lo)
            start.append(a)
            end.append(b)
        self.origin, self.offset, self.view_size = tuple(origin), tuple(offset), tuple(size)
        self.box = (*start, *end)
        self.pixel_map = None

    def uv_point(self, x, y):
        """Sample the same texel as the nearest-neighbour Pillow viewport."""
        x, y = x - self.offset[0], y - self.offset[1]
        w, h = self.view_size
        if not (0 <= x < w and 0 <= y < h):
            return None
        if self.pixel_map is None:
            # At half-texel ties Pillow's native rounding depends on the affine
            # step. Resample inexpensive index ramps through that same code path.
            x0, y0, x1, y1 = self.box
            self.pixel_map = (self.x_ramp.resize((w, 1), Image.Resampling.NEAREST, box=(x0, 0, x1, 1)),
                              self.y_ramp.resize((1, h), Image.Resampling.NEAREST, box=(0, y0, 1, y1)))
        xs, ys = self.pixel_map
        return xs.getpixel((x, 0)), ys.getpixel((0, y))
