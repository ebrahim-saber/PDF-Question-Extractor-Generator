# 📄 PDF Question Extractor & Generator

![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![CustomTkinter](https://img.shields.io/badge/UI-CustomTkinter-2ea44f.svg)
![OpenCV](https://img.shields.io/badge/Vision-OpenCV-red.svg)
![PyMuPDF](https://img.shields.io/badge/PDF_Engine-PyMuPDF-yellow.svg)
![ReportLab](https://img.shields.io/badge/Generation-ReportLab-orange.svg)

A professional desktop application designed to streamline the extraction of rectangular regions (questions) from PDF documents and compile them into a beautifully formatted, A4-sized PDF question sheet. 

Perfect for educators, test creators, and students who need to consolidate questions from multiple sources into a single, cohesive exam or practice sheet.

---

## ✨ Key Features

- **🤖 Automated Question Detection**: Powered by **OpenCV**, automatically detects and highlights probable question bounding boxes, saving you hours of manual cropping.
- **🎨 Modern Dark-Themed UI**: Built on **CustomTkinter** for a sleek, responsive, and professional user experience.
- **⚡ Fast PDF Rendering**: Utilizes **PyMuPDF** to instantly load and traverse document pages without requiring external system binaries (like Poppler).
- **📐 Interactive Precision Cropping**: Draw, resize, and fine-tune rectangles dynamically over pages for pixel-perfect extractions.
- **🖨️ Professional PDF Generation**: Uses **ReportLab** to produce high-resolution (300 DPI) compiled PDFs. Includes customizable separator text and dynamic layout controls (questions per page).
- **🌍 Full Arabic Text Support**: Integrated with `arabic-reshaper` and `python-bidi` for flawless RTL (Right-to-Left) rendering and typography.

---

## 🛠️ Prerequisites

Ensure you have **Python 3.10 or higher** installed on your system.

---

## 🚀 Installation

1. **Clone or Download** the repository to your local machine.
2. **Navigate** to the project directory:
   ```bash
   cd path/to/Questions
   ```
3. **Create a Virtual Environment** (Recommended):
   ```bash
   python -m venv venv
   ```
4. **Activate the Virtual Environment**:
   - **Windows**:
     ```bash
     venv\Scripts\activate
     ```
   - **macOS/Linux**:
     ```bash
     source venv/bin/activate
     ```
5. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

---

## 💻 Usage

To launch the application, you can either run the provided batch file or execute the Python script directly.

### Option 1: Using the Batch File (Windows)
Simply double-click the `run.bat` file in the root directory, or run it from the command line:
```cmd
run.bat
```

### Option 2: Running via Python
With your virtual environment activated, run:
```bash
python src/main.py
```

### 📖 How to Use the App
1. **Open PDF**: Click "Open PDF" to load your source document.
2. **Detect/Crop**: Use the auto-detect feature to automatically box questions, or click and drag your mouse to manually draw crop regions.
3. **Review**: Navigate through the pages to ensure all desired questions are captured.
4. **Configure Output**: Set your desired separator text, margins, and layout preferences in the settings panel.
5. **Generate**: Click "Generate Exam Sheet" to compile your selected clippings into a fresh, professional A4 PDF.

---

## 📂 Project Structure

```text
📦 Questions
 ┣ 📂 src
 ┃ ┣ 📂 core             # Core processing (PDF generation, OpenCV detection)
 ┃ ┣ 📂 ui               # CustomTkinter interface components
 ┃ ┗ 📜 main.py          # Application entry point
 ┣ 📂 venv               # Virtual Environment
 ┣ 📜 README.md          # Project Documentation
 ┣ 📜 requirements.txt   # Python Dependencies
 ┗ 📜 run.bat            # Windows startup script
```

---

*Built to transform document workflows and elevate assessment creation.*
