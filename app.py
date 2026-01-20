import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow
from database import create_tables, arquivar_dados_antigos, backup_database_if_needed

def main():
    create_tables()
    arquivar_dados_antigos(180)
    backup_database_if_needed()
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
