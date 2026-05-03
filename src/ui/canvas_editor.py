import tkinter as tk
from ..core.geometry import Rect, MIN_RECT, COL_PREVIEW, COL_SELECTED, COL_NORMAL, COL_HANDLE, HANDLE_SIZE

class RectangleEditor:
    """
    Owns a list[Rect] for the current page.
    Supports: draw, select, move, resize (8 handles), delete, undo.
    All rect data is in image-space; canvas-space = image-space × scale.
    """

    def __init__(self, canvas: tk.Canvas, scale_fn, on_change=None):
        self._cv        = canvas
        self._sfn       = scale_fn     # () -> float
        self._on_change = on_change
        self._rects: list[Rect] = []
        self._sel: Rect | None  = None
        self._undo_stack: list  = []   # list of list[Rect]

        # interaction state
        self._mode    = "idle"   # idle | draw | move | resize
        self._press   = (0.0, 0.0)   # canvas coords at ButtonPress
        self._origin  = None    # clone of rect before drag
        self._which   = None    # resize handle compass
        self._prev_id = None    # preview rect canvas-id

        canvas.bind("<ButtonPress-1>",   self._press_cb)
        canvas.bind("<B1-Motion>",       self._motion_cb)
        canvas.bind("<ButtonRelease-1>", self._release_cb)
        canvas.bind("<Button-3>",        self._rclick_cb)

    @property
    def scale(self): return self._sfn()

    def load(self, rects: list[Rect]):
        self._rects = rects
        self._sel   = None
        self._undo_stack.clear()
        self.redraw()

    def add_rects(self, rects_coords):
        if not rects_coords: return
        self._push_undo()
        for (x1, y1, x2, y2) in rects_coords:
            self._rects.append(Rect(x1, y1, x2, y2))
        self.redraw()
        self._notify()

    def get(self) -> list[Rect]:
        return self._rects

    def delete_selected(self):
        if self._sel and self._sel in self._rects:
            self._push_undo()
            self._rects.remove(self._sel)
            self._sel = None
            self.redraw(); self._notify()

    def clear_all(self):
        if self._rects:
            self._push_undo()
            self._rects.clear()
            self._sel = None
            self.redraw(); self._notify()

    def undo(self) -> bool:
        if self._undo_stack:
            self._rects = self._undo_stack.pop()
            self._sel   = None
            self.redraw(); self._notify()
            return True
        return False

    def redraw(self):
        self._cv.delete("rl")   # rect layer tag
        s = self.scale
        for r in self._rects:
            sel = r is self._sel
            col = COL_SELECTED if sel else COL_NORMAL
            lw  = 3 if sel else 2
            x1, y1, x2, y2 = r.cv(s)
            self._cv.create_rectangle(x1, y1, x2, y2,
                                      outline=col, width=lw, tags="rl")
            if sel:
                for hx, hy, _, _ in r.handles(s):
                    hs = HANDLE_SIZE
                    self._cv.create_rectangle(
                        hx-hs, hy-hs, hx+hs, hy+hs,
                        fill=COL_HANDLE, outline=col, width=1, tags="rl")

    def _push_undo(self):
        self._undo_stack.append([r.clone() for r in self._rects])
        if len(self._undo_stack) > 60:
            self._undo_stack.pop(0)

    def _notify(self):
        if self._on_change: self._on_change()

    def _ic(self, cx, cy):
        s = self.scale
        return cx/s, cy/s

    def _press_cb(self, e):
        cx = self._cv.canvasx(e.x)
        cy = self._cv.canvasy(e.y)
        s  = self.scale

        if self._sel:
            which, cur = self._sel.hit_handle(cx, cy, s)
            if which:
                self._push_undo()
                self._mode   = "resize"
                self._press  = (cx, cy)
                self._which  = which
                self._origin = self._sel.clone()
                self._cv.config(cursor=cur or "sizing")
                return

        for r in reversed(self._rects):
            if r.contains(cx, cy, s):
                self._sel = r
                self._push_undo()
                self._mode   = "move"
                self._press  = (cx, cy)
                self._origin = r.clone()
                self._cv.config(cursor="fleur")
                self.redraw()
                return

        self._sel   = None
        self._mode  = "draw"
        self._press = (cx, cy)
        self.redraw()

    def _motion_cb(self, e):
        cx = self._cv.canvasx(e.x)
        cy = self._cv.canvasy(e.y)
        px, py = self._press

        if self._mode == "draw":
            if self._prev_id:
                self._cv.delete(self._prev_id)
            self._prev_id = self._cv.create_rectangle(
                px, py, cx, cy,
                outline=COL_PREVIEW, width=2, dash=(5,3), tags="rl")

        elif self._mode == "move":
            dx, dy = (cx-px)/self.scale, (cy-py)/self.scale
            o = self._origin
            w, h = o.x2-o.x1, o.y2-o.y1
            self._sel.x1 = o.x1+dx; self._sel.y1 = o.y1+dy
            self._sel.x2 = o.x1+dx+w; self._sel.y2 = o.y1+dy+h
            self.redraw()

        elif self._mode == "resize":
            dx, dy = (cx-px)/self.scale, (cy-py)/self.scale
            o = self._origin
            self._sel.x1=o.x1; self._sel.y1=o.y1
            self._sel.x2=o.x2; self._sel.y2=o.y2
            self._sel.apply_resize(self._which, dx, dy)
            self.redraw()

    def _release_cb(self, e):
        if self._mode == "draw":
            if self._prev_id:
                self._cv.delete(self._prev_id)
                self._prev_id = None
            cx = self._cv.canvasx(e.x)
            cy = self._cv.canvasy(e.y)
            px, py = self._press
            ix1, iy1 = self._ic(min(px,cx), min(py,cy))
            ix2, iy2 = self._ic(max(px,cx), max(py,cy))
            if (ix2-ix1) > MIN_RECT and (iy2-iy1) > MIN_RECT:
                self._push_undo()
                r = Rect(ix1, iy1, ix2, iy2)
                self._rects.append(r)
                self._sel = r
                self._notify()
            self.redraw()

        elif self._mode in ("move", "resize"):
            self._notify()
            self.redraw()

        self._mode = "idle"
        self._cv.config(cursor="crosshair")

    def _rclick_cb(self, e):
        cx = self._cv.canvasx(e.x)
        cy = self._cv.canvasy(e.y)
        s  = self.scale
        for r in reversed(self._rects):
            if r.contains(cx, cy, s):
                self._push_undo()
                if self._sel is r: self._sel = None
                self._rects.remove(r)
                self.redraw(); self._notify()
                return
