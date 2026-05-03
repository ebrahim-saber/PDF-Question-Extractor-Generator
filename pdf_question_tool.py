#!/usr/bin/env python3
"""
PDF Question Sheet Processor
Manual rectangle selection + elegant A4 output with Arabic 'الحل' separator.
Draw rectangles around questions, resize by dragging handles, export as PDF.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading, os, io, sys, copy
from datetime import datetime
from pathlib import Path

try:
    from pdf2image import convert_from_path
    from PIL import Image, ImageTk, ImageDraw, ImageFont
    import numpy as np
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.lib.units import inch
    from reportlab.lib.utils import ImageReader
except ImportError as e:
    print(f"Missing dependency: {e}")
    print("pip install pdf2image Pillow reportlab numpy")
    sys.exit(1)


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
FONT_PATH    = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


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


# ═══════════════════════════════════════════════
#  RectangleEditor  – all canvas interaction
# ═══════════════════════════════════════════════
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

    # ── public API ────────────────────────────

    @property
    def scale(self): return self._sfn()

    def load(self, rects: list[Rect]):
        self._rects = rects
        self._sel   = None
        self._undo_stack.clear()
        self.redraw()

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

    # ── private ───────────────────────────────

    def _push_undo(self):
        self._undo_stack.append([r.clone() for r in self._rects])
        if len(self._undo_stack) > 60:
            self._undo_stack.pop(0)

    def _notify(self):
        if self._on_change: self._on_change()

    def _ic(self, cx, cy):
        """Canvas → image coords."""
        s = self.scale
        return cx/s, cy/s

    def _press_cb(self, e):
        cx = self._cv.canvasx(e.x)
        cy = self._cv.canvasy(e.y)
        s  = self.scale

        # 1. Handle hit on selected rect?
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

        # 2. Click inside any rect → select + start move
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

        # 3. Empty area → start drawing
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


# ═══════════════════════════════════════════════
#  PDFProcessor  – data layer
# ═══════════════════════════════════════════════
class PDFProcessor:
    def __init__(self):
        self.pdf_path   = None
        self.page_images: list[Image.Image] = []
        self.page_rects : list[list[Rect]]  = []
        self.accepted   : list[dict]        = []
        self._undo_stack: list              = []
        self.processed  : set = set()
        self.skipped    : set = set()

    def load_pdf(self, path, dpi=200, progress_cb=None):
        self.__init__()
        self.pdf_path = path
        imgs = convert_from_path(path, dpi=dpi)
        for i, img in enumerate(imgs):
            self.page_images.append(img)
            self.page_rects.append([])
            if progress_cb: progress_cb(i+1, len(imgs))
        return len(imgs)

    def accept_page(self, idx: int, rects: list[Rect]):
        self._undo_stack.append(copy.deepcopy(self.accepted))
        img = self.page_images[idx]
        for r in rects:
            x1,y1,x2,y2 = r.crop_coords(img.width, img.height)
            if x2>x1 and y2>y1:
                self.accepted.append({"page": idx+1,
                                      "image": img.crop((x1,y1,x2,y2))})
        self.processed.add(idx)

    def undo_accept(self):
        if self._undo_stack:
            self.accepted = self._undo_stack.pop()
            return True
        return False

    def skip_page(self, idx):
        self.skipped.add(idx)
        self.processed.add(idx)

    @property
    def total_pages(self): return len(self.page_images)

    def stats(self):
        return dict(total_pages=self.total_pages,
                    accepted_pages=len(self.processed-self.skipped),
                    skipped_pages=len(self.skipped),
                    total_questions=len(self.accepted))


# ═══════════════════════════════════════════════
#  PDFGenerator  – elegant A4 output
# ═══════════════════════════════════════════════
class PDFGenerator:
    PW, PH    = A4
    MARGIN    = 0.45 * inch
    SEP_H     = 28
    ANS_MIN   = 130
    BLOCK_GAP = 10
    FRAME_CLR = (0.58, 0.58, 0.68)
    FRAME_R   = 5

    def _sep_image(self, w_pt, h_pt) -> Image.Image:
        sc = 2
        W, H = int(w_pt*sc), int(h_pt*sc)
        img  = Image.new("RGBA", (W,H), (255,255,255,0))
        draw = ImageDraw.Draw(img)
        font = None
        if os.path.exists(FONT_PATH):
            try: font = ImageFont.truetype(FONT_PATH, int(13*sc))
            except: pass
        font = font or ImageFont.load_default()
        text = "الحل"
        bb   = draw.textbbox((0,0), text, font=font)
        tw, th = bb[2]-bb[0], bb[3]-bb[1]
        tx = (W-tw)//2; ty = (H-th)//2 - int(sc)
        my = H//2; gap = int(10*sc); lw = max(1, int(1.3*sc))
        lc = (95, 95, 140, 210); tc = (40, 40, 72, 255)
        draw.line([(int(.03*W), my), (tx-gap, my)],   fill=lc, width=lw)
        draw.line([(tx+tw+gap, my), (int(.97*W), my)],fill=lc, width=lw)
        draw.text((tx, ty), text, font=font, fill=tc)
        return img.resize((int(w_pt), int(h_pt)), Image.LANCZOS)

    def generate(self, questions: list[dict], out_path: str, qpp=1) -> int:
        qpp = max(1, min(4, qpp))
        M   = self.MARGIN
        AW  = self.PW - 2*M
        AH  = self.PH - 2*M
        bh  = (AH - self.BLOCK_GAP*(qpp-1)) / qpp
        c   = rl_canvas.Canvas(out_path, pagesize=A4)
        out_pages = 0

        for pg in range(0, len(questions), qpp):
            grp = questions[pg:pg+qpp]
            out_pages += 1
            for slot, q in enumerate(grp):
                img: Image.Image = q["image"]
                iw, ih = img.size
                bb = self.PH - M - (slot+1)*bh - slot*self.BLOCK_GAP
                bt = bb + bh
                pad = 8
                iX  = M + pad; iW = AW - 2*pad
                iTop = bt - pad; iBot = bb + pad
                max_ih = max(30, (iTop-iBot) - self.SEP_H - self.ANS_MIN)
                sc  = min(iW/iw, max_ih/ih, 1.0)
                dw, dh = iw*sc, ih*sc

                # elegant frame
                c.setStrokeColorRGB(*self.FRAME_CLR)
                c.setLineWidth(0.75)
                c.roundRect(M, bb, AW, bh, self.FRAME_R, stroke=1, fill=0)

                # question image (horizontally centered)
                xi = M + (AW-dw)/2; yi = iTop - dh
                buf = io.BytesIO()
                img.save(buf, format="PNG"); buf.seek(0)
                c.drawImage(ImageReader(buf), xi, yi, width=dw, height=dh)

                # separator
                sy = yi - 4 - self.SEP_H
                sep = self._sep_image(iW, self.SEP_H)
                sb  = io.BytesIO(); sep.save(sb, format="PNG"); sb.seek(0)
                c.drawImage(ImageReader(sb), iX, sy,
                            width=iW, height=self.SEP_H, mask="auto")

            c.showPage()

        c.save()
        return out_pages


# ═══════════════════════════════════════════════
#  GUIApp  – main window
# ═══════════════════════════════════════════════
class GUIApp:
    ZOOMS = [0.35, 0.45, 0.55, 0.70, 0.85, 1.0, 1.20, 1.50]
    ZI0   = 3   # default zoom index (0.70)

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("PDF Question Sheet Processor")
        self.root.geometry("1200x870")
        self.root.minsize(920, 680)

        self.proc  = PDFProcessor()
        self.gen   = PDFGenerator()
        self.cur   = 0
        self.zi    = self.ZI0
        self._img  = None   # ImageTk reference

        self._build_ui()
        self._bind_keys()

    # ── UI construction ────────────────────────

    def _build_ui(self):
        self._menu()
        self._toolbar()
        self._canvas_area()
        self._statusbar()
        self._progressbar()

    def _menu(self):
        mb = tk.Menu(self.root)

        fm = tk.Menu(mb, tearoff=0)
        fm.add_command(label="Open PDF…",  command=self._open,   accelerator="Ctrl+O")
        fm.add_separator()
        fm.add_command(label="Export PDF", command=self._export, accelerator="Ctrl+E")
        fm.add_separator()
        fm.add_command(label="Quit",       command=self._quit,   accelerator="Ctrl+Q")
        mb.add_cascade(label="File", menu=fm)

        em = tk.Menu(mb, tearoff=0)
        em.add_command(label="Undo",              command=self._undo,       accelerator="Z")
        em.add_command(label="Delete selected",   command=self._del_sel,    accelerator="Delete")
        em.add_command(label="Clear all rects",   command=self._clear,      accelerator="C")
        mb.add_cascade(label="Edit", menu=em)

        hm = tk.Menu(mb, tearoff=0)
        hm.add_command(label="Keyboard Shortcuts", command=self._help)
        mb.add_cascade(label="Help", menu=hm)
        self.root.config(menu=mb)

    def _toolbar(self):
        tb = ttk.Frame(self.root, relief="raised", padding=5)
        tb.pack(fill="x", side="top")

        # ── row 1: nav + editing ──────────────────────────────────────────
        r1 = ttk.Frame(tb); r1.pack(fill="x")

        def B(parent, text, cmd, w=9):
            return ttk.Button(parent, text=text, command=cmd, width=w)

        B(r1, "◀ Prev",    self._prev).pack(side="left", padx=2)
        B(r1, "Next ▶",    self._next).pack(side="left", padx=2)
        ttk.Separator(r1, orient="vertical").pack(side="left", fill="y", padx=4)
        B(r1, "✔ Accept",  self._accept).pack(side="left", padx=2)
        B(r1, "⏭ Skip",   self._skip).pack(side="left", padx=2)
        ttk.Separator(r1, orient="vertical").pack(side="left", fill="y", padx=4)
        B(r1, "✕ Clear",   self._clear).pack(side="left", padx=2)
        B(r1, "↩ Undo",    self._undo).pack(side="left", padx=2)
        B(r1, "🗑 Delete",  self._del_sel, w=10).pack(side="left", padx=2)
        ttk.Separator(r1, orient="vertical").pack(side="left", fill="y", padx=4)
        B(r1, "🔍+", self._zoom_in,  w=4).pack(side="left", padx=1)
        B(r1, "🔍-", self._zoom_out, w=4).pack(side="left", padx=1)
        self.zoom_lbl = ttk.Label(r1, text="70%", width=5)
        self.zoom_lbl.pack(side="left")

        # ── row 2: questions/page + export ───────────────────────────────
        r2 = ttk.Frame(tb); r2.pack(fill="x", pady=(4, 0))
        ttk.Label(r2, text="Questions per output page:").pack(side="left", padx=(2, 5))
        self.qpp = tk.IntVar(value=1)
        ttk.Spinbox(r2, from_=1, to=4, textvariable=self.qpp,
                    width=4, state="readonly").pack(side="left")
        ttk.Label(r2, text=" (1–4)", foreground="#777").pack(side="left")
        ttk.Separator(r2, orient="vertical").pack(side="left", fill="y", padx=10)
        B(r2, "📤  Export PDF", self._export, w=15).pack(side="left", padx=2)

    def _canvas_area(self):
        frm = ttk.Frame(self.root); frm.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(frm, bg="#3c3c3c",
                                highlightthickness=0, cursor="crosshair")
        vb = ttk.Scrollbar(frm, orient="vertical",   command=self.canvas.yview)
        hb = ttk.Scrollbar(frm, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vb.set, xscrollcommand=hb.set)
        hb.pack(side="bottom", fill="x")
        vb.pack(side="right",  fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        # scroll with wheel
        self.canvas.bind("<MouseWheel>",
            lambda e: self.canvas.yview_scroll(-1 if e.delta>0 else 1, "units"))
        self.canvas.bind("<Button-4>",
            lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind("<Button-5>",
            lambda e: self.canvas.yview_scroll( 1, "units"))

        self.editor = RectangleEditor(
            self.canvas,
            scale_fn  = lambda: self.ZOOMS[self.zi],
            on_change = self._update_status,
        )

    def _statusbar(self):
        sb = ttk.Frame(self.root, relief="sunken", padding=3)
        sb.pack(fill="x", side="bottom")
        self.page_lbl   = ttk.Label(sb, text="No file loaded",         width=24)
        self.page_lbl.pack(side="left")
        ttk.Separator(sb, orient="vertical").pack(side="left", fill="y", padx=4)
        self.q_lbl      = ttk.Label(sb, text="Rects: 0  |  Saved: 0",  width=26)
        self.q_lbl.pack(side="left")
        ttk.Separator(sb, orient="vertical").pack(side="left", fill="y", padx=4)
        self.stat_lbl   = ttk.Label(sb, text="Open a PDF to begin")
        self.stat_lbl.pack(side="left")

    def _progressbar(self):
        pf = ttk.Frame(self.root, padding=2); pf.pack(fill="x", side="bottom")
        self.progress = ttk.Progressbar(pf, orient="horizontal",
                                        mode="determinate", length=400)
        self.progress.pack(side="left", padx=4)
        self.prog_lbl = ttk.Label(pf, text="0%")
        self.prog_lbl.pack(side="left")

    def _bind_keys(self):
        self.root.bind("n",           lambda e: self._next())
        self.root.bind("p",           lambda e: self._prev())
        self.root.bind("a",           lambda e: self._accept())
        self.root.bind("c",           lambda e: self._clear())
        self.root.bind("z",           lambda e: self._undo())
        self.root.bind("s",           lambda e: self._skip())
        self.root.bind("<Delete>",    lambda e: self._del_sel())
        self.root.bind("<Control-e>", lambda e: self._export())
        self.root.bind("<Control-o>", lambda e: self._open())
        self.root.bind("<Control-q>", lambda e: self._quit())

    # ── actions ────────────────────────────────

    def _open(self):
        path = filedialog.askopenfilename(
            title="Select PDF",
            filetypes=[("PDF Files","*.pdf"),("All Files","*.*")])
        if not path: return
        self._set_stat("Loading PDF…")
        self.progress["value"] = 0

        def _load():
            try:
                def cb(cur, tot):
                    pct = int(cur/tot*60)
                    self.root.after(0, self._upd_prog, pct, f"Page {cur}/{tot}…")
                n = self.proc.load_pdf(path, dpi=200, progress_cb=cb)
                self.root.after(0, self._on_loaded, n)
            except Exception as ex:
                self.root.after(0, messagebox.showerror, "Error",
                                f"Failed to load PDF:\n{ex}")
        threading.Thread(target=_load, daemon=True).start()

    def _on_loaded(self, total):
        self.cur = 0
        self._set_stat(
            f"Loaded {total} pages  —  drag to draw rectangles around questions")
        self._show_page()

    def _show_page(self):
        if not self.proc.page_images: return
        scale = self.ZOOMS[self.zi]
        src   = self.proc.page_images[self.cur]
        nw    = int(src.width  * scale)
        nh    = int(src.height * scale)
        disp  = src.resize((nw, nh), Image.LANCZOS)

        self._img = ImageTk.PhotoImage(disp)
        self.canvas.delete("all")
        self.canvas.config(scrollregion=(0, 0, nw, nh))
        self.canvas.create_image(0, 0, anchor="nw", image=self._img)

        # load this page's rects into editor
        self.editor.load(self.proc.page_rects[self.cur])
        self._update_status()

    def _update_status(self):
        if not self.proc.page_images: return
        total = self.proc.total_pages
        rects = self.editor.get()
        self.page_lbl.config(text=f"Page: {self.cur+1}/{total}")
        self.q_lbl.config(
            text=f"Rects: {len(rects)}  |  Saved: {len(self.proc.accepted)}")

        tag = ""
        if   self.cur in self.proc.skipped:   tag = "  ⏭ Skipped"
        elif self.cur in self.proc.processed: tag = "  ✔ Accepted"
        self._set_stat(
            f"Drag to draw  |  Click to select  "
            f"|  Drag handles to resize  |  Right-click to delete{tag}")

        pct = int(len(self.proc.processed) / max(1,total) * 100)
        self._upd_prog(pct, f"{pct}%")

    def _save_page_rects(self):
        if self.proc.page_images:
            self.proc.page_rects[self.cur] = self.editor.get()

    def _next(self):
        if self.cur < self.proc.total_pages - 1:
            self._save_page_rects()
            self.cur += 1; self._show_page()

    def _prev(self):
        if self.cur > 0:
            self._save_page_rects()
            self.cur -= 1; self._show_page()

    def _accept(self):
        if not self.proc.page_images: return
        rects = self.editor.get()
        if not rects:
            messagebox.showinfo("No Rectangles",
                "Draw at least one rectangle around a question first.")
            return
        self._save_page_rects()
        self.proc.accept_page(self.cur, rects)
        self._set_stat(f"✔ Accepted {len(rects)} question(s) from page {self.cur+1}")
        self._update_status()
        if self.cur < self.proc.total_pages - 1:
            self.cur += 1; self._show_page()

    def _skip(self):
        if not self.proc.page_images: return
        self._save_page_rects()
        self.proc.skip_page(self.cur)
        self._update_status()
        if self.cur < self.proc.total_pages - 1:
            self.cur += 1; self._show_page()

    def _clear(self):
        self.editor.clear_all()

    def _del_sel(self):
        self.editor.delete_selected()

    def _undo(self):
        if not self.editor.undo():
            if self.proc.undo_accept():
                self._set_stat("↩ Undone last accept")
                self._update_status()
            else:
                self._set_stat("Nothing to undo")

    def _zoom_in(self):
        if self.zi < len(self.ZOOMS) - 1:
            self.zi += 1
            self.zoom_lbl.config(text=f"{int(self.ZOOMS[self.zi]*100)}%")
            self._show_page()

    def _zoom_out(self):
        if self.zi > 0:
            self.zi -= 1
            self.zoom_lbl.config(text=f"{int(self.ZOOMS[self.zi]*100)}%")
            self._show_page()

    def _export(self):
        if not self.proc.accepted:
            messagebox.showwarning("Nothing to Export",
                "Accept at least one page with rectangles first.")
            return
        stem = Path(self.proc.pdf_path).stem
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        out  = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF Files","*.pdf")],
            initialfile=f"{stem}_questions_{ts}.pdf",
            title="Save Question Sheet PDF")
        if not out: return

        qpp = self.qpp.get()
        self._set_stat(f"Generating PDF ({qpp} question(s) per page)…")

        def _run():
            try:
                pages = self.gen.generate(self.proc.accepted, out, qpp=qpp)
                s = self.proc.stats()
                msg = (f"PDF saved!\n\n"
                       f"File:              {out}\n\n"
                       f"Source pages:      {s['total_pages']}\n"
                       f"Pages accepted:    {s['accepted_pages']}\n"
                       f"Pages skipped:     {s['skipped_pages']}\n"
                       f"Questions saved:   {s['total_questions']}\n"
                       f"Output PDF pages:  {pages}")
                self.root.after(0, messagebox.showinfo, "Export Complete", msg)
                self.root.after(0, self._set_stat, "✔ Export complete")
                self.root.after(0, self._upd_prog, 100, "Done")
            except Exception as ex:
                self.root.after(0, messagebox.showerror, "Export Error", str(ex))

        threading.Thread(target=_run, daemon=True).start()

    def _help(self):
        messagebox.showinfo("Keyboard Shortcuts & Mouse",
            "KEYBOARD\n"
            "────────────────────────────────\n"
            "N / P          Next / Previous page\n"
            "A              Accept page (save rects as questions)\n"
            "S              Skip page\n"
            "C              Clear all rectangles on page\n"
            "Z              Undo\n"
            "Delete         Delete selected rectangle\n"
            "Ctrl+E         Export PDF\n"
            "Ctrl+O         Open PDF\n"
            "Ctrl+Q         Quit\n\n"
            "MOUSE\n"
            "────────────────────────────────\n"
            "Left-drag (empty area)  → draw new rectangle\n"
            "Left-click rect         → select it (turns yellow)\n"
            "Drag selected rect      → move it\n"
            "Drag corner/edge handle → resize it\n"
            "Right-click rect        → delete it instantly\n\n"
            "TIP: Zoom in for precise placement.")

    def _quit(self):
        if messagebox.askyesno("Quit", "Quit the application?"):
            self.root.destroy()

    def _set_stat(self, msg: str):
        self.stat_lbl.config(text=msg)

    def _upd_prog(self, v: int, lbl: str = ""):
        self.progress["value"] = v
        self.prog_lbl.config(text=lbl or f"{v}%")


# ═══════════════════════════════════════════════
#  Entry point
# ═══════════════════════════════════════════════
def main():
    root = tk.Tk()
    GUIApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()