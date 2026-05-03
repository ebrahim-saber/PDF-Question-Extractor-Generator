import cv2
import numpy as np
from PIL import Image

def auto_detect_questions(pil_img, min_area=2000, expand_margin=10):
    """
    Takes a PIL Image and automatically detects text blocks/questions.
    Returns a list of (x1, y1, x2, y2) tuples.
    """
    # Convert PIL Image to OpenCV format
    open_cv_image = np.array(pil_img) 
    # Convert RGB to BGR 
    if open_cv_image.shape[2] == 3:
        img = open_cv_image[:, :, ::-1].copy() 
    else:
        img = open_cv_image.copy()

    # Grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Thresholding (inverted)
    _, thresh = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
    
    # Dilation to group text into blocks. 
    # The kernel size depends on the DPI, we use a wide rectangle to group words in a line, 
    # and tall enough to group lines in a paragraph.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 20))
    dilated = cv2.dilate(thresh, kernel, iterations=2)
    
    # Find contours
    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    rects = []
    height, width = gray.shape
    
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area > min_area:
            x, y, w, h = cv2.boundingRect(cnt)
            # Add some margin
            x1 = max(0, x - expand_margin)
            y1 = max(0, y - expand_margin)
            x2 = min(width, x + w + expand_margin)
            y2 = min(height, y + h + expand_margin)
            
            # Avoid detecting the whole page border or tiny noise
            if w > 50 and h > 20 and (w * h < width * height * 0.9):
                rects.append((x1, y1, x2, y2))
                
    # Sort rects from top to bottom
    rects.sort(key=lambda r: r[1])
    return rects
