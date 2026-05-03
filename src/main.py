import sys
import os

# Ensure the root project directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.ui.main_window import GUIApp

def main():
    app = GUIApp()
    app.mainloop()

if __name__ == "__main__":
    main()
