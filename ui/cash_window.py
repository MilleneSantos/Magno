# -*- coding: utf-8 -*-
from datetime import datetime

from PySide6.QtCore import Qt, QDate, QTimer
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QMessageBox, QComboBox, QLineEdit, QDoubleSpinBox, QTableWidget,
    QTableWidgetItem, QDateEdit, QHeaderView
)

from database import (
    money_to_cents,
    format_brl,
    criar_lancamento_caixa,
    remover_lancamento_caixa,
    listar_lancamentos_caixa_dia,
    listar_vendas_dia,
    listar_compras_dia,
    buscar_itens_vendas_dia,
    buscar_itens_compras_dia,
    buscar_itens_vendas_mes,
    buscar_itens_compras_mes,
    salvar_saldo_inicial_caixa,
    obter_fechamento_caixa,
    obter_totais_caixa_dia,
    fechar_caixa,
    buscar_caixa_mes,
)


class CashWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Magno - Caixa")
        self.resize(820, 520)

        main = QVBoxLayout()

        # Data
        top = QHBoxLayout()
        top.addWidget(QLabel("Data:"))
        self.dt_dia = QDateEdit(QDate.currentDate())
        self.dt_dia.setDisplayFormat("dd/MM/yyyy")
        self.dt_dia.setCalendarPopup(True)
        top.addWidget(self.dt_dia)
        top.addStretch()
        main.addLayout(top)

        # Saldo inicial
        saldo_layout = QHBoxLayout()
        saldo_layout.addWidget(QLabel("Saldo inicial (R$):"))
        self.sp_saldo_inicial = QDoubleSpinBox()
        self.sp_saldo_inicial.setMaximum(9999999)
        self.sp_saldo_inicial.setDecimals(2)
        self.sp_saldo_inicial.setPrefix("R$ ")
        saldo_layout.addWidget(self.sp_saldo_inicial)
        self.btn_salvar_saldo = QPushButton("Salvar saldo inicial")
        saldo_layout.addWidget(self.btn_salvar_saldo)
        saldo_layout.addStretch()
        main.addLayout(saldo_layout)

        # Lançamentos extras
        lanc_layout = QHBoxLayout()
        self.cb_tipo = QComboBox()
        self.cb_tipo.addItem("Entrada", "entrada")
        self.cb_tipo.addItem("Saída", "saida")
        self.ed_descricao = QLineEdit()
        self.ed_descricao.setPlaceholderText("Descrição")
        self.sp_valor = QDoubleSpinBox()
        self.sp_valor.setMaximum(9999999)
        self.sp_valor.setDecimals(2)
        self.sp_valor.setPrefix("R$ ")
        self.btn_adicionar = QPushButton("Adicionar lançamento")
        self.btn_remover = QPushButton("Remover lançamento extra")
        self.btn_atualizar = QPushButton("Atualizar")
        self.btn_adicionar.setToolTip("Atalho: Ctrl+N")
        self.btn_remover.setToolTip("Atalho: Delete")
        self.btn_atualizar.setToolTip("Atalho: Ctrl+R")

        lanc_layout.addWidget(self.cb_tipo)
        lanc_layout.addWidget(self.ed_descricao)
        lanc_layout.addWidget(self.sp_valor)
        lanc_layout.addWidget(self.btn_adicionar)
        lanc_layout.addWidget(self.btn_remover)
        lanc_layout.addWidget(self.btn_atualizar)
        main.addLayout(lanc_layout)

        # Tabela de movimentações
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Data/Hora", "Tipo", "Descrição", "Valor (R$)", "Origem"]
        )
        self.table.setColumnHidden(0, True)
        self.table.setColumnHidden(5, True)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.setColumnWidth(1, 170)
        self.table.setColumnWidth(4, 120)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        main.addWidget(self.table)

        # Resumo
        resumo = QVBoxLayout()
        self.lbl_status = QLabel("")
        self.lbl_vendas = QLabel("Vendas do dia: R$ 0,00")
        self.lbl_compras = QLabel("Compras do dia: R$ 0,00")
        self.lbl_entradas = QLabel("Entradas extras: R$ 0,00")
        self.lbl_saidas = QLabel("Saídas extras: R$ 0,00")
        self.lbl_saldo_inicial = QLabel("Saldo inicial: R$ 0,00")
        self.lbl_saldo_final = QLabel("Saldo final: R$ 0,00")
        self.lbl_saldo_final.setStyleSheet("font-weight: bold;")

        resumo.addWidget(self.lbl_status)
        resumo.addWidget(self.lbl_vendas)
        resumo.addWidget(self.lbl_compras)
        resumo.addWidget(self.lbl_entradas)
        resumo.addWidget(self.lbl_saidas)
        resumo.addWidget(self.lbl_saldo_inicial)
        resumo.addWidget(self.lbl_saldo_final)

        main.addLayout(resumo)

        # Ações finais
        actions = QHBoxLayout()
        self.cb_periodo = QComboBox()
        self.cb_periodo.addItem("Relatório do dia", "dia")
        self.cb_periodo.addItem("Relatório do mês", "mes")
        self.btn_relatorio = QPushButton("Gerar relatório do caixa")
        self.btn_fechar = QPushButton("Fechar caixa")
        actions.addWidget(self.cb_periodo)
        actions.addWidget(self.btn_relatorio)
        actions.addStretch()
        actions.addWidget(self.btn_fechar)
        main.addLayout(actions)

        self.setLayout(main)

        # Eventos
        self.dt_dia.dateChanged.connect(self.load_day)
        self.btn_salvar_saldo.clicked.connect(self.save_saldo_inicial)
        self.btn_adicionar.clicked.connect(self.add_lancamento)
        self.btn_remover.clicked.connect(self.remove_lancamento)
        self.btn_atualizar.clicked.connect(self.refresh_view)
        self.btn_fechar.clicked.connect(self.close_caixa)
        self.btn_relatorio.clicked.connect(self.gerar_relatorio_caixa)
        self.sp_saldo_inicial.valueChanged.connect(self.update_totals)

        self.shortcut_add = QShortcut(QKeySequence("Ctrl+N"), self)
        self.shortcut_add.activated.connect(self.add_lancamento)
        self.shortcut_remove = QShortcut(QKeySequence("Delete"), self)
        self.shortcut_remove.activated.connect(self.remove_lancamento)
        self.shortcut_refresh = QShortcut(QKeySequence("Ctrl+R"), self)
        self.shortcut_refresh.activated.connect(self.refresh_view)
        self.shortcut_back = QShortcut(QKeySequence("Ctrl+W"), self)
        self.shortcut_back.activated.connect(self.close)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh_view)
        self.refresh_timer.start(30000)

        self.load_day()

    def current_date_sql(self) -> str:
        return self.dt_dia.date().toString("yyyy-MM-dd")

    def format_produtos_descricao(self, produtos):
        if not produtos:
            return ""
        return " - " + produtos.replace(",", ", ")

    def update_status(self):
        data = self.current_date_sql()
        fechamento = obter_fechamento_caixa(data)
        if fechamento and fechamento["fechado_em"]:
            self.lbl_status.setText(f"Fechado em: {fechamento['fechado_em']}")
        else:
            self.lbl_status.setText("")

    def load_day(self):
        data = self.current_date_sql()
        fechamento = obter_fechamento_caixa(data)
        saldo_inicial = fechamento["saldo_inicial_centavos"] if fechamento else 0
        self.sp_saldo_inicial.blockSignals(True)
        self.sp_saldo_inicial.setValue(saldo_inicial / 100)
        self.sp_saldo_inicial.blockSignals(False)

        self.refresh_view()

    def refresh_view(self):
        self.update_status()
        self.load_lancamentos()
        self.update_totals()

    def load_lancamentos(self):
        data = self.current_date_sql()
        movimentos = []
        for row in listar_vendas_dia(data):
            descricao = f"Venda #{row['id']}{self.format_produtos_descricao(row['produtos'])}"
            movimentos.append({
                "id": row["id"],
                "data_hora": row["data_hora"],
                "tipo": "Venda",
                "descricao": descricao,
                "valor_centavos": int(row["total_centavos"]),
                "origem": "venda",
            })

        for row in listar_compras_dia(data):
            descricao = f"Compra #{row['id']}{self.format_produtos_descricao(row['produtos'])}"
            movimentos.append({
                "id": row["id"],
                "data_hora": row["data_hora"],
                "tipo": "Compra",
                "descricao": descricao,
                "valor_centavos": int(row["total_centavos"]),
                "origem": "compra",
            })

        for row in listar_lancamentos_caixa_dia(data):
            tipo_label = "Entrada" if row["tipo"] == "entrada" else "Saída"
            movimentos.append({
                "id": row["id"],
                "data_hora": row["data_hora"],
                "tipo": tipo_label,
                "descricao": row["descricao"],
                "valor_centavos": int(row["valor_centavos"]),
                "origem": "extra",
            })

        movimentos.sort(key=lambda item: item["data_hora"])

        self.table.setRowCount(0)
        for r, row in enumerate(movimentos):
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(str(row["id"])))
            data_hora = row["data_hora"][:16] if row["data_hora"] else ""
            self.table.setItem(r, 1, QTableWidgetItem(data_hora))
            self.table.setItem(r, 2, QTableWidgetItem(row["tipo"]))
            self.table.setItem(r, 3, QTableWidgetItem(row["descricao"]))

            is_saida = row["tipo"] in ("Compra", "Saída")
            valor = row["valor_centavos"]
            valor_texto = format_brl(valor, with_symbol=True)
            if is_saida:
                valor_texto = f"-{valor_texto}"

            valor_item = QTableWidgetItem(valor_texto)
            valor_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            valor_item.setData(Qt.UserRole, -valor if is_saida else valor)
            if is_saida:
                valor_item.setForeground(QColor("#b91c1c"))
            self.table.setItem(r, 4, valor_item)

            self.table.setItem(r, 5, QTableWidgetItem(row["origem"]))

        self.table.resizeRowsToContents()

    def update_totals(self):
        data = self.current_date_sql()
        totais = obter_totais_caixa_dia(data)
        saldo_inicial = money_to_cents(self.sp_saldo_inicial.value())
        saldo_final = (
            saldo_inicial
            + totais["total_vendas_centavos"]
            + totais["entradas_centavos"]
            - totais["total_compras_centavos"]
            - totais["saidas_centavos"]
        )

        self.lbl_vendas.setText(
            f"Vendas do dia: {format_brl(totais['total_vendas_centavos'], with_symbol=True)}"
        )
        self.lbl_compras.setText(
            f"Compras do dia: {format_brl(totais['total_compras_centavos'], with_symbol=True)}"
        )
        self.lbl_entradas.setText(
            f"Entradas extras: {format_brl(totais['entradas_centavos'], with_symbol=True)}"
        )
        self.lbl_saidas.setText(
            f"Saídas extras: {format_brl(totais['saidas_centavos'], with_symbol=True)}"
        )
        self.lbl_saldo_inicial.setText(
            f"Saldo inicial: {format_brl(saldo_inicial, with_symbol=True)}"
        )

        self.lbl_saldo_final.setText(
            f"Saldo final: {format_brl(saldo_final, with_symbol=True)}"
        )
        if saldo_final < 0:
            self.lbl_saldo_final.setStyleSheet("font-weight: bold; color: #b91c1c;")
        else:
            self.lbl_saldo_final.setStyleSheet("font-weight: bold;")

    def save_saldo_inicial(self):
        saldo_centavos = money_to_cents(self.sp_saldo_inicial.value())
        salvar_saldo_inicial_caixa(self.current_date_sql(), saldo_centavos)
        QMessageBox.information(self, "Sucesso", "Saldo inicial salvo com sucesso.")
        self.update_totals()

    def add_lancamento(self):
        descricao = self.ed_descricao.text().strip()
        if not descricao:
            QMessageBox.warning(self, "Atenção", "Informe a descrição do lançamento.")
            return

        valor = self.sp_valor.value()
        if valor <= 0:
            QMessageBox.warning(self, "Atenção", "O valor precisa ser maior que zero.")
            return

        tipo = self.cb_tipo.currentData()
        data = self.current_date_sql()
        data_hora = f"{data} {datetime.now().strftime('%H:%M:%S')}"

        criar_lancamento_caixa(data_hora, tipo, descricao, money_to_cents(valor))
        self.ed_descricao.clear()
        self.sp_valor.setValue(0)
        self.load_lancamentos()
        self.update_totals()

    def remove_lancamento(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Atenção", "Selecione um lançamento para remover.")
            return

        origem = self.table.item(row, 5).text()
        if origem != "extra":
            QMessageBox.warning(
                self,
                "Atenção",
                "Apenas lançamentos extras podem ser removidos."
            )
            return

        lancamento_id = int(self.table.item(row, 0).text())
        resp = QMessageBox.question(
            self,
            "Confirmar",
            "Deseja remover o lançamento selecionado?"
        )
        if resp != QMessageBox.Yes:
            return

        remover_lancamento_caixa(lancamento_id)
        self.load_lancamentos()
        self.update_totals()

    def close_caixa(self):
        saldo_inicial_centavos = money_to_cents(self.sp_saldo_inicial.value())
        salvar_saldo_inicial_caixa(self.current_date_sql(), saldo_inicial_centavos)

        totais = obter_totais_caixa_dia(self.current_date_sql())
        saldo_final = (
            saldo_inicial_centavos
            + totais["total_vendas_centavos"]
            + totais["entradas_centavos"]
            - totais["total_compras_centavos"]
            - totais["saidas_centavos"]
        )
        fechar_caixa(
            self.current_date_sql(),
            saldo_inicial_centavos,
            saldo_final
        )
        QMessageBox.information(self, "Sucesso", "Caixa fechado com sucesso.")
        self.load_day()

    def gerar_relatorio_caixa(self):
        try:
            import pandas as pd
        except ModuleNotFoundError:
            QMessageBox.warning(
                self,
                "Atenção",
                "Biblioteca pandas não encontrada. Instale as dependências do projeto."
            )
            return

        data = self.current_date_sql()
        periodo = self.cb_periodo.currentData()
        if periodo == "dia":
            totais = obter_totais_caixa_dia(data)
            saldo_inicial_centavos = money_to_cents(self.sp_saldo_inicial.value())
            saldo_final_centavos = (
                saldo_inicial_centavos
                + totais["total_vendas_centavos"]
                + totais["entradas_centavos"]
                - totais["total_compras_centavos"]
                - totais["saidas_centavos"]
            )
            resumo = [
                ["Saldo inicial", saldo_inicial_centavos / 100],
                ["Vendas do dia", totais["total_vendas_centavos"] / 100],
                ["Compras do dia", totais["total_compras_centavos"] / 100],
                ["Entradas extras", totais["entradas_centavos"] / 100],
                ["Saídas extras", totais["saidas_centavos"] / 100],
                ["Saldo final", saldo_final_centavos / 100],
            ]
            df_resumo = pd.DataFrame(resumo, columns=["Descrição", "Valor"])

            movimentos = []
            for row in listar_vendas_dia(data):
                descricao = f"Venda #{row['id']}{self.format_produtos_descricao(row['produtos'])}"
                movimentos.append([
                    row["data_hora"],
                    "Venda",
                    descricao,
                    row["total_centavos"] / 100,
                ])

            for row in listar_compras_dia(data):
                descricao = f"Compra #{row['id']}{self.format_produtos_descricao(row['produtos'])}"
                movimentos.append([
                    row["data_hora"],
                    "Compra",
                    descricao,
                    -row["total_centavos"] / 100,
                ])

            for row in listar_lancamentos_caixa_dia(data):
                valor = row["valor_centavos"] / 100
                if row["tipo"] == "saida":
                    valor = -valor
                movimentos.append([
                    row["data_hora"],
                    "Entrada" if row["tipo"] == "entrada" else "Saída",
                    row["descricao"],
                    valor,
                ])

            movimentos.sort(key=lambda item: item[0])
            df_mov = pd.DataFrame(
                movimentos,
                columns=["Data/Hora", "Tipo", "Descrição", "Valor"]
            )

            itens = []
            for row in buscar_itens_vendas_dia(data):
                itens.append([
                    row[0],
                    f"Venda #{row[1]}",
                    "Venda",
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                ])
            for row in buscar_itens_compras_dia(data):
                itens.append([
                    row[0],
                    f"Compra #{row[1]}",
                    "Compra",
                    row[2],
                    row[3],
                    row[4],
                    -row[5],
                ])

            itens.sort(key=lambda item: item[0])
            df_itens = pd.DataFrame(
                itens,
                columns=["Data/Hora", "Origem", "Tipo", "Produto", "Kg", "Preço/kg", "Total (R$)"]
            )

            nome_arquivo = f"Relatorio_Caixa_{data}.xlsx"
            titulo = f"Relatório do Caixa - {self.dt_dia.date().toString('dd/MM/yyyy')}"
        else:
            mes = self.dt_dia.date().month()
            ano = self.dt_dia.date().year()
            linhas = buscar_caixa_mes(ano, mes)
            if not linhas:
                QMessageBox.information(self, "Aviso", "Não há dados para este mês.")
                return

            df_mov = pd.DataFrame(linhas, columns=[
                "Data", "Saldo Inicial", "Vendas", "Compras",
                "Entradas Extras", "Saídas Extras", "Saldo Final"
            ])

            total_vendas = df_mov["Vendas"].sum()
            total_compras = df_mov["Compras"].sum()
            total_entradas = df_mov["Entradas Extras"].sum()
            total_saidas = df_mov["Saídas Extras"].sum()
            saldo_inicial = df_mov["Saldo Inicial"].iloc[0] if not df_mov.empty else 0
            saldo_final = saldo_inicial + total_vendas + total_entradas - total_compras - total_saidas

            df_resumo = pd.DataFrame([
                ["Saldo inicial do mês", saldo_inicial],
                ["Total de vendas", total_vendas],
                ["Total de compras", total_compras],
                ["Total de entradas extras", total_entradas],
                ["Total de saídas extras", total_saidas],
                ["Saldo final do mês", saldo_final],
            ], columns=["Descrição", "Valor"])

            itens = []
            for row in buscar_itens_vendas_mes(ano, mes):
                itens.append([
                    row[0],
                    f"Venda #{row[1]}",
                    "Venda",
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                ])
            for row in buscar_itens_compras_mes(ano, mes):
                itens.append([
                    row[0],
                    f"Compra #{row[1]}",
                    "Compra",
                    row[2],
                    row[3],
                    row[4],
                    -row[5],
                ])

            itens.sort(key=lambda item: item[0])
            df_itens = pd.DataFrame(
                itens,
                columns=["Data/Hora", "Origem", "Tipo", "Produto", "Kg", "Preço/kg", "Total (R$)"]
            )

            nome_arquivo = f"Relatorio_Caixa_{ano}-{mes:02d}.xlsx"
            titulo = f"Relatório do Caixa - {mes:02d}/{ano}"

        try:
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.chart import BarChart, Reference
            from openpyxl.utils import get_column_letter

            with pd.ExcelWriter(nome_arquivo, engine="openpyxl") as writer:
                df_resumo.to_excel(writer, sheet_name="Resumo", index=False, startrow=1)
                df_mov.to_excel(writer, sheet_name="Movimentações", index=False, startrow=1)
                df_itens.to_excel(writer, sheet_name="Itens", index=False, startrow=1)

                wb = writer.book

                header_fill = PatternFill("solid", fgColor="1F4E78")
                header_font = Font(color="FFFFFF", bold=True)
                title_font = Font(size=14, bold=True, color="1F2937")
                row_fill = PatternFill("solid", fgColor="F7F9FB")
                thin = Side(style="thin", color="D0D7DE")
                border = Border(left=thin, right=thin, top=thin, bottom=thin)
                total_border = Border(top=Side(style="medium", color="94A3B8"))

                def aplicar_estilo_base(ws, titulo_texto: str, colunas: int):
                    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=colunas)
                    cell = ws.cell(row=1, column=1)
                    cell.value = titulo_texto
                    cell.font = title_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    ws.row_dimensions[1].height = 24

                    for col in range(1, colunas + 1):
                        header = ws.cell(row=2, column=col)
                        header.font = header_font
                        header.fill = header_fill
                        header.alignment = Alignment(horizontal="center", vertical="center")
                        header.border = border

                    ws.auto_filter.ref = f"A2:{get_column_letter(colunas)}2"
                    ws.freeze_panes = "A3"
                    ws.sheet_view.showGridLines = False

                def aplicar_listras(ws, colunas: int):
                    for row in range(3, ws.max_row + 1):
                        if (row - 3) % 2 == 1:
                            for col in range(1, colunas + 1):
                                ws.cell(row=row, column=col).fill = row_fill

                        for col in range(1, colunas + 1):
                            ws.cell(row=row, column=col).border = border

                ws_resumo = wb["Resumo"]
                aplicar_estilo_base(ws_resumo, titulo, 2)
                ws_resumo.column_dimensions["A"].width = 28
                ws_resumo.column_dimensions["B"].width = 18

                for row in ws_resumo.iter_rows(min_row=3, max_col=2):
                    row[0].font = Font(bold=True)
                    row[1].number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'
                    row[1].alignment = Alignment(horizontal="right")

                aplicar_listras(ws_resumo, 2)

                ws_mov = wb["Movimentações"]
                aplicar_estilo_base(ws_mov, "Movimentações", len(df_mov.columns))
                for col_idx, col_name in enumerate(df_mov.columns, start=1):
                    width = 16
                    if col_name in ("Descrição", "Produto"):
                        width = 28
                    ws_mov.column_dimensions[get_column_letter(col_idx)].width = width

                for row in ws_mov.iter_rows(min_row=3, max_col=len(df_mov.columns)):
                    for cell in row:
                        cell.border = border

                if periodo == "dia":
                    for row in ws_mov.iter_rows(min_row=3, max_col=4):
                        row[3].number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'
                        row[3].alignment = Alignment(horizontal="right")
                else:
                    for row in ws_mov.iter_rows(min_row=3, max_col=7):
                        for idx in range(1, 7):
                            row[idx].number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'
                            row[idx].alignment = Alignment(horizontal="right")

                aplicar_listras(ws_mov, len(df_mov.columns))

                if periodo == "mes" and len(df_mov) > 0:
                    data_start = 3
                    data_end = data_start + len(df_mov) - 1
                    chart = BarChart()
                    chart.title = "Vendas x Compras"
                    chart.y_axis.title = "R$"
                    chart.x_axis.title = "Data"
                    data = Reference(ws_mov, min_col=3, max_col=4, min_row=2, max_row=data_end)
                    cats = Reference(ws_mov, min_col=1, min_row=data_start, max_row=data_end)
                    chart.add_data(data, titles_from_data=True)
                    chart.set_categories(cats)
                    chart.height = 8
                    chart.width = 18
                    ws_mov.add_chart(chart, "I3")

                ws_itens = wb["Itens"]
                aplicar_estilo_base(ws_itens, "Itens de venda/compra", len(df_itens.columns))
                ws_itens.column_dimensions["A"].width = 20
                ws_itens.column_dimensions["B"].width = 14
                ws_itens.column_dimensions["C"].width = 10
                ws_itens.column_dimensions["D"].width = 28
                ws_itens.column_dimensions["E"].width = 12
                ws_itens.column_dimensions["F"].width = 14
                ws_itens.column_dimensions["G"].width = 14

                for row in ws_itens.iter_rows(min_row=3, max_col=7):
                    row[4].number_format = '0.000 "kg"'
                    row[5].number_format = 'R$ #,##0.00'
                    row[6].number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'
                    row[4].alignment = Alignment(horizontal="right")
                    row[5].alignment = Alignment(horizontal="right")
                    row[6].alignment = Alignment(horizontal="right")

                aplicar_listras(ws_itens, len(df_itens.columns))

                if len(df_itens) > 0:
                    data_start = 3
                    data_end = data_start + len(df_itens) - 1
                    total_row = data_end + 1
                    ws_itens.cell(row=total_row, column=4, value="Total").font = Font(bold=True)

                    total_kg = ws_itens.cell(
                        row=total_row,
                        column=5,
                        value=f"=SUBTOTAL(109,E{data_start}:E{data_end})"
                    )
                    total_kg.font = Font(bold=True)
                    total_kg.number_format = '0.000 "kg"'
                    total_kg.alignment = Alignment(horizontal="right")

                    total_valor = ws_itens.cell(
                        row=total_row,
                        column=7,
                        value=f"=SUBTOTAL(109,G{data_start}:G{data_end})"
                    )
                    total_valor.font = Font(bold=True)
                    total_valor.number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'
                    total_valor.alignment = Alignment(horizontal="right")

                    for col in range(1, len(df_itens.columns) + 1):
                        ws_itens.cell(row=total_row, column=col).border = total_border
        except ImportError:
            QMessageBox.warning(
                self,
                "Atenção",
                "Biblioteca openpyxl não encontrada. Instale as dependências do projeto."
            )
            return
        except PermissionError:
            QMessageBox.warning(
                self,
                "Atenção",
                "Não foi possível criar o arquivo. Feche o Excel/arquivo e tente novamente."
            )
            return
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Atenção",
                f"Falha ao gerar o relatório: {exc}"
            )
            return

        QMessageBox.information(
            self,
            "Sucesso",
            f"Relatório do caixa criado com sucesso:\n{nome_arquivo}"
        )
