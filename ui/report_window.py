# -*- coding: utf-8 -*-
from datetime import datetime

from PySide6.QtCore import QDate
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QMessageBox, QComboBox, QCheckBox, QDateEdit
)

from database import (
    listar_produtos,
    buscar_vendas_mes,
    buscar_vendas_dia,
    buscar_vendas_periodo,
    buscar_compras_mes,
    buscar_compras_periodo,
    buscar_caixa_mes,
    buscar_caixa_periodo,
    buscar_movimentacao_estoque_mes,
    buscar_movimentacao_estoque_periodo,
)


def _safe_div(numer: float, denom: float) -> float:
    return numer / denom if denom else 0


class ReportWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Magno - Relatórios")
        self.resize(640, 320)

        main = QVBoxLayout()

        # Mês / Ano
        top = QHBoxLayout()
        self.cb_mes = QComboBox()
        for i in range(1, 13):
            self.cb_mes.addItem(f"{i:02d}", i)

        self.cb_ano = QComboBox()
        for a in (2026,):
            self.cb_ano.addItem(str(a), a)

        top.addWidget(QLabel("Mês:"))
        top.addWidget(self.cb_mes)
        top.addWidget(QLabel("Ano:"))
        top.addWidget(self.cb_ano)
        top.addStretch()
        main.addLayout(top)

        # Período personalizado
        periodo = QHBoxLayout()
        self.chk_periodo = QCheckBox("Período personalizado")
        self.dt_inicio = QDateEdit(QDate.currentDate().addMonths(-1))
        self.dt_inicio.setDisplayFormat("dd/MM/yyyy")
        self.dt_inicio.setCalendarPopup(True)
        self.dt_fim = QDateEdit(QDate.currentDate())
        self.dt_fim.setDisplayFormat("dd/MM/yyyy")
        self.dt_fim.setCalendarPopup(True)
        self.dt_inicio.setEnabled(False)
        self.dt_fim.setEnabled(False)

        periodo.addWidget(self.chk_periodo)
        periodo.addWidget(QLabel("De:"))
        periodo.addWidget(self.dt_inicio)
        periodo.addWidget(QLabel("Até:"))
        periodo.addWidget(self.dt_fim)
        periodo.addStretch()
        main.addLayout(periodo)

        # Vendas do dia
        daily = QHBoxLayout()
        self.chk_vendas_dia = QCheckBox("Vendas do dia")
        self.dt_dia = QDateEdit(QDate.currentDate())
        self.dt_dia.setDisplayFormat("dd/MM/yyyy")
        self.dt_dia.setCalendarPopup(True)
        self.dt_dia.setEnabled(False)

        daily.addWidget(self.chk_vendas_dia)
        daily.addWidget(self.dt_dia)
        daily.addStretch()
        main.addLayout(daily)

        # Filtro por produto
        filtro = QHBoxLayout()
        filtro.addWidget(QLabel("Produto:"))
        self.cb_produto = QComboBox()
        filtro.addWidget(self.cb_produto)
        filtro.addStretch()
        main.addLayout(filtro)

        self.btn_gerar = QPushButton("Gerar Excel")
        self.btn_gerar.setMinimumHeight(36)
        main.addWidget(self.btn_gerar)

        self.setLayout(main)

        self.btn_gerar.clicked.connect(self.gerar_excel)
        self.chk_vendas_dia.toggled.connect(self.update_mode)
        self.chk_periodo.toggled.connect(self.update_mode)
        self.shortcut_back = QShortcut(QKeySequence("Ctrl+W"), self)
        self.shortcut_back.activated.connect(self.close)

        self.load_produtos()
        self.update_mode()

    def load_produtos(self):
        self.cb_produto.clear()
        self.cb_produto.addItem("Todos os produtos", None)
        for p in listar_produtos(incluir_inativos=True):
            self.cb_produto.addItem(p["nome"], p["id"])

    def update_mode(self):
        usar_dia = self.chk_vendas_dia.isChecked()
        usar_periodo = self.chk_periodo.isChecked()

        self.cb_mes.setEnabled(not usar_dia and not usar_periodo)
        self.cb_ano.setEnabled(not usar_dia and not usar_periodo)
        self.dt_dia.setEnabled(usar_dia)
        self.chk_periodo.setEnabled(not usar_dia)
        self.dt_inicio.setEnabled(usar_periodo and not usar_dia)
        self.dt_fim.setEnabled(usar_periodo and not usar_dia)

    def gerar_excel(self):
        try:
            import pandas as pd
        except ModuleNotFoundError:
            QMessageBox.warning(
                self,
                "Atenção",
                "Biblioteca pandas não encontrada. Instale as dependências do projeto."
            )
            return

        def calcular_kpis(df_vendas, total_compras: float = 0):
            total_vendas = df_vendas["Total"].sum() if not df_vendas.empty else 0
            total_kg = df_vendas["Kg"].sum() if not df_vendas.empty else 0
            qtd_vendas = df_vendas["Data/Hora"].nunique() if not df_vendas.empty else 0
            ticket_medio = _safe_div(total_vendas, qtd_vendas)
            preco_medio_kg = _safe_div(total_vendas, total_kg)
            lucro = total_vendas - total_compras
            margem = _safe_div(lucro, total_vendas)
            return total_vendas, total_kg, ticket_medio, preco_medio_kg, margem, lucro

        produto_id = self.cb_produto.currentData()
        usar_vendas_dia = self.chk_vendas_dia.isChecked()
        usar_periodo = self.chk_periodo.isChecked()
        df_estoque = None

        if usar_vendas_dia:
            data_sql = self.dt_dia.date().toString("yyyy-MM-dd")
            data_label = self.dt_dia.date().toString("dd/MM/yyyy")
            vendas = buscar_vendas_dia(data_sql, produto_id)
            if not vendas:
                QMessageBox.information(self, "Aviso", "Não há vendas para este dia.")
                return

            compras = buscar_compras_periodo(data_sql, data_sql, produto_id)

            df_vendas = pd.DataFrame(vendas, columns=[
                "Data/Hora", "Produto", "Kg", "Preço/kg", "Total"
            ])
            df_compras = pd.DataFrame(compras, columns=[
                "Data/Hora", "Produto", "Kg", "Preço/kg", "Total"
            ])
            df_caixa = pd.DataFrame(columns=[
                "Data", "Saldo Inicial", "Vendas", "Compras",
                "Entradas Extras", "Saídas Extras", "Saldo Final"
            ])

            total_compras = df_compras["Total"].sum() if not df_compras.empty else 0
            total_vendas, total_kg, ticket_medio, preco_medio_kg, margem, _ = calcular_kpis(
                df_vendas, total_compras
            )

            df_resumo = pd.DataFrame([
                ["Total de Vendas", total_vendas],
                ["Total vendido (kg)", total_kg],
                ["Ticket médio", ticket_medio],
                ["Preço médio/kg", preco_medio_kg],
                ["Margem (%)", margem],
            ], columns=["Descrição", "Valor"])

            titulo_relatorio = f"Relatório Magno - Vendas do dia {data_label}"
            nome_arquivo = f"Relatorio_Magno_Dia_{data_sql}.xlsx"
            sheets = ["Resumo", "Vendas"]
            periodo_label = data_label
        else:
            if usar_periodo:
                data_inicio = self.dt_inicio.date().toString("yyyy-MM-dd")
                data_fim = self.dt_fim.date().toString("yyyy-MM-dd")
                if self.dt_inicio.date() > self.dt_fim.date():
                    QMessageBox.warning(self, "Atenção", "Data inicial maior que a data final.")
                    return

                vendas = buscar_vendas_periodo(data_inicio, data_fim, produto_id)
                compras = buscar_compras_periodo(data_inicio, data_fim, produto_id)
                caixa = buscar_caixa_periodo(data_inicio, data_fim) if produto_id is None else []
                estoque = buscar_movimentacao_estoque_periodo(data_inicio, data_fim, produto_id)
                periodo_label = f"{self.dt_inicio.date().toString('dd/MM/yyyy')} a {self.dt_fim.date().toString('dd/MM/yyyy')}"
                nome_arquivo = f"Relatorio_Magno_Periodo_{data_inicio}_a_{data_fim}.xlsx"
                titulo_relatorio = f"Relatório Magno - {periodo_label}"
            else:
                mes = self.cb_mes.currentData()
                ano = self.cb_ano.currentData()
                vendas = buscar_vendas_mes(ano, mes, produto_id)
                compras = buscar_compras_mes(ano, mes, produto_id)
                caixa = buscar_caixa_mes(ano, mes) if produto_id is None else []
                estoque = buscar_movimentacao_estoque_mes(ano, mes, produto_id)
                periodo_label = f"{mes:02d}/{ano}"
                nome_arquivo = f"Relatorio_Magno_{mes:02d}-{ano}.xlsx"
                titulo_relatorio = f"Relatório Magno - {periodo_label}"

            df_vendas = pd.DataFrame(vendas, columns=[
                "Data/Hora", "Produto", "Kg", "Preço/kg", "Total"
            ])

            df_compras = pd.DataFrame(compras, columns=[
                "Data/Hora", "Produto", "Kg", "Preço/kg", "Total"
            ])

            df_caixa = pd.DataFrame(caixa, columns=[
                "Data", "Saldo Inicial", "Vendas", "Compras",
                "Entradas Extras", "Saídas Extras", "Saldo Final"
            ])

            df_estoque = pd.DataFrame(estoque, columns=[
                "Produto", "Compras (kg)", "Vendas (kg)", "Ajustes (kg)",
                "Saldo período (kg)", "Estoque atual (kg)",
                "Preço compra (R$/kg)", "Preço venda (R$/kg)"
            ])
            if not df_estoque.empty:
                vendas_valor = (
                    df_vendas.groupby("Produto")["Total"].sum()
                    if not df_vendas.empty else pd.Series(dtype=float)
                )
                compras_valor = (
                    df_compras.groupby("Produto")["Total"].sum()
                    if not df_compras.empty else pd.Series(dtype=float)
                )
                df_estoque = df_estoque[["Produto", "Estoque atual (kg)"]].copy()
                df_estoque["Compras (R$)"] = df_estoque["Produto"].map(compras_valor).fillna(0)
                df_estoque["Vendas (R$)"] = df_estoque["Produto"].map(vendas_valor).fillna(0)
                df_estoque["Lucro (R$)"] = df_estoque["Vendas (R$)"] - df_estoque["Compras (R$)"]
            else:
                df_estoque = pd.DataFrame(columns=[
                    "Produto",
                    "Estoque atual (kg)",
                    "Compras (R$)",
                    "Vendas (R$)",
                    "Lucro (R$)",
                ])

            if df_vendas.empty and df_compras.empty and df_caixa.empty and df_estoque.empty:
                QMessageBox.information(self, "Aviso", "Não há dados para este período.")
                return

            total_compras = df_compras["Total"].sum() if not df_compras.empty else 0
            total_vendas, total_kg, ticket_medio, preco_medio_kg, margem, lucro = calcular_kpis(
                df_vendas, total_compras
            )

            df_resumo = [
                ["Total de Vendas", total_vendas],
                ["Total vendido (kg)", total_kg],
                ["Ticket médio", ticket_medio],
                ["Preço médio/kg", preco_medio_kg],
                ["Margem (%)", margem],
                ["Total de Compras", total_compras],
                ["Lucro Bruto", lucro],
            ]

            if produto_id is None:
                saldo_label = "Saldo Final do Período" if usar_periodo else "Saldo Final do Mês"
                total_entradas = df_caixa["Entradas Extras"].sum() if not df_caixa.empty else 0
                total_saidas = df_caixa["Saídas Extras"].sum() if not df_caixa.empty else 0
                saldo_inicial = df_caixa["Saldo Inicial"].iloc[0] if not df_caixa.empty else 0
                saldo_final = df_caixa["Saldo Final"].iloc[-1] if not df_caixa.empty else (
                    saldo_inicial + total_vendas + total_entradas - total_compras - total_saidas
                )
                df_resumo.extend([
                    ["Total de Entradas Extras", total_entradas],
                    ["Total de Saídas Extras", total_saidas],
                    [saldo_label, saldo_final],
                ])

            df_resumo = pd.DataFrame(df_resumo, columns=["Descrição", "Valor"])

            sheets = ["Resumo", "Vendas", "Compras", "Estoque"]
            if produto_id is None:
                sheets.append("Caixa")

        try:
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils import get_column_letter

            generated_at = datetime.now().strftime("%d/%m/%Y %H:%M")
            header_row = 5

            with pd.ExcelWriter(nome_arquivo, engine="openpyxl") as writer:
                df_resumo.to_excel(writer, sheet_name="Resumo", index=False, startrow=header_row - 1)
                if "Vendas" in sheets:
                    df_vendas.to_excel(writer, sheet_name="Vendas", index=False, startrow=header_row - 1)
                if "Compras" in sheets:
                    df_compras.to_excel(writer, sheet_name="Compras", index=False, startrow=header_row - 1)
                if "Caixa" in sheets:
                    df_caixa.to_excel(writer, sheet_name="Caixa", index=False, startrow=header_row - 1)
                if "Estoque" in sheets and df_estoque is not None:
                    df_estoque.to_excel(writer, sheet_name="Estoque", index=False, startrow=header_row - 1)

                wb = writer.book

                header_fill = PatternFill("solid", fgColor="1F4E78")
                header_font = Font(color="FFFFFF", bold=True)
                title_font = Font(size=16, bold=True, color="1F2937")
                meta_label_font = Font(bold=True, color="475569")
                meta_value_font = Font(color="475569")
                row_fill = PatternFill("solid", fgColor="F7F9FB")
                thin = Side(style="thin", color="D0D7DE")
                border = Border(left=thin, right=thin, top=thin, bottom=thin)
                total_border = Border(top=Side(style="medium", color="94A3B8"))
                positive_fill = PatternFill("solid", fgColor="E8F5E9")
                negative_fill = PatternFill("solid", fgColor="FDECEC")

                def aplicar_estilo_base(ws, titulo: str, colunas: int):
                    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=colunas)
                    cell = ws.cell(row=1, column=1)
                    cell.value = titulo
                    cell.font = title_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    ws.row_dimensions[1].height = 28
                    ws.row_dimensions[4].height = 6

                    ws.cell(row=2, column=1, value="Período:").font = meta_label_font
                    ws.cell(row=2, column=2, value=periodo_label).font = meta_value_font
                    ws.cell(row=3, column=1, value="Gerado em:").font = meta_label_font
                    ws.cell(row=3, column=2, value=generated_at).font = meta_value_font

                    for col in range(1, colunas + 1):
                        header = ws.cell(row=header_row, column=col)
                        header.font = header_font
                        header.fill = header_fill
                        header.alignment = Alignment(horizontal="center", vertical="center")
                        header.border = border

                    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(colunas)}{header_row}"
                    ws.freeze_panes = f"A{header_row + 1}"
                    ws.sheet_view.showGridLines = False

                def aplicar_listras(ws, colunas: int, start_row: int):
                    for row in range(start_row, ws.max_row + 1):
                        if (row - start_row) % 2 == 1:
                            for col in range(1, colunas + 1):
                                ws.cell(row=row, column=col).fill = row_fill

                        for col in range(1, colunas + 1):
                            ws.cell(row=row, column=col).border = border

                def adicionar_total_mov(ws, data_len: int, col_label: int, sum_cols: list[tuple[int, str]]):
                    if data_len == 0:
                        return
                    data_start = header_row + 1
                    data_end = data_start + data_len - 1
                    total_row = data_end + 1

                    ws.cell(row=total_row, column=col_label, value="Total").font = Font(bold=True)
                    for col_idx, number_format in sum_cols:
                        col_letter = get_column_letter(col_idx)
                        cell = ws.cell(
                            row=total_row,
                            column=col_idx,
                            value=f"=SUBTOTAL(109,{col_letter}{data_start}:{col_letter}{data_end})"
                        )
                        cell.font = Font(bold=True)
                        cell.number_format = number_format
                        cell.alignment = Alignment(horizontal="right")

                    for col in range(1, ws.max_column + 1):
                        ws.cell(row=total_row, column=col).border = total_border

                # Resumo
                ws = wb["Resumo"]
                aplicar_estilo_base(ws, titulo_relatorio, 2)
                ws.column_dimensions["A"].width = 34
                ws.column_dimensions["B"].width = 20

                start_row = header_row + 1
                for row in ws.iter_rows(min_row=start_row, max_col=2):
                    label = str(row[0].value or "")
                    label_lower = label.casefold()
                    row[0].font = Font(bold=True)

                    if "margem" in label_lower:
                        row[1].number_format = "0.00%"
                    elif "total vendido" in label_lower and "kg" in label_lower:
                        row[1].number_format = '0.000 "kg"'
                    else:
                        row[1].number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'

                    if "lucro bruto" in label_lower or "saldo final" in label_lower:
                        row[0].font = Font(bold=True, color="1F2937")
                        row[1].font = Font(bold=True)
                        try:
                            valor = float(row[1].value)
                            row[1].fill = positive_fill if valor >= 0 else negative_fill
                        except (TypeError, ValueError):
                            pass

                    row[1].alignment = Alignment(horizontal="right")

                aplicar_listras(ws, 2, start_row)

                # Vendas / Compras
                def formatar_aba_mov(nome_aba: str, titulo: str, df_ref):
                    ws_mov = wb[nome_aba]
                    aplicar_estilo_base(ws_mov, titulo, 5)

                    ws_mov.column_dimensions["A"].width = 20  # Data/Hora
                    ws_mov.column_dimensions["B"].width = 24  # Produto
                    ws_mov.column_dimensions["C"].width = 12  # Kg
                    ws_mov.column_dimensions["D"].width = 14  # Preço/kg
                    ws_mov.column_dimensions["E"].width = 14  # Total

                    data_start = header_row + 1
                    for row in ws_mov.iter_rows(min_row=data_start, max_col=5):
                        row[2].number_format = '0.000 "kg"'
                        row[3].number_format = 'R$ #,##0.00'
                        row[4].number_format = 'R$ #,##0.00'
                        row[2].alignment = Alignment(horizontal="right")
                        row[3].alignment = Alignment(horizontal="right")
                        row[4].alignment = Alignment(horizontal="right")

                    aplicar_listras(ws_mov, 5, data_start)
                    adicionar_total_mov(
                        ws_mov,
                        len(df_ref),
                        col_label=2,
                        sum_cols=[(3, '0.000 "kg"'), (5, 'R$ #,##0.00')]
                    )

                if "Vendas" in sheets:
                    formatar_aba_mov("Vendas", "Vendas", df_vendas)
                if "Compras" in sheets:
                    formatar_aba_mov("Compras", "Compras", df_compras)

                # Caixa
                if "Caixa" in sheets:
                    ws_caixa = wb["Caixa"]
                    aplicar_estilo_base(ws_caixa, "Caixa", 7)
                    ws_caixa.column_dimensions["A"].width = 14
                    ws_caixa.column_dimensions["B"].width = 16
                    ws_caixa.column_dimensions["C"].width = 14
                    ws_caixa.column_dimensions["D"].width = 14
                    ws_caixa.column_dimensions["E"].width = 18
                    ws_caixa.column_dimensions["F"].width = 16
                    ws_caixa.column_dimensions["G"].width = 16

                    data_start = header_row + 1
                    for row in ws_caixa.iter_rows(min_row=data_start, max_col=7):
                        for idx in range(1, 7):
                            row[idx].number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'
                            row[idx].alignment = Alignment(horizontal="right")

                    aplicar_listras(ws_caixa, 7, data_start)
                    if len(df_caixa) > 0:
                        data_end = data_start + len(df_caixa) - 1
                        total_row = data_end + 1
                        ws_caixa.cell(row=total_row, column=1, value="Totais").font = Font(bold=True)
                        for col_idx in (3, 4, 5, 6):
                            col_letter = get_column_letter(col_idx)
                            cell = ws_caixa.cell(
                                row=total_row,
                                column=col_idx,
                                value=f"=SUBTOTAL(109,{col_letter}{data_start}:{col_letter}{data_end})"
                            )
                            cell.font = Font(bold=True)
                            cell.number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'
                            cell.alignment = Alignment(horizontal="right")
                        ws_caixa.cell(
                            row=total_row,
                            column=7,
                            value=f"=SUBTOTAL(109,G{data_start}:G{data_end})"
                        )
                        ws_caixa.cell(row=total_row, column=7).font = Font(bold=True)
                        ws_caixa.cell(row=total_row, column=7).number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'
                        ws_caixa.cell(row=total_row, column=7).alignment = Alignment(horizontal="right")
                        for col in range(1, 8):
                            ws_caixa.cell(row=total_row, column=col).border = total_border

                # Estoque
                if "Estoque" in sheets and "Estoque" in wb.sheetnames:
                    ws_estoque = wb["Estoque"]
                    aplicar_estilo_base(ws_estoque, "Estoque", 5)
                    ws_estoque.column_dimensions["A"].width = 26
                    ws_estoque.column_dimensions["B"].width = 16
                    ws_estoque.column_dimensions["C"].width = 16
                    ws_estoque.column_dimensions["D"].width = 16
                    ws_estoque.column_dimensions["E"].width = 16

                    data_start = header_row + 1
                    for row in ws_estoque.iter_rows(min_row=data_start, max_col=5):
                        row[1].number_format = '0.000 "kg"'
                        row[1].alignment = Alignment(horizontal="right")
                        for idx in range(2, 5):
                            row[idx].number_format = 'R$ #,##0.00;[Red]-R$ #,##0.00'
                            row[idx].alignment = Alignment(horizontal="right")

                    aplicar_listras(ws_estoque, 5, data_start)
                    adicionar_total_mov(
                        ws_estoque,
                        len(df_estoque),
                        col_label=1,
                        sum_cols=[
                            (2, '0.000 "kg"'),
                            (3, 'R$ #,##0.00;[Red]-R$ #,##0.00'),
                            (4, 'R$ #,##0.00;[Red]-R$ #,##0.00'),
                            (5, 'R$ #,##0.00;[Red]-R$ #,##0.00'),
                        ],
                    )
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
            f"Relatório criado com sucesso:\n{nome_arquivo}"
        )
