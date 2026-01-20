# -*- coding: utf-8 -*-
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QTableWidget, QTableWidgetItem, QDateEdit, QHeaderView
)

from database import listar_produtos, listar_movimentacoes_estoque


class MovementsWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Magno - Movimentações")
        self.resize(860, 520)

        main = QVBoxLayout()

        # Filtros
        filtros = QHBoxLayout()
        filtros.addWidget(QLabel("Produto:"))
        self.cb_produto = QComboBox()
        filtros.addWidget(self.cb_produto)

        filtros.addWidget(QLabel("De:"))
        self.dt_inicio = QDateEdit(QDate.currentDate().addDays(-30))
        self.dt_inicio.setDisplayFormat("dd/MM/yyyy")
        self.dt_inicio.setCalendarPopup(True)
        filtros.addWidget(self.dt_inicio)

        filtros.addWidget(QLabel("Até:"))
        self.dt_fim = QDateEdit(QDate.currentDate())
        self.dt_fim.setDisplayFormat("dd/MM/yyyy")
        self.dt_fim.setCalendarPopup(True)
        filtros.addWidget(self.dt_fim)

        self.btn_atualizar = QPushButton("Atualizar")
        self.btn_atualizar.setToolTip("Atalho: Ctrl+R")
        filtros.addWidget(self.btn_atualizar)
        filtros.addStretch()
        main.addLayout(filtros)

        # Tabela
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Data/Hora", "Produto", "Tipo", "Origem", "Kg", "Observação"
        ])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        main.addWidget(self.table)

        self.setLayout(main)

        # Eventos
        self.btn_atualizar.clicked.connect(self.refresh_view)
        self.cb_produto.currentIndexChanged.connect(self.refresh_view)
        self.dt_inicio.dateChanged.connect(self.refresh_view)
        self.dt_fim.dateChanged.connect(self.refresh_view)

        self.shortcut_refresh = QShortcut(QKeySequence("Ctrl+R"), self)
        self.shortcut_refresh.activated.connect(self.refresh_view)
        self.shortcut_back = QShortcut(QKeySequence("Ctrl+W"), self)
        self.shortcut_back.activated.connect(self.close)

        self.load_produtos()
        self.refresh_view()

    def load_produtos(self):
        self.cb_produto.clear()
        self.cb_produto.addItem("Todos os produtos", None)
        for p in listar_produtos(incluir_inativos=True):
            self.cb_produto.addItem(p["nome"], p["id"])

    def refresh_view(self):
        produto_id = self.cb_produto.currentData()
        data_inicio = self.dt_inicio.date().toString("yyyy-MM-dd")
        data_fim = self.dt_fim.date().toString("yyyy-MM-dd")

        rows = listar_movimentacoes_estoque(
            produto_id=produto_id,
            data_inicio=data_inicio,
            data_fim=data_fim,
        )

        self.table.setRowCount(0)
        for r, row in enumerate(rows):
            self.table.insertRow(r)
            data_hora = row["data_hora"][:16] if row["data_hora"] else ""
            tipo_map = {
                "compra": "Compra",
                "venda": "Venda",
                "entrada": "Ajuste - Entrada",
                "saida": "Ajuste - Saída",
                "inventario": "Ajuste - Inventário",
            }
            tipo_label = tipo_map.get(row["tipo"], row["tipo"])
            origem = row.get("origem") or ""
            kg_delta = float(row["kg_delta"] or 0)

            self.table.setItem(r, 0, QTableWidgetItem(data_hora))
            self.table.setItem(r, 1, QTableWidgetItem(row["produto_nome"]))
            self.table.setItem(r, 2, QTableWidgetItem(tipo_label))
            self.table.setItem(r, 3, QTableWidgetItem(origem))

            kg_item = QTableWidgetItem(f"{kg_delta:.3f}")
            kg_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if kg_delta < 0:
                kg_item.setForeground(QColor("#b91c1c"))
            self.table.setItem(r, 4, kg_item)

            self.table.setItem(r, 5, QTableWidgetItem(row.get("motivo") or ""))

        self.table.resizeRowsToContents()
