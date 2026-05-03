import fitz # PyMuPDF
from PIL import Image
import copy
from .geometry import Rect

class PDFProcessor:
    def __init__(self):
        self.doc = None
        self.pdf_path   = None
        self.page_images = []
        self.page_rects  = []
        self.accepted    = []
        self._undo_stack = []
        self.processed   = set()
        self.skipped     = set()

    def load_pdf(self, path, dpi=300, progress_cb=None):
        self.__init__()
        self.pdf_path = path
        self.doc = fitz.open(path)
        total = len(self.doc)
        
        for i in range(total):
            page = self.doc.load_page(i)
            pix = page.get_pixmap(dpi=dpi)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            self.page_images.append(img)
            self.page_rects.append([])
            if progress_cb: 
                progress_cb(i+1, total)
        return total

    def accept_page(self, idx: int, rects: list[Rect]):
        self._undo_stack.append(copy.deepcopy(self.accepted))
        
        # Remove previously accepted images for this page to prevent duplicates
        self.accepted = [q for q in self.accepted if q["page"] != idx + 1]
        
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
    def total_pages(self): 
        return len(self.page_images)

    def stats(self):
        return dict(total_pages=self.total_pages,
                    accepted_pages=len(self.processed-self.skipped),
                    skipped_pages=len(self.skipped),
                    total_questions=len(self.accepted))
