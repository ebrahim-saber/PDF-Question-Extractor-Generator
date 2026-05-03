import tkinter as tk
import customtkinter as ctk
from tkinter import filedialog, messagebox
import threading
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageTk

from ..core.pdf_processor import PDFProcessor
from ..core.pdf_generator import PDFGenerator
from ..core.auto_detect import auto_detect_questions
from .canvas_editor import RectangleEditor

class GUIApp(ctk.CTk):
    ZOOMS = [0.35, 0.45, 0.55, 0.70, 0.85, 1.0, 1.20, 1.50]
    ZI0   = 3   # default zoom index (0.70)

    def __init__(self):
        super().__init__()
        
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")
        
        self.title("PDF Question Sheet Processor")
        self.geometry("1280x900")
        self.minsize(1000, 720)

        self.proc  = PDFProcessor()
        self.gen   = PDFGenerator()
        self.cur   = 0
        self.zi    = self.ZI0
        self._img  = None   

        # Grid layout for main window (1 row, 2 columns: sidebar, main_content)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self._build_ui()
        self._bind_keys()

    def _build_ui(self):
        self._sidebar()
        self._main_content()

    def _sidebar(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=280, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(8, weight=1) # spacer

        # App Title
        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="Questions Maker", font=ctk.CTkFont(size=26, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(30, 20))

        # File Section
        self.btn_open = ctk.CTkButton(self.sidebar_frame, text="📂 Open PDF File", command=self._open, height=45, font=ctk.CTkFont(size=15))
        self.btn_open.grid(row=1, column=0, padx=20, pady=10, sticky="ew")

        self.btn_export = ctk.CTkButton(self.sidebar_frame, text="📥 Export to PDF", command=self._export, height=45, fg_color="#2b8a3e", hover_color="#206a2f", font=ctk.CTkFont(size=15))
        self.btn_export.grid(row=2, column=0, padx=20, pady=10, sticky="ew")

        # Settings Section
        self.settings_label = ctk.CTkLabel(self.sidebar_frame, text="Output Settings", font=ctk.CTkFont(size=15, weight="bold"), text_color="#aaaaaa")
        self.settings_label.grid(row=3, column=0, padx=20, pady=(30, 10), sticky="w")
        
        self.qpp_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.qpp_frame.grid(row=4, column=0, padx=20, pady=5, sticky="ew")
        ctk.CTkLabel(self.qpp_frame, text="Questions / Page:", font=ctk.CTkFont(size=14)).pack(side="left")
        
        self.qpp_var = ctk.StringVar(value="2")
        self.qpp_menu = ctk.CTkOptionMenu(self.qpp_frame, values=["1", "2", "3", "4"], variable=self.qpp_var, width=70)
        self.qpp_menu.pack(side="right")

        self.sep_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.sep_frame.grid(row=5, column=0, padx=20, pady=5, sticky="ew")
        ctk.CTkLabel(self.sep_frame, text="Separator Text:", font=ctk.CTkFont(size=14)).pack(side="left")
        
        self.sep_var = ctk.StringVar(value="الحل")
        self.sep_entry = ctk.CTkEntry(self.sep_frame, textvariable=self.sep_var, width=70)
        self.sep_entry.pack(side="right")

        # Zoom Section
        self.zoom_lbl_title = ctk.CTkLabel(self.sidebar_frame, text="View Options", font=ctk.CTkFont(size=15, weight="bold"), text_color="#aaaaaa")
        self.zoom_lbl_title.grid(row=6, column=0, padx=20, pady=(30, 10), sticky="w")
        
        self.zoom_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.zoom_frame.grid(row=7, column=0, padx=20, pady=5, sticky="ew")
        
        self.btn_zoom_out = ctk.CTkButton(self.zoom_frame, text="➖", command=self._zoom_out, width=40)
        self.btn_zoom_out.pack(side="left")
        
        self.zoom_lbl = ctk.CTkLabel(self.zoom_frame, text="70%", width=60, font=ctk.CTkFont(size=14))
        self.zoom_lbl.pack(side="left", expand=True)
        
        self.btn_zoom_in = ctk.CTkButton(self.zoom_frame, text="➕", command=self._zoom_in, width=40)
        self.btn_zoom_in.pack(side="right")

        # Progress inside Sidebar
        self.prog_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.prog_frame.grid(row=8, column=0, padx=20, pady=20, sticky="sew")
        self.prog_lbl = ctk.CTkLabel(self.prog_frame, text="Ready", font=ctk.CTkFont(size=12))
        self.prog_lbl.pack(side="top", pady=5)
        self.progress = ctk.CTkProgressBar(self.prog_frame, height=8)
        self.progress.pack(side="top", fill="x")
        self.progress.set(0)

        # Help
        self.btn_help = ctk.CTkButton(self.sidebar_frame, text="ℹ️ Keyboard Shortcuts", command=self._help, fg_color="transparent", border_width=1, text_color=("gray10", "#DCE4EE"))
        self.btn_help.grid(row=10, column=0, padx=20, pady=20, sticky="ew")

    def _main_content(self):
        self.main_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.main_frame.grid(row=0, column=1, sticky="nsew")
        self.main_frame.grid_rowconfigure(1, weight=1) # Canvas takes remaining space
        self.main_frame.grid_columnconfigure(0, weight=1)

        # Top Navigation Bar
        self.nav_bar = ctk.CTkFrame(self.main_frame, height=70, corner_radius=0, fg_color="#222222")
        self.nav_bar.grid(row=0, column=0, sticky="ew")
        
        self.page_lbl = ctk.CTkLabel(self.nav_bar, text="No file loaded", font=ctk.CTkFont(size=18, weight="bold"))
        self.page_lbl.pack(side="left", padx=20, pady=20)

        nav_btns = ctk.CTkFrame(self.nav_bar, fg_color="transparent")
        nav_btns.pack(side="left", padx=30, pady=15)
        self.btn_prev = ctk.CTkButton(nav_btns, text="◀ Prev", command=self._prev, width=90, height=35)
        self.btn_prev.pack(side="left", padx=5)
        self.btn_next = ctk.CTkButton(nav_btns, text="Next ▶", command=self._next, width=90, height=35)
        self.btn_next.pack(side="left", padx=5)

        # Right side of nav bar
        action_btns = ctk.CTkFrame(self.nav_bar, fg_color="transparent")
        action_btns.pack(side="right", padx=20, pady=15)
        
        self.btn_auto = ctk.CTkButton(action_btns, text="🪄 Auto-Detect", command=self._auto_detect, width=130, height=40, fg_color="#6c5ce7", hover_color="#5f4ebd", font=ctk.CTkFont(weight="bold"))
        self.btn_auto.pack(side="left", padx=10)

        self.btn_skip = ctk.CTkButton(action_btns, text="⏭ Skip Page", command=self._skip, width=110, height=40, fg_color="#b85c00", hover_color="#914900", font=ctk.CTkFont(weight="bold"))
        self.btn_skip.pack(side="left", padx=10)

        self.btn_accept = ctk.CTkButton(action_btns, text="✔ Accept Page", command=self._accept, width=140, height=40, fg_color="#1f538d", font=ctk.CTkFont(weight="bold"))
        self.btn_accept.pack(side="left", padx=5)

        # Canvas Area
        self.canvas_container = ctk.CTkFrame(self.main_frame, corner_radius=15, fg_color="#1a1a1a")
        self.canvas_container.grid(row=1, column=0, sticky="nsew", padx=20, pady=20)
        
        self.canvas = tk.Canvas(self.canvas_container, bg="#2b2b2b", highlightthickness=0, cursor="crosshair")
        
        vb = ctk.CTkScrollbar(self.canvas_container, orientation="vertical", command=self.canvas.yview)
        hb = ctk.CTkScrollbar(self.canvas_container, orientation="horizontal", command=self.canvas.xview)
        
        self.canvas.configure(yscrollcommand=vb.set, xscrollcommand=hb.set)
        
        hb.pack(side="bottom", fill="x", padx=5, pady=5)
        vb.pack(side="right", fill="y", padx=5, pady=5)
        self.canvas.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-1 if e.delta>0 else 1, "units"))

        self.editor = RectangleEditor(
            self.canvas,
            scale_fn  = lambda: self.ZOOMS[self.zi],
            on_change = self._update_status,
        )

        # Bottom Edit Bar & Status
        self.bottom_bar = ctk.CTkFrame(self.main_frame, height=60, corner_radius=0, fg_color="#222222")
        self.bottom_bar.grid(row=2, column=0, sticky="ew")
        
        edit_btns = ctk.CTkFrame(self.bottom_bar, fg_color="transparent")
        edit_btns.pack(side="left", padx=20, pady=10)
        
        self.btn_clear = ctk.CTkButton(edit_btns, text="✕ Clear All", command=self._clear, width=100, height=35, fg_color="transparent", border_width=1)
        self.btn_clear.pack(side="left", padx=5)
        
        self.btn_undo = ctk.CTkButton(edit_btns, text="↩ Undo", command=self._undo, width=90, height=35, fg_color="transparent", border_width=1)
        self.btn_undo.pack(side="left", padx=5)
        
        self.btn_delete = ctk.CTkButton(edit_btns, text="🗑 Delete Selected", command=self._del_sel, width=140, height=35, fg_color="#8a2b2b", hover_color="#6a2020")
        self.btn_delete.pack(side="left", padx=20)
        
        # Stats on right of bottom bar
        self.q_lbl = ctk.CTkLabel(self.bottom_bar, text="Rects: 0  |  Saved: 0", font=ctk.CTkFont(size=15, weight="bold"), text_color="#3498db")
        self.q_lbl.pack(side="right", padx=30)
        
        self.stat_lbl = ctk.CTkLabel(self.bottom_bar, text="Open a PDF to begin", font=ctk.CTkFont(size=14))
        self.stat_lbl.pack(side="right", padx=20)

    def _bind_keys(self):
        self.bind("n",           lambda e: self._next())
        self.bind("p",           lambda e: self._prev())
        self.bind("a",           lambda e: self._accept())
        self.bind("<Return>",    lambda e: self._accept())
        self.bind("c",           lambda e: self._clear())
        self.bind("z",           lambda e: self._undo())
        self.bind("s",           lambda e: self._skip())
        self.bind("<Delete>",    lambda e: self._del_sel())
        self.bind("<Control-e>", lambda e: self._export())
        self.bind("<Control-o>", lambda e: self._open())

    # ── actions ────────────────────────────────
    def _open(self):
        path = filedialog.askopenfilename(
            title="Select PDF",
            filetypes=[("PDF Files","*.pdf"),("All Files","*.*")])
        if not path: return
        self._set_stat("Loading PDF…")
        self.progress.set(0)

        def _load():
            try:
                def cb(cur, tot):
                    pct = cur/tot
                    self.after(0, self._upd_prog, pct, f"Page {cur}/{tot}…")
                n = self.proc.load_pdf(path, dpi=300, progress_cb=cb)
                self.after(0, self._on_loaded, n)
            except Exception as ex:
                self.after(0, messagebox.showerror, "Error", f"Failed to load PDF:\n{ex}")
        threading.Thread(target=_load, daemon=True).start()

    def _on_loaded(self, total):
        self.cur = 0
        self._set_stat(f"Loaded {total} pages  —  drag to draw rectangles")
        self.prog_lbl.configure(text="Ready")
        self.progress.set(0)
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

        self.editor.load(self.proc.page_rects[self.cur])
        self._update_status()

    def _update_status(self):
        if not self.proc.page_images: return
        total = self.proc.total_pages
        rects = self.editor.get()
        self.page_lbl.configure(text=f"Page {self.cur+1} of {total}")
        self.q_lbl.configure(text=f"Rects: {len(rects)}   |   Saved: {len(self.proc.accepted)}")

        tag = ""
        if   self.cur in self.proc.skipped:   tag = "  (⏭ Skipped)"
        elif self.cur in self.proc.processed: tag = "  (✔ Accepted)"
        self._set_stat(f"Draw/Edit rectangles{tag}")

        pct = len(self.proc.processed) / max(1,total)
        self._upd_prog(pct, f"Processed {len(self.proc.processed)}/{total} pages")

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
            messagebox.showinfo("No Rectangles", "Draw at least one rectangle around a question first.")
            return
        self._save_page_rects()
        self.proc.accept_page(self.cur, rects)
        self._set_stat(f"✔ Accepted {len(rects)} question(s)")
        self._update_status()

    def _auto_detect(self):
        if not self.proc.page_images: return
        self._set_stat("Detecting questions...")
        self.btn_auto.configure(state="disabled")
        
        def _run():
            try:
                img = self.proc.page_images[self.cur]
                rects = auto_detect_questions(img)
                self.after(0, self._on_auto_detect_done, rects)
            except Exception as ex:
                self.after(0, messagebox.showerror, "Error", f"Detection failed:\n{ex}")
                self.after(0, self.btn_auto.configure, state="normal")
        threading.Thread(target=_run, daemon=True).start()

    def _on_auto_detect_done(self, rects):
        if rects:
            self.editor.add_rects(rects)
            self._set_stat(f"✔ Detected {len(rects)} potential questions")
        else:
            self._set_stat("No questions detected.")
        self.btn_auto.configure(state="normal")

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
            self.zoom_lbl.configure(text=f"{int(self.ZOOMS[self.zi]*100)}%")
            self._show_page()

    def _zoom_out(self):
        if self.zi > 0:
            self.zi -= 1
            self.zoom_lbl.configure(text=f"{int(self.ZOOMS[self.zi]*100)}%")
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

        qpp = int(self.qpp_var.get())
        sep_text = self.sep_var.get().strip() or "الحل"
        
        self._set_stat(f"Generating PDF ({qpp} question(s) per page)…")
        self.progress.set(0)

        def _run():
            try:
                pages = self.gen.generate(self.proc.accepted, out, qpp=qpp, sep_text=sep_text)
                s = self.proc.stats()
                msg = (f"PDF saved!\n\n"
                       f"File:              {out}\n\n"
                       f"Source pages:      {s['total_pages']}\n"
                       f"Pages accepted:    {s['accepted_pages']}\n"
                       f"Pages skipped:     {s['skipped_pages']}\n"
                       f"Questions saved:   {s['total_questions']}\n"
                       f"Output PDF pages:  {pages}")
                self.after(0, messagebox.showinfo, "Export Complete", msg)
                self.after(0, self._set_stat, "✔ Export complete")
                self.after(0, self._upd_prog, 1.0, "Done")
            except Exception as ex:
                self.after(0, messagebox.showerror, "Export Error", str(ex))

        threading.Thread(target=_run, daemon=True).start()

    def _help(self):
        messagebox.showinfo("Keyboard Shortcuts & Mouse",
            "KEYBOARD\n"
            "────────────────────────────────\n"
            "N / P          Next / Previous page\n"
            "A / Enter      Accept page (save rects)\n"
            "S              Skip page\n"
            "C              Clear all rectangles\n"
            "Z              Undo\n"
            "Delete         Delete selected rectangle\n"
            "Ctrl+E         Export PDF\n"
            "Ctrl+O         Open PDF\n\n"
            "MOUSE\n"
            "────────────────────────────────\n"
            "Left-drag (empty area)  → draw new rectangle\n"
            "Left-click rect         → select it (turns yellow)\n"
            "Drag selected rect      → move it\n"
            "Drag corner/edge handle → resize it\n"
            "Right-click rect        → delete it instantly\n\n"
            "TIP: Zoom in for precise placement.")

    def _set_stat(self, msg: str):
        self.stat_lbl.configure(text=msg)

    def _upd_prog(self, v: float, lbl: str = ""):
        self.progress.set(v)
        self.prog_lbl.configure(text=lbl)
