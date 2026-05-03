import io
import os
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
import arabic_reshaper
from bidi.algorithm import get_display

FONT_PATHS = [
    "C:\\Windows\\Fonts\\arial.ttf",
    "C:\\Windows\\Fonts\\tahoma.ttf",
    "C:\\Windows\\Fonts\\segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
]

class PDFGenerator:
    PW, PH    = A4
    MARGIN    = 0.45 * inch
    SEP_H     = 28
    ANS_MIN   = 130
    BLOCK_GAP = 10
    FRAME_CLR = (0.58, 0.58, 0.68)
    FRAME_R   = 5

    def _sep_image(self, w_pt, h_pt, text="الحل") -> Image.Image:
        sc = 2
        W, H = int(w_pt*sc), int(h_pt*sc)
        img  = Image.new("RGBA", (W,H), (255,255,255,0))
        draw = ImageDraw.Draw(img)
        font = None
        for fp in FONT_PATHS:
            if os.path.exists(fp):
                try: 
                    font = ImageFont.truetype(fp, int(15*sc))
                    break
                except: 
                    pass
        font = font or ImageFont.load_default()
        
        # Reshape Arabic text correctly
        try:
            reshaped_text = arabic_reshaper.reshape(text)
            bidi_text = get_display(reshaped_text)
        except Exception:
            bidi_text = text

        # textbbox available in Pillow 10+
        bb   = draw.textbbox((0,0), bidi_text, font=font)
        tw, th = bb[2]-bb[0], bb[3]-bb[1]
        tx = (W-tw)//2; ty = (H-th)//2 - int(sc)
        my = H//2; gap = int(10*sc); lw = max(1, int(1.3*sc))
        lc = (95, 95, 140, 210); tc = (40, 40, 72, 255)
        draw.line([(int(.03*W), my), (tx-gap, my)],   fill=lc, width=lw)
        draw.line([(tx+tw+gap, my), (int(.97*W), my)],fill=lc, width=lw)
        draw.text((tx, ty), bidi_text, font=font, fill=tc)
        return img.resize((int(w_pt), int(h_pt)), Image.LANCZOS)

    def generate(self, questions: list[dict], out_path: str, qpp=1, sep_text="الحل") -> int:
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
                # Remove 1.0 cap, allow scaling up to fill available width/height
                sc  = min(iW/iw, max_ih/ih, 3.5)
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
                sep = self._sep_image(iW, self.SEP_H, text=sep_text)
                sb  = io.BytesIO(); sep.save(sb, format="PNG"); sb.seek(0)
                c.drawImage(ImageReader(sb), iX, sy,
                            width=iW, height=self.SEP_H, mask="auto")

            c.showPage()

        c.save()
        return out_pages
