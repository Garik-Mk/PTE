import sys
from PySide6.QtWidgets import QApplication
from pte.ui import MainWindow
from pte.widgets import apply_theme

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    apply_theme(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
