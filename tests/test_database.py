import sqlite3

import pytest

import database


def setup_db(tmp_path):
    database.DB_PATH = tmp_path / "test.db"
    database.create_tables()
    return database.DB_PATH


def test_criar_produto_usa_centavos(tmp_path):
    setup_db(tmp_path)
    database.criar_produto("Produto", 10.30, 12.50, 5.0, 1.5)

    conn = sqlite3.connect(database.DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT preco_compra_kg_centavos, preco_venda_kg_centavos, estoque_kg, min_estoque_kg
        FROM produtos
        WHERE nome=?
    """, ("Produto",))
    row = cur.fetchone()
    conn.close()

    assert row[0] == 1030
    assert row[1] == 1250
    assert row[2] == pytest.approx(5.0)
    assert row[3] == pytest.approx(1.5)
    produtos = database.listar_produtos()
    assert produtos[0]["preco_compra_kg"] == pytest.approx(10.30)
    assert produtos[0]["preco_venda_kg"] == pytest.approx(12.50)
    assert produtos[0]["estoque_kg"] == pytest.approx(5.0)
    assert produtos[0]["min_estoque_kg"] == pytest.approx(1.5)


def test_criar_venda_total_centavos(tmp_path):
    setup_db(tmp_path)
    database.criar_produto("Produto", 10.30, 12.50, 5.0)
    produto_id = database.listar_produtos_ativos()[0]["id"]

    itens = [{
        "produto_id": produto_id,
        "produto_nome": "Produto",
        "kg": 2.5,
        "preco_kg_centavos": 1030,
        "total_item_centavos": 2575,
    }]
    venda_id = database.criar_venda("2026-01-06 10:00:00", itens)

    conn = sqlite3.connect(database.DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT total_centavos FROM vendas WHERE id=?", (venda_id,))
    assert cur.fetchone()[0] == 2575
    cur.execute("""
        SELECT preco_kg_centavos, total_item_centavos
        FROM venda_itens
        WHERE venda_id=?
    """, (venda_id,))
    assert cur.fetchone() == (1030, 2575)
    cur.execute("SELECT estoque_kg FROM produtos WHERE id=?", (produto_id,))
    assert cur.fetchone()[0] == pytest.approx(2.5)
    conn.close()


def test_buscar_vendas_dia(tmp_path):
    setup_db(tmp_path)
    database.criar_produto("Produto", 10.00, 12.00, 2.0)
    produto_id = database.listar_produtos_ativos()[0]["id"]

    itens = [{
        "produto_id": produto_id,
        "produto_nome": "Produto",
        "kg": 1,
        "preco_kg_centavos": 1000,
        "total_item_centavos": 1000,
    }]
    database.criar_venda("2026-01-06 10:00:00", itens)
    database.criar_venda("2026-01-07 10:00:00", itens)

    rows = database.buscar_vendas_dia("2026-01-06")
    assert len(rows) == 1
    assert rows[0][0].startswith("2026-01-06")
    assert rows[0][3] == pytest.approx(10.00)
    assert rows[0][4] == pytest.approx(10.00)


def test_totais_caixa_dia(tmp_path):
    setup_db(tmp_path)
    database.criar_produto("Produto", 10.00, 12.00, 0.0)
    produto_id = database.listar_produtos_ativos()[0]["id"]

    itens_venda = [{
        "produto_id": produto_id,
        "produto_nome": "Produto",
        "kg": 1,
        "preco_kg_centavos": 1000,
        "total_item_centavos": 1000,
    }]
    itens_compra = [{
        "produto_id": produto_id,
        "produto_nome": "Produto",
        "kg": 1,
        "preco_kg_centavos": 500,
        "total_item_centavos": 500,
    }]

    database.criar_venda("2026-01-06 10:00:00", itens_venda)
    database.criar_compra("2026-01-06 11:00:00", itens_compra)
    database.salvar_saldo_inicial_caixa("2026-01-06", 2000)
    database.criar_lancamento_caixa("2026-01-06 12:00:00", "entrada", "Extra", 300)
    database.criar_lancamento_caixa("2026-01-06 13:00:00", "saida", "Despesa", 200)

    totais = database.obter_totais_caixa_dia("2026-01-06")
    assert totais["saldo_inicial_centavos"] == 2000
    assert totais["total_vendas_centavos"] == 1000
    assert totais["total_compras_centavos"] == 500
    assert totais["entradas_centavos"] == 300
    assert totais["saidas_centavos"] == 200
    assert totais["saldo_final_centavos"] == 2600
