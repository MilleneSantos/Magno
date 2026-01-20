# -*- coding: utf-8 -*-
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem,
    QMessageBox, QDialog, QFormLayout, QLineEdit, QDoubleSpinBox, QCheckBox, QLabel
)

from database import listar_produtos, criar_produto, atualizar_produto, set_ativo_produto


class ProductDialog(QDialog):
    def __init__(
        self,
        parent=None,
        nome="",
        preco_compra_kg=0.0,
        preco_venda_kg=0.0,
        estoque_kg=0.0,
        min_estoque_kg=0.0,
    ):
        super().__init__(parent)
        self.setWindowTitle("Produto")
        self.setModal(True)

        layout = QFormLayout()

        self.ed_nome = QLineEdit(nome)
        self.ed_preco_compra = QDoubleSpinBox()
        self.ed_preco_compra.setMaximum(9999999)
        self.ed_preco_compra.setDecimals(2)
        self.ed_preco_compra.setValue(float(preco_compra_kg))

        self.ed_preco_venda = QDoubleSpinBox()
        self.ed_preco_venda.setMaximum(9999999)
        self.ed_preco_venda.setDecimals(2)
        self.ed_preco_venda.setValue(float(preco_venda_kg))

        self.ed_estoque = QDoubleSpinBox()
        self.ed_estoque.setMaximum(9999999)
        self.ed_estoque.setDecimals(3)
        self.ed_estoque.setValue(float(estoque_kg))

        self.ed_minimo = QDoubleSpinBox()
        self.ed_minimo.setMaximum(9999999)
        self.ed_minimo.setDecimals(3)
        self.ed_minimo.setValue(float(min_estoque_kg))

        layout.addRow("Nome:", self.ed_nome)
        layout.addRow("Preço de compra (R$/kg):", self.ed_preco_compra)
        layout.addRow("Preço de venda (R$/kg):", self.ed_preco_venda)
        layout.addRow("Estoque (kg):", self.ed_estoque)
        layout.addRow("Estoque mínimo (kg):", self.ed_minimo)

        btns = QHBoxLayout()
        self.btn_ok = QPushButton("Salvar")
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel.clicked.connect(self.reject)

        btns.addStretch()
        btns.addWidget(self.btn_ok)
        btns.addWidget(self.btn_cancel)

        main = QVBoxLayout()
        main.addLayout(layout)
        main.addLayout(btns)
        self.setLayout(main)

    def get_data(self):
        return (
            self.ed_nome.text().strip(),
            float(self.ed_preco_compra.value()),
            float(self.ed_preco_venda.value()),
            float(self.ed_estoque.value()),
            float(self.ed_minimo.value()),
        )


class ProductsWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Magno - Produtos")
        self.resize(760, 440)

        layout = QVBoxLayout()

        # Topo: botões
        top = QHBoxLayout()
        self.chk_inativos = QCheckBox("Mostrar inativos")
        self.chk_inativos.setChecked(True)

        self.btn_novo = QPushButton("Novo")
        self.btn_editar = QPushButton("Editar")
        self.btn_ativar = QPushButton("Ativar/Desativar")
        self.btn_atualizar = QPushButton("Atualizar")
        self.btn_novo.setToolTip("Atalho: Ctrl+N")
        self.btn_editar.setToolTip("Atalho: Ctrl+E")
        self.btn_ativar.setToolTip("Atalho: Ctrl+D")
        self.btn_atualizar.setToolTip("Atalho: Ctrl+R")

        top.addWidget(self.btn_novo)
        top.addWidget(self.btn_editar)
        top.addWidget(self.btn_ativar)
        top.addStretch()
        top.addWidget(self.chk_inativos)
        top.addWidget(self.btn_atualizar)

        # Busca
        search = QHBoxLayout()
        search.addWidget(QLabel("Buscar:"))
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("Buscar produto...")
        self.ed_search.setClearButtonEnabled(True)
        self.ed_search.setToolTip("Atalho: Ctrl+F")
        search.addWidget(self.ed_search)
        search.addStretch()

        # Tabela
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "ID", "Nome", "Compra (R$/kg)", "Venda (R$/kg)", "Estoque (kg)",
            "Mínimo (kg)", "Ativo"
        ])
        self.table.setColumnHidden(0, True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)

        layout.addLayout(top)
        layout.addLayout(search)
        layout.addWidget(self.table)
        self.setLayout(layout)

        # Eventos
        self.btn_atualizar.clicked.connect(self.load_data)
        self.chk_inativos.stateChanged.connect(self.load_data)
        self.btn_novo.clicked.connect(self.novo_produto)
        self.btn_editar.clicked.connect(self.editar_produto)
        self.btn_ativar.clicked.connect(self.toggle_ativo)
        self.ed_search.textChanged.connect(self.apply_filter)

        self.shortcut_new = QShortcut(QKeySequence("Ctrl+N"), self)
        self.shortcut_new.activated.connect(self.novo_produto)
        self.shortcut_edit = QShortcut(QKeySequence("Ctrl+E"), self)
        self.shortcut_edit.activated.connect(self.editar_produto)
        self.shortcut_toggle = QShortcut(QKeySequence("Ctrl+D"), self)
        self.shortcut_toggle.activated.connect(self.toggle_ativo)
        self.shortcut_reload = QShortcut(QKeySequence("Ctrl+R"), self)
        self.shortcut_reload.activated.connect(self.load_data)
        self.shortcut_search = QShortcut(QKeySequence("Ctrl+F"), self)
        self.shortcut_search.activated.connect(self.ed_search.setFocus)
        self.shortcut_back = QShortcut(QKeySequence("Ctrl+W"), self)
        self.shortcut_back.activated.connect(self.close)

        self.load_data()

    def load_data(self):
        incluir_inativos = self.chk_inativos.isChecked()
        rows = listar_produtos(incluir_inativos=incluir_inativos)

        self.table.setRowCount(0)
        for r, row in enumerate(rows):
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(str(row["id"])))
            self.table.setItem(r, 1, QTableWidgetItem(row["nome"]))
            self.table.setItem(r, 2, QTableWidgetItem(f'{row["preco_compra_kg"]:.2f}'))
            self.table.setItem(r, 3, QTableWidgetItem(f'{row["preco_venda_kg"]:.2f}'))
            self.table.setItem(r, 4, QTableWidgetItem(f'{row["estoque_kg"]:.3f}'))
            self.table.setItem(r, 5, QTableWidgetItem(f'{row["min_estoque_kg"]:.3f}'))
            self.table.setItem(r, 6, QTableWidgetItem("Sim" if row["ativo"] == 1 else "Não"))

            if row["ativo"] == 0:
                for c in range(7):
                    item = self.table.item(r, c)
                    item.setForeground(Qt.gray)
            else:
                minimo = float(row.get("min_estoque_kg") or 0)
                estoque = float(row.get("estoque_kg") or 0)
                if minimo > 0 and estoque <= minimo + 1e-6:
                    alert_color = QColor("#b91c1c")
                    for c in (4, 5):
                        item = self.table.item(r, c)
                        if item is not None:
                            item.setForeground(alert_color)

        self.table.resizeColumnsToContents()
        self.apply_filter()

    def apply_filter(self):
        texto = self.ed_search.text().strip().casefold()
        for r in range(self.table.rowCount()):
            nome = self.table.item(r, 1).text().casefold()
            self.table.setRowHidden(r, texto not in nome)

    def get_selected(self):
        selected = self.table.currentRow()
        if selected < 0:
            return None
        produto_id = int(self.table.item(selected, 0).text())
        nome = self.table.item(selected, 1).text()
        preco_compra = float(self.table.item(selected, 2).text().replace(",", "."))
        preco_venda = float(self.table.item(selected, 3).text().replace(",", "."))
        estoque = float(self.table.item(selected, 4).text().replace(",", "."))
        minimo = float(self.table.item(selected, 5).text().replace(",", "."))
        ativo = 1 if self.table.item(selected, 6).text() == "Sim" else 0
        return produto_id, nome, preco_compra, preco_venda, estoque, minimo, ativo

    def novo_produto(self):
        dlg = ProductDialog(self)
        if dlg.exec() == QDialog.Accepted:
            nome, preco_compra, preco_venda, estoque, minimo = dlg.get_data()
            if not nome:
                QMessageBox.warning(self, "Atenção", "Informe o nome do produto.")
                return
            criar_produto(nome, preco_compra, preco_venda, estoque, minimo)
            self.load_data()

    def editar_produto(self):
        sel = self.get_selected()
        if not sel:
            QMessageBox.warning(self, "Atenção", "Selecione um produto na lista.")
            return

        produto_id, nome, preco_compra, preco_venda, estoque, minimo, ativo = sel
        dlg = ProductDialog(
            self,
            nome=nome,
            preco_compra_kg=preco_compra,
            preco_venda_kg=preco_venda,
            estoque_kg=estoque,
            min_estoque_kg=minimo,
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
            self.load_data()

    def toggle_ativo(self):
        sel = self.get_selected()
        if not sel:
            QMessageBox.warning(self, "Atenção", "Selecione um produto na lista.")
            return

        produto_id, nome, preco_compra, preco_venda, estoque, minimo, ativo = sel

        novo_ativo = 0 if ativo == 1 else 1
        set_ativo_produto(produto_id, novo_ativo)
        self.load_data()
