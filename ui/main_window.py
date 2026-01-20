# -*- coding: utf-8 -*-
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QPushButton, QLabel,
    QInputDialog, QMessageBox, QFileDialog, QApplication
)

from ui.products_window import ProductsWindow
from ui.sale_window import SaleWindow
from ui.purchase_window import PurchaseWindow
from ui.report_window import ReportWindow
from ui.stock_window import StockWindow
from ui.cash_window import CashWindow
from ui.movements_window import MovementsWindow
from ui.help_window import HelpWindow
from database import (
    obter_fechamento_caixa,
    salvar_saldo_inicial_caixa,
    money_to_cents,
    backup_database,
    get_data_dir,
    restore_database,
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Magno")

        self.products_window = None
        self.sale_window = None
        self.purchase_window = None
        self.report_window = None
        self.cash_window = None
        self.stock_window = None
        self.movements_window = None
        self.help_window = None

        central = QWidget()
        layout = QVBoxLayout()

        layout.addWidget(QLabel("Menu principal - Magno"))

        self.btn_produtos = QPushButton("Produtos (Cadastrar/Editar)")
        self.btn_compra = QPushButton("Nova Compra")
        self.btn_venda = QPushButton("Nova Venda")
        self.btn_caixa = QPushButton("Caixa")
        self.btn_backup = QPushButton("Backup")
        self.btn_restore = QPushButton("Restaurar backup")
        self.btn_relatorio = QPushButton("Relatórios")
        self.btn_estoque = QPushButton("Estoque")
        self.btn_movimentacoes = QPushButton("Movimentações")
        self.btn_ajuda = QPushButton("Ajuda")

        layout.addWidget(self.btn_produtos)
        layout.addWidget(self.btn_compra)
        layout.addWidget(self.btn_venda)
        layout.addWidget(self.btn_caixa)
        layout.addWidget(self.btn_estoque)
        layout.addWidget(self.btn_movimentacoes)
        layout.addWidget(self.btn_backup)
        layout.addWidget(self.btn_restore)
        layout.addWidget(self.btn_relatorio)
        layout.addWidget(self.btn_ajuda)

        self.btn_produtos.clicked.connect(self.open_products)
        self.btn_venda.clicked.connect(self.open_sale)
        self.btn_compra.clicked.connect(self.open_purchase)
        self.btn_caixa.clicked.connect(self.open_cash)
        self.btn_estoque.clicked.connect(self.open_stock)
        self.btn_movimentacoes.clicked.connect(self.open_movements)
        self.btn_backup.clicked.connect(self.create_backup)
        self.btn_restore.clicked.connect(self.restore_backup)
        self.btn_relatorio.clicked.connect(self.open_report)
        self.btn_ajuda.clicked.connect(self.open_help)

        central.setLayout(layout)
        self.setCentralWidget(central)

        self.shortcut_products = QShortcut(QKeySequence("Ctrl+1"), self)
        self.shortcut_products.activated.connect(self.open_products)
        self.shortcut_purchase = QShortcut(QKeySequence("Ctrl+2"), self)
        self.shortcut_purchase.activated.connect(self.open_purchase)
        self.shortcut_sale = QShortcut(QKeySequence("Ctrl+3"), self)
        self.shortcut_sale.activated.connect(self.open_sale)
        self.shortcut_cash = QShortcut(QKeySequence("Ctrl+4"), self)
        self.shortcut_cash.activated.connect(self.open_cash)
        self.shortcut_stock = QShortcut(QKeySequence("Ctrl+5"), self)
        self.shortcut_stock.activated.connect(self.open_stock)
        self.shortcut_movements = QShortcut(QKeySequence("Ctrl+6"), self)
        self.shortcut_movements.activated.connect(self.open_movements)
        self.shortcut_report = QShortcut(QKeySequence("Ctrl+7"), self)
        self.shortcut_report.activated.connect(self.open_report)
        self.shortcut_backup = QShortcut(QKeySequence("Ctrl+B"), self)
        self.shortcut_backup.activated.connect(self.create_backup)
        self.shortcut_restore = QShortcut(QKeySequence("Ctrl+Shift+B"), self)
        self.shortcut_restore.activated.connect(self.restore_backup)
        self.shortcut_help = QShortcut(QKeySequence("Ctrl+H"), self)
        self.shortcut_help.activated.connect(self.open_help)
        self.shortcut_back = QShortcut(QKeySequence("Ctrl+W"), self)
        self.shortcut_back.activated.connect(self.handle_back_shortcut)

        self.btn_produtos.setToolTip("Atalho: Ctrl+1")
        self.btn_compra.setToolTip("Atalho: Ctrl+2")
        self.btn_venda.setToolTip("Atalho: Ctrl+3")
        self.btn_caixa.setToolTip("Atalho: Ctrl+4")
        self.btn_estoque.setToolTip("Atalho: Ctrl+5")
        self.btn_movimentacoes.setToolTip("Atalho: Ctrl+6")
        self.btn_relatorio.setToolTip("Atalho: Ctrl+7")
        self.btn_backup.setToolTip("Atalho: Ctrl+B")
        self.btn_restore.setToolTip("Atalho: Ctrl+Shift+B")
        self.btn_ajuda.setToolTip("Atalho: Ctrl+H")

        QTimer.singleShot(0, self.check_saldo_inicial)

    def open_products(self):
        if self.products_window is None:
            self.products_window = ProductsWindow()
        self.products_window.show()
        self.products_window.raise_()
        self.products_window.activateWindow()

    def open_sale(self):
        if self.sale_window is None:
            self.sale_window = SaleWindow()
        self.sale_window.show()
        self.sale_window.raise_()
        self.sale_window.activateWindow()

    def open_purchase(self):
        if self.purchase_window is None:
            self.purchase_window = PurchaseWindow()
        self.purchase_window.show()
        self.purchase_window.raise_()
        self.purchase_window.activateWindow()

    def open_report(self):
        if self.report_window is None:
            self.report_window = ReportWindow()
        self.report_window.show()
        self.report_window.raise_()
        self.report_window.activateWindow()

    def open_cash(self):
        if self.cash_window is None:
            self.cash_window = CashWindow()
        self.cash_window.show()
        self.cash_window.raise_()
        self.cash_window.activateWindow()

    def open_stock(self):
        if self.stock_window is None:
            self.stock_window = StockWindow()
        self.stock_window.show()
        self.stock_window.raise_()
        self.stock_window.activateWindow()

    def open_movements(self):
        if self.movements_window is None:
            self.movements_window = MovementsWindow()
        self.movements_window.show()
        self.movements_window.raise_()
        self.movements_window.activateWindow()

    def open_help(self):
        if self.help_window is None:
            self.help_window = HelpWindow()
        self.help_window.show()
        self.help_window.raise_()
        self.help_window.activateWindow()

    def check_saldo_inicial(self):
        data = datetime.now().strftime("%Y-%m-%d")
        fechamento = obter_fechamento_caixa(data)
        if fechamento:
            return

        valor, ok = QInputDialog.getDouble(
            self,
            "Saldo inicial",
            "Informe o saldo inicial do dia (R$):",
            0.0,
            0.0,
            9999999.0,
            2
        )
        if not ok:
            return

        salvar_saldo_inicial_caixa(data, money_to_cents(valor))

    def create_backup(self):
        try:
            path = backup_database()
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Atenção",
                f"Falha ao criar backup: {exc}"
            )
            return

        QMessageBox.information(
            self,
            "Sucesso",
            f"Backup criado:\n{path}"
        )

    def restore_backup(self):
        caminho, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar backup",
            str(get_data_dir() / "Backups"),
            "Arquivos de backup (*.db)"
        )
        if not caminho:
            return

        resp = QMessageBox.question(
            self,
            "Confirmar",
            "Isso vai substituir o banco atual. Deseja continuar?"
        )
        if resp != QMessageBox.Yes:
            return

        try:
            backup_before = restore_database(Path(caminho), backup_current=True)
        except Exception as exc:
            QMessageBox.warning(self, "Atenção", f"Falha ao restaurar o backup: {exc}")
            return

        msg_extra = f"\nBackup anterior salvo em:\n{backup_before}" if backup_before else ""
        QMessageBox.information(
            self,
            "Sucesso",
            f"Backup restaurado com sucesso.{msg_extra}\nO sistema será fechado."
        )
        QApplication.instance().quit()

    def handle_back_shortcut(self):
        # Tela inicial não fecha com Ctrl+W.
        return

    def closeEvent(self, event):
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Question)
        msg.setWindowTitle("Confirmar")
        msg.setText("Tem certeza que deseja fechar o sistema Magno?")
        btn_sim = msg.addButton("Sim", QMessageBox.YesRole)
        btn_nao = msg.addButton("Não", QMessageBox.NoRole)
        msg.setDefaultButton(btn_nao)
        msg.exec()
        if msg.clickedButton() == btn_sim:
            event.accept()
        else:
            event.ignore()
