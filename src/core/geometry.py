# ═══════════════════════════════════════════════
#  Constants
# ═══════════════════════════════════════════════
HANDLE_SIZE  = 7    # half-size of drawn handle square (canvas px)
HANDLE_HIT   = 10   # hit-test radius (canvas px)
MIN_RECT     = 12   # minimum rect dimension (image px)
COL_NORMAL   = "#00cc44"
COL_SELECTED = "#ffcc00"
COL_HANDLE   = "#ffffff"
COL_PREVIEW  = "#00cc44"

# ═══════════════════════════════════════════════
#  Rect  – one user-drawn rectangle
# ═══════════════════════════════════════════════
class Rect:
    _ctr = 0

    def __init__(self, x1, y1, x2, y2):
        Rect._ctr += 1
        self.uid = Rect._ctr
        self.x1, self.y1 = float(min(x1, x2)), float(min(y1, y2))
        self.x2, self.y2 = float(max(x1, x2)), float(max(y1, y2))

    # ── geometry helpers ──────────────────────

    def clone(self):
        r = Rect(self.x1, self.y1, self.x2, self.y2)
        r.uid = self.uid
        return r

    def cv(self, s):
        """Canvas coordinates at scale s."""
        return self.x1*s, self.y1*s, self.x2*s, self.y2*s

    def contains(self, cx, cy, s):
        x1, y1, x2, y2 = self.cv(s)
        return x1 <= cx <= x2 and y1 <= cy <= y2

    def handles(self, s):
        """8 handles → list of (cx, cy, tk_cursor, compass)."""
        x1, y1, x2, y2 = self.cv(s)
        mx, my = (x1+x2)/2, (y1+y2)/2
        return [
            (x1, y1, "top_left_corner",    "NW"),
            (mx, y1, "top_side",           "N"),
            (x2, y1, "top_right_corner",   "NE"),
            (x2, my, "right_side",         "E"),
            (x2, y2, "bottom_right_corner","SE"),
            (mx, y2, "bottom_side",        "S"),
            (x1, y2, "bottom_left_corner", "SW"),
            (x1, my, "left_side",          "W"),
        ]

    def hit_handle(self, cx, cy, s):
        for hx, hy, cur, which in self.handles(s):
            if abs(cx-hx) <= HANDLE_HIT and abs(cy-hy) <= HANDLE_HIT:
                return which, cur
        return None, None

    def apply_resize(self, which, dx, dy):
        """Adjust edge(s) by image-space delta."""
        if "N" in which: self.y1 = min(self.y1+dy, self.y2 - MIN_RECT)
        if "S" in which: self.y2 = max(self.y2+dy, self.y1 + MIN_RECT)
        if "W" in which: self.x1 = min(self.x1+dx, self.x2 - MIN_RECT)
        if "E" in which: self.x2 = max(self.x2+dx, self.x1 + MIN_RECT)

    def crop_coords(self, img_w, img_h):
        return (max(0, int(self.x1)), max(0, int(self.y1)),
                min(img_w, int(self.x2)), min(img_h, int(self.y2)))
