# -*- coding: utf-8 -*-
from PySide6.QtWidgets import QWidget, QVBoxLayout, QTextEdit


class HelpWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Magno - Ajuda")
        self.resize(720, 520)

        main = QVBoxLayout()

        texto = QTextEdit()
        texto.setReadOnly(True)
        texto.setHtml(
            """
            <h2>Ajuda rápida</h2>
            <p>Este sistema foi feito para registrar compras, vendas, estoque e caixa.</p>

            <h3>O que cada tela faz</h3>
            <ul>
              <li><b>Tela principal:</b> é o menu. Você abre todas as outras telas por aqui.</li>
              <li><b>Produtos:</b> cadastra e edita materiais (preço de compra, venda, estoque).</li>
              <li><b>Compra:</b> registra o material comprado e aumenta o estoque.</li>
              <li><b>Venda:</b> registra o material vendido e baixa o estoque.</li>
              <li><b>Caixa:</b> mostra o dinheiro do dia (vendas, compras e extras) e gera relatório.</li>
              <li><b>Estoque:</b> mostra o resumo por produto (kg, valores e lucro).</li>
              <li><b>Movimentações:</b> histórico de compra/venda por produto e período.</li>
              <li><b>Relatórios:</b> gera planilhas do mês/dia/período.</li>
              <li><b>Backup:</b> salva uma cópia do banco de dados.</li>
              <li><b>Restaurar backup:</b> volta o sistema para uma cópia antiga.</li>
            </ul>

            <h3>Backup (onde fica)</h3>
            <p>Os backups ficam em:<br>
            <code>C:\\Users\\&lt;usuario&gt;\\AppData\\Local\\Magno\\Backups\\</code></p>

            <h3>Atalhos principais</h3>
            <ul>
              <li><b>Tela principal:</b> Ctrl+1 Produtos, Ctrl+2 Compra, Ctrl+3 Venda, Ctrl+4 Caixa,
                  Ctrl+5 Estoque, Ctrl+6 Movimentações, Ctrl+7 Relatórios, Ctrl+B Backup,
                  Ctrl+Shift+B Restaurar backup, Ctrl+H Ajuda</li>
              <li><b>Produtos:</b> Ctrl+N Novo, Ctrl+E Editar, Ctrl+D Ativar/Desativar,
                  Ctrl+R Atualizar, Ctrl+F Buscar</li>
              <li><b>Compra:</b> Ctrl+N Adicionar item, Delete Remover item, Ctrl+Enter Finalizar</li>
              <li><b>Venda:</b> Ctrl+N Adicionar item, Delete Remover item, Ctrl+Enter Finalizar</li>
              <li><b>Caixa:</b> Ctrl+N Adicionar lançamento, Delete Remover, Ctrl+R Atualizar</li>
              <li><b>Estoque:</b> Ctrl+E Editar produto</li>
              <li><b>Movimentações:</b> Ctrl+R Atualizar</li>
              <li><b>Relatórios:</b> sem atalho específico</li>
            </ul>
            <p>Dica: passe o mouse nos botões para ver o atalho.</p>
            """
        )

        main.addWidget(texto)
        self.setLayout(main)
