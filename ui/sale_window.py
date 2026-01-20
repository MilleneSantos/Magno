# -*- coding: utf-8 -*-
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QMessageBox, QComboBox,
    QDoubleSpinBox, QCompleter
)

from database import (
    listar_produtos_ativos,
    criar_venda,
    money_to_cents,
    calc_total_centavos,
    format_brl,
)


class SaleWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Magno - Nova Venda")
        self.resize(820, 460)

        main = QVBoxLayout()

        # =========================
        # Topo: Data e Hora (labels compactos)
        # =========================
        top = QHBoxLayout()

        lbl_data_title = QLabel("Data:")
        lbl_data_title.setStyleSheet("font-weight: bold;")

        self.lbl_data = QLabel()
        self.lbl_data.setFixedWidth(90)

        lbl_hora_title = QLabel("Hora:")
        lbl_hora_title.setStyleSheet("font-weight: bold;")

        self.lbl_hora = QLabel()
        self.lbl_hora.setFixedWidth(60)

        top.addWidget(lbl_data_title)
        top.addWidget(self.lbl_data)
        top.addSpacing(15)
        top.addWidget(lbl_hora_title)
        top.addWidget(self.lbl_hora)
        top.addStretch()

        self.btn_add = QPushButton("Adicionar item")
        self.btn_remove = QPushButton("Remover item")
        self.btn_add.setToolTip("Atalho: Ctrl+N")
        self.btn_remove.setToolTip("Atalho: Delete")
        top.addWidget(self.btn_add)
        top.addWidget(self.btn_remove)

        main.addLayout(top)

        # =========================
        # Tabela de itens
        # =========================
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Produto", "Kg", "R$/kg", "Total (R$)", "produto_id"]
        )
        self.table.setColumnHidden(4, True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        main.addWidget(self.table)

        # =========================
        # Rodapé
        # =========================
        bottom = QHBoxLayout()

        self.lbl_total = QLabel("Total: R$ 0,00")
        self.lbl_total.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.lbl_margem = QLabel("Margem estimada: R$ 0,00")
        self.lbl_margem.setStyleSheet("font-size: 12px;")
        self.lbl_alerta_estoque = QLabel("")
        self.lbl_alerta_estoque.setStyleSheet("font-size: 11px; color: #b91c1c;")
        self.lbl_alerta_estoque.setWordWrap(True)

        self.btn_finalizar = QPushButton("Finalizar venda")
        self.btn_finalizar.setMinimumHeight(36)
        self.btn_finalizar.setToolTip("Atalho: Ctrl+Enter")

        totals = QVBoxLayout()
        totals.addWidget(self.lbl_total)
        totals.addWidget(self.lbl_margem)
        totals.addWidget(self.lbl_alerta_estoque)
        bottom.addLayout(totals)
        bottom.addStretch()
        bottom.addWidget(self.btn_finalizar)

        main.addLayout(bottom)
        self.setLayout(main)

        # =========================
        # Dados
        # =========================
        self.produtos = listar_produtos_ativos()

        # =========================
        # Eventos
        # =========================
        self.btn_add.clicked.connect(self.add_row)
        self.btn_remove.clicked.connect(self.remove_row)
        self.btn_finalizar.clicked.connect(self.finish_sale)

        if self.produtos:
            self.add_row()
        else:
            QMessageBox.information(
                self,
                "Aviso",
                "Não há produtos ativos. Cadastre/ative um produto para continuar."
            )
            self.btn_add.setEnabled(False)
            self.btn_remove.setEnabled(False)
            self.btn_finalizar.setEnabled(False)

        self.shortcut_add = QShortcut(QKeySequence("Ctrl+N"), self)
        self.shortcut_add.activated.connect(self.add_row)
        self.shortcut_remove = QShortcut(QKeySequence("Delete"), self)
        self.shortcut_remove.activated.connect(self.remove_row)
        self.shortcut_finish = QShortcut(QKeySequence("Ctrl+Enter"), self)
        self.shortcut_finish.activated.connect(self.finish_sale)
        self.shortcut_finish_alt = QShortcut(QKeySequence("Ctrl+Return"), self)
        self.shortcut_finish_alt.activated.connect(self.finish_sale)
        self.shortcut_back = QShortcut(QKeySequence("Ctrl+W"), self)
        self.shortcut_back.activated.connect(self.close)

        # =========================
        # Timer para atualizar data/hora
        # =========================
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_datetime_display)
        self.timer.start(1000)
        self.update_datetime_display()

    # =========================
    # Atualiza data e hora nos labels
    # =========================
    def update_datetime_display(self):
        now = datetime.now()
        self.lbl_data.setText(now.strftime("%d/%m/%Y"))
        self.lbl_hora.setText(now.strftime("%H:%M"))

    # =========================
    # Adicionar linha
    # =========================
    def add_row(self):
        if not self.produtos:
            QMessageBox.information(
                self,
                "Aviso",
                "Não há produtos ativos. Cadastre/ative um produto para continuar."
            )
            return

        row = self.table.rowCount()
        self.table.insertRow(row)

        combo = QComboBox()
        for p in self.produtos:
            combo.addItem(p["nome"], p["id"])
        self.setup_product_combo(combo)
        combo.currentIndexChanged.connect(
            lambda _, w=combo: self.on_product_changed_from_widget(w)
        )
        self.table.setCellWidget(row, 0, combo)

        sp_kg = QDoubleSpinBox()
        sp_kg.setMaximum(9999999)
        sp_kg.setDecimals(3)
        sp_kg.valueChanged.connect(
            lambda _, w=sp_kg: self.recalc_row_from_widget(w)
        )
        self.table.setCellWidget(row, 1, sp_kg)

        sp_preco = QDoubleSpinBox()
        sp_preco.setMaximum(9999999)
        sp_preco.setDecimals(2)
        sp_preco.valueChanged.connect(
            lambda _, w=sp_preco: self.recalc_row_from_widget(w)
        )
        self.table.setCellWidget(row, 2, sp_preco)

        item_total = QTableWidgetItem("0,00")
        item_total.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        item_total.setData(Qt.UserRole, 0)
        self.table.setItem(row, 3, item_total)

        hidden = QTableWidgetItem("")
        self.table.setItem(row, 4, hidden)

        self.on_product_changed(row)
        self.recalc_total()

    def setup_product_combo(self, combo: QComboBox):
        combo.setEditable(True)
        combo.setInsertPolicy(QComboBox.NoInsert)
        completer = QCompleter(combo.model(), combo)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        combo.setCompleter(completer)

    def _row_for_widget(self, widget) -> int:
        index = self.table.indexAt(widget.pos())
        return index.row()

    def on_product_changed_from_widget(self, widget):
        row = self._row_for_widget(widget)
        if row < 0:
            return
        self.on_product_changed(row)

    def recalc_row_from_widget(self, widget):
        row = self._row_for_widget(widget)
        if row < 0:
            return
        self.recalc_row(row)

    # =========================
    # Produto alterado
    # =========================
    def on_product_changed(self, row: int):
        combo: QComboBox = self.table.cellWidget(row, 0)
        produto_id = combo.currentData()
        if produto_id is None:
            self.table.item(row, 4).setText("")
            self.recalc_row(row)
            return

        preco = 0.0
        for p in self.produtos:
            if p["id"] == produto_id:
                preco = float(p["preco_venda_kg"])
                break

        sp_preco: QDoubleSpinBox = self.table.cellWidget(row, 2)
        sp_preco.blockSignals(True)
        sp_preco.setValue(preco)
        sp_preco.blockSignals(False)

        self.table.item(row, 4).setText(str(produto_id))
        self.recalc_row(row)

    # =========================
    # Recalcular linha
    # =========================
    def recalc_row(self, row: int):
        sp_kg: QDoubleSpinBox = self.table.cellWidget(row, 1)
        sp_preco: QDoubleSpinBox = self.table.cellWidget(row, 2)
        kg = float(sp_kg.value())
        preco_kg_centavos = money_to_cents(sp_preco.value())
        total_centavos = calc_total_centavos(kg, preco_kg_centavos)

        item_total = self.table.item(row, 3)
        item_total.setText(format_brl(total_centavos))
        item_total.setData(Qt.UserRole, total_centavos)
        self.recalc_total()

    # =========================
    # Recalcular total geral
    # =========================
    def recalc_total(self):
        total_centavos = 0
        margem_centavos = 0
        consumo_por_produto = {}
        preco_compra_map = {p["id"]: p["preco_compra_kg_centavos"] for p in self.produtos}
        for r in range(self.table.rowCount()):
            item = self.table.item(r, 3)
            if item is None:
                continue
            value = item.data(Qt.UserRole)
            if value is None:
                continue
            total_centavos += int(value)

            combo: QComboBox = self.table.cellWidget(r, 0)
            sp_kg: QDoubleSpinBox = self.table.cellWidget(r, 1)
            sp_preco: QDoubleSpinBox = self.table.cellWidget(r, 2)
            if combo is None or sp_kg is None or sp_preco is None:
                continue

            produto_id = combo.currentData()
            if produto_id is None:
                continue

            preco_compra_centavos = int(preco_compra_map.get(produto_id, 0))
            preco_venda_centavos = money_to_cents(sp_preco.value())
            kg = float(sp_kg.value())
            consumo_por_produto[produto_id] = consumo_por_produto.get(produto_id, 0.0) + kg
            margem_centavos += calc_total_centavos(
                kg,
                int(preco_venda_centavos) - int(preco_compra_centavos)
            )

        self.lbl_total.setText(
            f"Total: {format_brl(total_centavos, with_symbol=True)}"
        )
        self.lbl_margem.setText(
            f"Margem estimada: {format_brl(margem_centavos, with_symbol=True)}"
        )
        if margem_centavos < 0:
            self.lbl_margem.setStyleSheet("font-size: 12px; color: #b91c1c;")
        else:
            self.lbl_margem.setStyleSheet("font-size: 12px;")

        if not self.produtos:
            self.lbl_alerta_estoque.setText("")
            return

        estoque_map = {p["id"]: p["estoque_kg"] for p in self.produtos}
        minimo_map = {p["id"]: p.get("min_estoque_kg", 0) for p in self.produtos}
        nome_map = {p["id"]: p["nome"] for p in self.produtos}
        alertas = []
        for produto_id, kg in consumo_por_produto.items():
            minimo = float(minimo_map.get(produto_id, 0) or 0)
            if minimo <= 0:
                continue
            estoque_atual = float(estoque_map.get(produto_id, 0))
            estoque_pos = estoque_atual - kg
            if estoque_pos <= minimo + 1e-6:
                nome = nome_map.get(produto_id, "Produto")
                alertas.append(f"{nome}: {estoque_pos:.3f} kg")

        if alertas:
            self.lbl_alerta_estoque.setText("Estoque baixo: " + ", ".join(alertas))
        else:
            self.lbl_alerta_estoque.setText("")

    # =========================
    # Remover linha
    # =========================
    def remove_row(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)
            self.recalc_total()

    # =========================
    # Finalizar venda
    # =========================
    def finish_sale(self):
        if self.table.rowCount() == 0:
            QMessageBox.warning(self, "Atenção", "Adicione pelo menos 1 item.")
            return

        itens = []
        consumo = {}
        for r in range(self.table.rowCount()):
            combo: QComboBox = self.table.cellWidget(r, 0)
            sp_kg: QDoubleSpinBox = self.table.cellWidget(r, 1)
            sp_preco: QDoubleSpinBox = self.table.cellWidget(r, 2)

            produto_id = combo.currentData()
            if produto_id is None:
                QMessageBox.warning(
                    self, "Atenção", f"No item {r + 1}, selecione um produto."
                )
                return

            kg = float(sp_kg.value())
            if kg <= 0:
                QMessageBox.warning(
                    self, "Atenção", f"No item {r + 1}, o kg precisa ser maior que 0."
                )
                return

            preco_kg_centavos = money_to_cents(sp_preco.value())
            total_item_centavos = calc_total_centavos(kg, preco_kg_centavos)

            consumo[produto_id] = consumo.get(produto_id, 0.0) + kg
            itens.append({
                "produto_id": int(produto_id),
                "produto_nome": combo.currentText(),
                "kg": kg,
                "preco_kg_centavos": preco_kg_centavos,
                "total_item_centavos": total_item_centavos,
            })

        produtos_atualizados = listar_produtos_ativos()
        estoque_map = {p["id"]: p["estoque_kg"] for p in produtos_atualizados}
        nome_map = {p["id"]: p["nome"] for p in produtos_atualizados}
        for produto_id, kg_total in consumo.items():
            estoque_disp = estoque_map.get(produto_id, 0.0)
            if kg_total > estoque_disp + 1e-6:
                nome = nome_map.get(produto_id, "Produto")
                QMessageBox.warning(
                    self,
                    "Atenção",
                    f"Estoque insuficiente para {nome}. Disponível: {estoque_disp:.3f} kg."
                )
                return

        data_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        criar_venda(data_hora, itens)

        QMessageBox.information(self, "Sucesso", "Venda registrada com sucesso.")

        self.produtos = listar_produtos_ativos()
        self.table.setRowCount(0)
        if self.produtos:
            self.add_row()
        else:
            self.btn_add.setEnabled(False)
            self.btn_remove.setEnabled(False)
            self.btn_finalizar.setEnabled(False)
