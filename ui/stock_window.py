# -*- coding: utf-8 -*-
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QMessageBox, QTableWidget, QTableWidgetItem, QHeaderView, QDialog, QLineEdit
)

from database import listar_produtos, buscar_totais_financeiros_produtos, format_brl, atualizar_produto
from ui.products_window import ProductDialog


class StockWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Magno - Estoque")
        self.resize(860, 520)

        main = QVBoxLayout()

        # Ações
        top = QHBoxLayout()
        self.btn_editar = QPushButton("Editar produto")
        self.btn_atualizar = QPushButton("Atualizar")
        self.btn_editar.setToolTip("Atalho: Ctrl+E")
        top.addWidget(self.btn_editar)
        top.addWidget(self.btn_atualizar)
        top.addStretch()
        main.addLayout(top)

        # Busca
        search = QHBoxLayout()
        search.addWidget(QLabel("Buscar:"))
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Buscar produto...")
        self.ed_search.setClearButtonEnabled(True)
        search.addWidget(self.ed_search)
        search.addStretch()
        main.addLayout(search)

        # Tabela de estoque
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([
            "Produto", "Estoque (kg)", "Compras (R$)", "Vendas (R$)", "Lucro total (R$)"
        ])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        main.addWidget(self.table)

        self.setLayout(main)

        # Eventos
        self.btn_atualizar.clicked.connect(self.refresh_view)
        self.btn_editar.clicked.connect(self.edit_selected_product)
        self.ed_search.textChanged.connect(self.apply_filter)

        self.shortcut_edit = QShortcut(QKeySequence("Ctrl+E"), self)
        self.shortcut_edit.activated.connect(self.edit_selected_product)
        self.shortcut_back = QShortcut(QKeySequence("Ctrl+W"), self)
        self.shortcut_back.activated.connect(self.close)

        self.produtos = []
        self.load_produtos()
        self.refresh_view()

    def load_produtos(self):
        self.produtos = listar_produtos(incluir_inativos=True)

    def refresh_view(self):
        self.load_produtos()
        self.load_summary()

    def load_summary(self):
        totais = buscar_totais_financeiros_produtos()
        compras_map = totais.get("compras", {})
        vendas_map = totais.get("vendas", {})
        self.table.setRowCount(0)
        for r, row in enumerate(self.produtos):
            self.table.insertRow(r)
            nome_item = QTableWidgetItem(row["nome"])
            nome_item.setData(Qt.UserRole, row["id"])
            estoque_item = QTableWidgetItem(f"{float(row['estoque_kg']):.3f}")
            compras_total = int(compras_map.get(row["id"], 0))
            vendas_total = int(vendas_map.get(row["id"], 0))
            lucro_total = vendas_total - compras_total
            compra_item = QTableWidgetItem(format_brl(compras_total, with_symbol=True))
            venda_item = QTableWidgetItem(format_brl(vendas_total, with_symbol=True))
            lucro_item = QTableWidgetItem(format_brl(lucro_total, with_symbol=True))

            estoque_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            compra_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            venda_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lucro_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            if row["ativo"] == 0:
                for item in (nome_item, estoque_item, compra_item, venda_item):
                    item.setForeground(Qt.gray)
                if lucro_total < 0:
                    lucro_item.setForeground(QColor("#b91c1c"))
                else:
                    lucro_item.setForeground(Qt.gray)
            elif lucro_total < 0:
                lucro_item.setForeground(QColor("#b91c1c"))

            self.table.setItem(r, 0, nome_item)
            self.table.setItem(r, 1, estoque_item)
            self.table.setItem(r, 2, compra_item)
            self.table.setItem(r, 3, venda_item)
            self.table.setItem(r, 4, lucro_item)

        self.table.resizeRowsToContents()
        self.apply_filter()

    def apply_filter(self):
        texto = self.ed_search.text().strip().casefold()
        for r in range(self.table.rowCount()):
            nome = self.table.item(r, 0).text().casefold()
            self.table.setRowHidden(r, texto not in nome)

    def edit_selected_product(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Atenção", "Selecione um produto na lista.")
            return

        item = self.table.item(row, 0)
        produto_id = item.data(Qt.UserRole) if item else None
        produto = next((p for p in self.produtos if p["id"] == produto_id), None)
        if not produto:
            QMessageBox.warning(self, "Atenção", "Selecione um produto válido.")
            return

        dlg = ProductDialog(
            self,
            nome=produto["nome"],
            preco_compra_kg=produto["preco_compra_kg"],
            preco_venda_kg=produto["preco_venda_kg"],
            estoque_kg=produto["estoque_kg"],
            min_estoque_kg=produto.get("min_estoque_kg", 0.0),
        )
        if dlg.exec() == QDialog.Accepted:
            novo_nome, novo_preco_compra, novo_preco_venda, novo_estoque, novo_minimo = dlg.get_data()
            if not novo_nome:
                QMessageBox.warning(self, "Atenção", "Informe o nome do produto.")
                return
            atualizar_produto(
                produto_id,
                novo_nome,
                novo_preco_compra,
                novo_preco_venda,
                novo_estoque,
                novo_minimo,
            )
            self.refresh_view()
