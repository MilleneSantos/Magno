# -*- coding: utf-8 -*-
import sqlite3
import sys
import os
import shutil
from typing import Optional
from datetime import datetime, timedelta
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP

def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


def get_data_dir() -> Path:
    base_dir = os.getenv("LOCALAPPDATA")
    if base_dir:
        data_dir = Path(base_dir) / "Magno"
    else:
        data_dir = Path.home() / "AppData" / "Local" / "Magno"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_db_path() -> Path:
    data_dir = get_data_dir()
    new_path = data_dir / "magno.db"
    old_path = get_app_dir() / "magno.db"
    if not new_path.exists():
        candidates = [
            old_path,
            Path.cwd() / "magno.db",
            get_app_dir().parent / "magno.db",
        ]
        for candidate in candidates:
            if candidate.exists():
                shutil.copy2(candidate, new_path)
                break
    return new_path


DB_PATH = get_db_path()


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def money_to_cents(value: float) -> int:
    quantized = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(quantized * 100)


def cents_to_money(centavos: int) -> float:
    return float(Decimal(centavos) / Decimal(100))


def format_brl(centavos: int, with_symbol: bool = False) -> str:
    value = cents_to_money(int(centavos))
    formatted = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}" if with_symbol else formatted


def calc_total_centavos(kg: float, preco_kg_centavos: int) -> int:
    total = Decimal(str(kg)) * Decimal(int(preco_kg_centavos))
    return int(total.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _table_exists(cursor, table: str) -> bool:
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,)
    )
    return cursor.fetchone() is not None


def _table_columns(cursor, table: str) -> set[str]:
    cursor.execute(f"PRAGMA table_info({table})")
    return {row["name"] for row in cursor.fetchall()}


def _create_schema(cursor):
    # =========================
    # PRODUTOS
    # =========================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            preco_compra_kg_centavos INTEGER NOT NULL,
            preco_venda_kg_centavos INTEGER NOT NULL,
            estoque_kg REAL NOT NULL DEFAULT 0,
            min_estoque_kg REAL NOT NULL DEFAULT 0,
            ativo INTEGER DEFAULT 1,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # =========================
    # VENDAS (cabeçalho)
    # =========================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vendas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_hora TEXT NOT NULL,
            total_centavos INTEGER NOT NULL,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # =========================
    # VENDA_ITENS
    # =========================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS venda_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            venda_id INTEGER NOT NULL,
            produto_id INTEGER NOT NULL,
            produto_nome TEXT NOT NULL,
            kg REAL NOT NULL,
            preco_kg_centavos INTEGER NOT NULL,
            total_item_centavos INTEGER NOT NULL,
            FOREIGN KEY (venda_id) REFERENCES vendas(id)
        )
    """)

    # =========================
    # COMPRAS (cabeçalho)
    # =========================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS compras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_hora TEXT NOT NULL,
            total_centavos INTEGER NOT NULL,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # =========================
    # COMPRA_ITENS
    # =========================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS compra_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            compra_id INTEGER NOT NULL,
            produto_id INTEGER NOT NULL,
            produto_nome TEXT NOT NULL,
            kg REAL NOT NULL,
            preco_kg_centavos INTEGER NOT NULL,
            total_item_centavos INTEGER NOT NULL,
            FOREIGN KEY (compra_id) REFERENCES compras(id)
        )
    """)

    # =========================
    # ESTOQUE (ajustes)
    # =========================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS estoque_ajustes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_hora TEXT NOT NULL,
            produto_id INTEGER NOT NULL,
            produto_nome TEXT NOT NULL,
            tipo TEXT NOT NULL,
            kg_delta REAL NOT NULL,
            estoque_antes REAL NOT NULL,
            estoque_depois REAL NOT NULL,
            motivo TEXT,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (produto_id) REFERENCES produtos(id)
        )
    """)

    # =========================
    # CAIXA (lancamentos extras)
    # =========================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS caixa_lancamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_hora TEXT NOT NULL,
            tipo TEXT NOT NULL,
            descricao TEXT NOT NULL,
            valor_centavos INTEGER NOT NULL,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # =========================
    # CAIXA (fechamentos)
    # =========================
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS caixa_fechamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL UNIQUE,
            saldo_inicial_centavos INTEGER NOT NULL,
            saldo_final_centavos INTEGER,
            fechado_em DATETIME
        )
    """)


def _create_indexes(cursor):
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_vendas_data
        ON vendas(substr(data_hora, 1, 10))
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_compras_data
        ON compras(substr(data_hora, 1, 10))
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_caixa_lancamentos_data
        ON caixa_lancamentos(substr(data_hora, 1, 10))
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_estoque_ajustes_data
        ON estoque_ajustes(substr(data_hora, 1, 10))
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_venda_itens_produto
        ON venda_itens(produto_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_venda_itens_venda
        ON venda_itens(venda_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_compra_itens_produto
        ON compra_itens(produto_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_compra_itens_compra
        ON compra_itens(compra_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_estoque_ajustes_produto
        ON estoque_ajustes(produto_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_caixa_fechamentos_data
        ON caixa_fechamentos(data)
    """)


def _recalcular_estoque(cursor):
    if not _table_exists(cursor, "compra_itens") or not _table_exists(cursor, "venda_itens"):
        return
    cursor.execute("""
        UPDATE produtos
        SET estoque_kg = COALESCE((
            SELECT SUM(kg)
            FROM compra_itens
            WHERE compra_itens.produto_id = produtos.id
        ), 0) - COALESCE((
            SELECT SUM(kg)
            FROM venda_itens
            WHERE venda_itens.produto_id = produtos.id
        ), 0)
    """)
    if _table_exists(cursor, "estoque_ajustes"):
        cursor.execute("""
            UPDATE produtos
            SET estoque_kg = estoque_kg + COALESCE((
                SELECT SUM(kg_delta)
                FROM estoque_ajustes
                WHERE estoque_ajustes.produto_id = produtos.id
            ), 0)
        """)


def _ensure_produtos_schema(conn, cursor, cols: set[str]):
    recalcular_estoque = False
    if "preco_compra_kg_centavos" not in cols:
        cursor.execute("ALTER TABLE produtos ADD COLUMN preco_compra_kg_centavos INTEGER")
        if "preco_kg_centavos" in cols:
            cursor.execute("""
                UPDATE produtos
                SET preco_compra_kg_centavos = preco_kg_centavos
                WHERE preco_compra_kg_centavos IS NULL
            """)
        else:
            cursor.execute("""
                UPDATE produtos
                SET preco_compra_kg_centavos = 0
                WHERE preco_compra_kg_centavos IS NULL
            """)

    if "preco_venda_kg_centavos" not in cols:
        cursor.execute("ALTER TABLE produtos ADD COLUMN preco_venda_kg_centavos INTEGER")
        if "preco_kg_centavos" in cols:
            cursor.execute("""
                UPDATE produtos
                SET preco_venda_kg_centavos = preco_kg_centavos
                WHERE preco_venda_kg_centavos IS NULL
            """)
        else:
            cursor.execute("""
                UPDATE produtos
                SET preco_venda_kg_centavos = 0
                WHERE preco_venda_kg_centavos IS NULL
            """)

    if "estoque_kg" not in cols:
        cursor.execute("ALTER TABLE produtos ADD COLUMN estoque_kg REAL NOT NULL DEFAULT 0")
        recalcular_estoque = True
    if "min_estoque_kg" not in cols:
        cursor.execute("ALTER TABLE produtos ADD COLUMN min_estoque_kg REAL NOT NULL DEFAULT 0")
        cursor.execute("""
            UPDATE produtos
            SET min_estoque_kg = 0
            WHERE min_estoque_kg IS NULL
        """)

    if recalcular_estoque:
        _recalcular_estoque(cursor)


def _migrate_legacy_schema(conn, cursor):
    conn.execute("PRAGMA foreign_keys = OFF")
    cursor.execute("BEGIN")
    try:
        if _table_exists(cursor, "produtos"):
            cursor.execute("ALTER TABLE produtos RENAME TO produtos_old")
        if _table_exists(cursor, "vendas"):
            cursor.execute("ALTER TABLE vendas RENAME TO vendas_old")
        if _table_exists(cursor, "venda_itens"):
            cursor.execute("ALTER TABLE venda_itens RENAME TO venda_itens_old")
        if _table_exists(cursor, "compras"):
            cursor.execute("ALTER TABLE compras RENAME TO compras_old")
        if _table_exists(cursor, "compra_itens"):
            cursor.execute("ALTER TABLE compra_itens RENAME TO compra_itens_old")

        _create_schema(cursor)

        if _table_exists(cursor, "produtos_old"):
            cursor.execute("""
                INSERT INTO produtos (
                    id, nome, preco_compra_kg_centavos, preco_venda_kg_centavos,
                    estoque_kg, min_estoque_kg, ativo, criado_em
                )
                SELECT id,
                       nome,
                       CAST(ROUND(preco_kg * 100) AS INTEGER),
                       CAST(ROUND(preco_kg * 100) AS INTEGER),
                       0,
                       0,
                       ativo,
                       criado_em
                FROM produtos_old
            """)
        if _table_exists(cursor, "vendas_old"):
            cursor.execute("""
                INSERT INTO vendas (id, data_hora, total_centavos, criado_em)
                SELECT id,
                       data_hora,
                       CAST(ROUND(total * 100) AS INTEGER),
                       criado_em
                FROM vendas_old
            """)
        if _table_exists(cursor, "venda_itens_old"):
            cursor.execute("""
                INSERT INTO venda_itens (
                    id, venda_id, produto_id, produto_nome, kg,
                    preco_kg_centavos, total_item_centavos
                )
                SELECT id,
                       venda_id,
                       produto_id,
                       produto_nome,
                       kg,
                       CAST(ROUND(preco_kg * 100) AS INTEGER),
                       CAST(ROUND(total_item * 100) AS INTEGER)
                FROM venda_itens_old
            """)
        if _table_exists(cursor, "compras_old"):
            cursor.execute("""
                INSERT INTO compras (id, data_hora, total_centavos, criado_em)
                SELECT id,
                       data_hora,
                       CAST(ROUND(total * 100) AS INTEGER),
                       criado_em
                FROM compras_old
            """)
        if _table_exists(cursor, "compra_itens_old"):
            cursor.execute("""
                INSERT INTO compra_itens (
                    id, compra_id, produto_id, produto_nome, kg,
                    preco_kg_centavos, total_item_centavos
                )
                SELECT id,
                       compra_id,
                       produto_id,
                       produto_nome,
                       kg,
                       CAST(ROUND(preco_kg * 100) AS INTEGER),
                       CAST(ROUND(total_item * 100) AS INTEGER)
                FROM compra_itens_old
            """)

        cursor.execute("DROP TABLE IF EXISTS produtos_old")
        cursor.execute("DROP TABLE IF EXISTS vendas_old")
        cursor.execute("DROP TABLE IF EXISTS venda_itens_old")
        cursor.execute("DROP TABLE IF EXISTS compras_old")
        cursor.execute("DROP TABLE IF EXISTS compra_itens_old")
        _recalcular_estoque(cursor)
        cursor.execute("COMMIT")
    except Exception:
        cursor.execute("ROLLBACK")
        raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def create_tables():
    conn = get_connection()
    cursor = conn.cursor()

    if _table_exists(cursor, "produtos"):
        cols = _table_columns(cursor, "produtos")
        if "preco_kg" in cols and "preco_kg_centavos" not in cols:
            _migrate_legacy_schema(conn, cursor)
        else:
            _ensure_produtos_schema(conn, cursor, cols)

    _create_schema(cursor)
    _create_indexes(cursor)

    conn.commit()
    conn.close()


def limpar_dados_antigos(dias: int = 90):
    cutoff = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d")
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        DELETE FROM venda_itens
        WHERE venda_id IN (
            SELECT id FROM vendas WHERE substr(data_hora, 1, 10) < ?
        )
    """, (cutoff,))
    cur.execute("DELETE FROM vendas WHERE substr(data_hora, 1, 10) < ?", (cutoff,))

    cur.execute("""
        DELETE FROM compra_itens
        WHERE compra_id IN (
            SELECT id FROM compras WHERE substr(data_hora, 1, 10) < ?
        )
    """, (cutoff,))
    cur.execute("DELETE FROM compras WHERE substr(data_hora, 1, 10) < ?", (cutoff,))

    cur.execute("DELETE FROM caixa_lancamentos WHERE substr(data_hora, 1, 10) < ?", (cutoff,))
    cur.execute("DELETE FROM caixa_fechamentos WHERE data < ?", (cutoff,))
    cur.execute("DELETE FROM estoque_ajustes WHERE substr(data_hora, 1, 10) < ?", (cutoff,))

    conn.commit()
    conn.close()


def backup_database(dest_dir: Optional[Path] = None) -> Path:
    base_dir = dest_dir if dest_dir is not None else get_data_dir() / "Backups"
    base_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d")
    backup_path = base_dir / f"backup_{timestamp}.db"
    shutil.copy2(DB_PATH, backup_path)
    return backup_path


def backup_database_if_needed(dest_dir: Optional[Path] = None) -> Optional[Path]:
    base_dir = dest_dir if dest_dir is not None else get_data_dir() / "Backups"
    base_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d")
    backup_path = base_dir / f"backup_{timestamp}.db"
    if backup_path.exists():
        return None
    shutil.copy2(DB_PATH, backup_path)
    return backup_path


def restore_database(backup_path: Path, backup_current: bool = True) -> Optional[Path]:
    if not backup_path.exists():
        raise FileNotFoundError("Backup não encontrado.")
    backup_before = None
    if backup_current:
        base_dir = get_data_dir() / "Backups"
        base_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        backup_before = base_dir / f"backup_antes_restore_{timestamp}.db"
        shutil.copy2(DB_PATH, backup_before)
    shutil.copy2(backup_path, DB_PATH)
    return backup_before


# =========================
# PRODUTOS (CRUD)
# =========================

def listar_produtos(incluir_inativos: bool = True):
    conn = get_connection()
    cur = conn.cursor()

    if incluir_inativos:
        cur.execute("""
            SELECT id, nome, preco_compra_kg_centavos, preco_venda_kg_centavos,
                   estoque_kg, min_estoque_kg, ativo
            FROM produtos
            ORDER BY nome
        """)
    else:
        cur.execute("""
            SELECT id, nome, preco_compra_kg_centavos, preco_venda_kg_centavos,
                   estoque_kg, min_estoque_kg, ativo
            FROM produtos
            WHERE ativo=1
            ORDER BY nome
        """)

    rows = []
    for row in cur.fetchall():
        rows.append({
            "id": row["id"],
            "nome": row["nome"],
            "preco_compra_kg": cents_to_money(row["preco_compra_kg_centavos"]),
            "preco_venda_kg": cents_to_money(row["preco_venda_kg_centavos"]),
            "estoque_kg": float(row["estoque_kg"] or 0),
            "min_estoque_kg": float(row["min_estoque_kg"] or 0),
            "ativo": row["ativo"],
        })
    conn.close()
    return rows


def listar_produtos_ativos():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, nome, preco_compra_kg_centavos, preco_venda_kg_centavos, estoque_kg, min_estoque_kg
        FROM produtos
        WHERE ativo=1
        ORDER BY nome
    """)
    rows = []
    for row in cur.fetchall():
        rows.append({
            "id": row["id"],
            "nome": row["nome"],
            "preco_compra_kg": cents_to_money(row["preco_compra_kg_centavos"]),
            "preco_venda_kg": cents_to_money(row["preco_venda_kg_centavos"]),
            "preco_compra_kg_centavos": row["preco_compra_kg_centavos"],
            "preco_venda_kg_centavos": row["preco_venda_kg_centavos"],
            "estoque_kg": float(row["estoque_kg"] or 0),
            "min_estoque_kg": float(row["min_estoque_kg"] or 0),
        })
    conn.close()
    return rows


def criar_produto(
    nome: str,
    preco_compra_kg: float,
    preco_venda_kg: float,
    estoque_kg: float = 0.0,
    min_estoque_kg: float = 0.0,
):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO produtos (
            nome, preco_compra_kg_centavos, preco_venda_kg_centavos, estoque_kg,
            min_estoque_kg, ativo
        ) VALUES (?, ?, ?, ?, ?, 1)
        """,
        (
            nome.strip(),
            money_to_cents(preco_compra_kg),
            money_to_cents(preco_venda_kg),
            float(estoque_kg),
            float(min_estoque_kg),
        )
    )
    conn.commit()
    conn.close()


def arquivar_dados_antigos(dias: int = 180):
    cutoff = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d")
    archive_path = get_data_dir() / "magno_archive.db"

    conn = get_connection()
    cur = conn.cursor()
    arch_conn = sqlite3.connect(archive_path)
    arch_conn.row_factory = sqlite3.Row
    arch_conn.execute("PRAGMA foreign_keys = ON")
    arch_cur = arch_conn.cursor()

    _create_schema(arch_cur)
    _create_indexes(arch_cur)
    arch_conn.commit()

    def insert_many(query: str, rows: list[tuple]):
        if rows:
            arch_cur.executemany(query, rows)

    try:
        # Vendas
        cur.execute("SELECT id FROM vendas WHERE substr(data_hora, 1, 10) < ?", (cutoff,))
        vendas_ids = [row["id"] for row in cur.fetchall()]
        if vendas_ids:
            placeholders = ",".join("?" * len(vendas_ids))
            cur.execute(
                f"""
                SELECT id, data_hora, total_centavos, criado_em
                FROM vendas
                WHERE id IN ({placeholders})
                """,
                vendas_ids,
            )
            insert_many(
                "INSERT OR IGNORE INTO vendas (id, data_hora, total_centavos, criado_em) VALUES (?, ?, ?, ?)",
                [tuple(row) for row in cur.fetchall()],
            )

            cur.execute(
                f"""
                SELECT id, venda_id, produto_id, produto_nome, kg,
                       preco_kg_centavos, total_item_centavos
                FROM venda_itens
                WHERE venda_id IN ({placeholders})
                """,
                vendas_ids,
            )
            insert_many(
                """
                INSERT OR IGNORE INTO venda_itens (
                    id, venda_id, produto_id, produto_nome, kg,
                    preco_kg_centavos, total_item_centavos
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [tuple(row) for row in cur.fetchall()],
            )

            cur.execute(f"DELETE FROM venda_itens WHERE venda_id IN ({placeholders})", vendas_ids)
            cur.execute(f"DELETE FROM vendas WHERE id IN ({placeholders})", vendas_ids)

        # Compras
        cur.execute("SELECT id FROM compras WHERE substr(data_hora, 1, 10) < ?", (cutoff,))
        compras_ids = [row["id"] for row in cur.fetchall()]
        if compras_ids:
            placeholders = ",".join("?" * len(compras_ids))
            cur.execute(
                f"""
                SELECT id, data_hora, total_centavos, criado_em
                FROM compras
                WHERE id IN ({placeholders})
                """,
                compras_ids,
            )
            insert_many(
                "INSERT OR IGNORE INTO compras (id, data_hora, total_centavos, criado_em) VALUES (?, ?, ?, ?)",
                [tuple(row) for row in cur.fetchall()],
            )

            cur.execute(
                f"""
                SELECT id, compra_id, produto_id, produto_nome, kg,
                       preco_kg_centavos, total_item_centavos
                FROM compra_itens
                WHERE compra_id IN ({placeholders})
                """,
                compras_ids,
            )
            insert_many(
                """
                INSERT OR IGNORE INTO compra_itens (
                    id, compra_id, produto_id, produto_nome, kg,
                    preco_kg_centavos, total_item_centavos
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [tuple(row) for row in cur.fetchall()],
            )

            cur.execute(f"DELETE FROM compra_itens WHERE compra_id IN ({placeholders})", compras_ids)
            cur.execute(f"DELETE FROM compras WHERE id IN ({placeholders})", compras_ids)

        # Caixa lançamentos
        cur.execute("""
            SELECT id, data_hora, tipo, descricao, valor_centavos, criado_em
            FROM caixa_lancamentos
            WHERE substr(data_hora, 1, 10) < ?
        """, (cutoff,))
        insert_many(
            """
            INSERT OR IGNORE INTO caixa_lancamentos (
                id, data_hora, tipo, descricao, valor_centavos, criado_em
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [tuple(row) for row in cur.fetchall()],
        )
        cur.execute("DELETE FROM caixa_lancamentos WHERE substr(data_hora, 1, 10) < ?", (cutoff,))

        # Caixa fechamentos
        cur.execute("""
            SELECT id, data, saldo_inicial_centavos, saldo_final_centavos, fechado_em
            FROM caixa_fechamentos
            WHERE data < ?
        """, (cutoff,))
        insert_many(
            """
            INSERT OR IGNORE INTO caixa_fechamentos (
                id, data, saldo_inicial_centavos, saldo_final_centavos, fechado_em
            ) VALUES (?, ?, ?, ?, ?)
            """,
            [tuple(row) for row in cur.fetchall()],
        )
        cur.execute("DELETE FROM caixa_fechamentos WHERE data < ?", (cutoff,))

        # Estoque ajustes
        cur.execute("""
            SELECT id, data_hora, produto_id, produto_nome, tipo, kg_delta,
                   estoque_antes, estoque_depois, motivo, criado_em
            FROM estoque_ajustes
            WHERE substr(data_hora, 1, 10) < ?
        """, (cutoff,))
        insert_many(
            """
            INSERT OR IGNORE INTO estoque_ajustes (
                id, data_hora, produto_id, produto_nome, tipo, kg_delta,
                estoque_antes, estoque_depois, motivo, criado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [tuple(row) for row in cur.fetchall()],
        )
        cur.execute("DELETE FROM estoque_ajustes WHERE substr(data_hora, 1, 10) < ?", (cutoff,))

        conn.commit()
        arch_conn.commit()
    except Exception:
        conn.rollback()
        arch_conn.rollback()
        raise
    finally:
        conn.close()
        arch_conn.close()


def atualizar_produto(
    produto_id: int,
    nome: str,
    preco_compra_kg: float,
    preco_venda_kg: float,
    estoque_kg: float,
    min_estoque_kg: float,
):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE produtos
        SET nome=?,
            preco_compra_kg_centavos=?,
            preco_venda_kg_centavos=?,
            estoque_kg=?,
            min_estoque_kg=?
        WHERE id=?
        """,
        (
            nome.strip(),
            money_to_cents(preco_compra_kg),
            money_to_cents(preco_venda_kg),
            float(estoque_kg),
            float(min_estoque_kg),
            int(produto_id),
        )
    )
    conn.commit()
    conn.close()


def set_ativo_produto(produto_id: int, ativo: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE produtos SET ativo=? WHERE id=?", (int(ativo), int(produto_id)))
    conn.commit()
    conn.close()


# =========================
# ESTOQUE (ajustes)
# =========================

def criar_ajuste_estoque(
    data_hora: str,
    produto_id: int,
    tipo: str,
    kg_delta: float,
    motivo: str = "",
):
    if tipo not in ("entrada", "saida", "inventario"):
        raise ValueError("Tipo de ajuste inválido.")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT nome, estoque_kg FROM produtos WHERE id=?", (int(produto_id),))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise ValueError("Produto não encontrado.")

    estoque_antes = float(row["estoque_kg"] or 0)
    estoque_depois = estoque_antes + float(kg_delta)

    cur.execute(
        "UPDATE produtos SET estoque_kg=? WHERE id=?",
        (float(estoque_depois), int(produto_id))
    )
    cur.execute("""
        INSERT INTO estoque_ajustes (
            data_hora, produto_id, produto_nome, tipo, kg_delta,
            estoque_antes, estoque_depois, motivo
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data_hora,
        int(produto_id),
        row["nome"],
        tipo,
        float(kg_delta),
        float(estoque_antes),
        float(estoque_depois),
        motivo.strip() if motivo else None,
    ))
    conn.commit()
    conn.close()


def listar_ajustes_estoque(
    produto_id: Optional[int] = None,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
):
    conn = get_connection()
    cur = conn.cursor()
    query = """
        SELECT id, data_hora, produto_id, produto_nome, tipo,
               kg_delta, estoque_antes, estoque_depois, motivo
        FROM estoque_ajustes
        WHERE 1=1
    """
    params: list = []
    if produto_id is not None:
        query += " AND produto_id=?"
        params.append(int(produto_id))
    if data_inicio and data_fim:
        query += " AND substr(data_hora, 1, 10) BETWEEN ? AND ?"
        params.extend([data_inicio, data_fim])
    query += " ORDER BY data_hora DESC"
    cur.execute(query, params)
    rows = cur.fetchall()
    conn.close()
    return rows


def listar_movimentacoes_estoque(
    produto_id: Optional[int] = None,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
):
    conn = get_connection()
    cur = conn.cursor()
    query = """
        SELECT data_hora,
               produto_id,
               produto_nome,
               tipo,
               kg_delta,
               estoque_antes,
               estoque_depois,
               motivo,
               origem
        FROM (
            SELECT c.data_hora AS data_hora,
                   ci.produto_id AS produto_id,
                   ci.produto_nome AS produto_nome,
                   'compra' AS tipo,
                   ci.kg AS kg_delta,
                   NULL AS estoque_antes,
                   NULL AS estoque_depois,
                   NULL AS motivo,
                   'Compra #' || c.id AS origem
            FROM compra_itens ci
            JOIN compras c ON c.id = ci.compra_id
            UNION ALL
            SELECT v.data_hora AS data_hora,
                   vi.produto_id AS produto_id,
                   vi.produto_nome AS produto_nome,
                   'venda' AS tipo,
                   -vi.kg AS kg_delta,
                   NULL AS estoque_antes,
                   NULL AS estoque_depois,
                   NULL AS motivo,
                   'Venda #' || v.id AS origem
            FROM venda_itens vi
            JOIN vendas v ON v.id = vi.venda_id
            UNION ALL
            SELECT aj.data_hora AS data_hora,
                   aj.produto_id AS produto_id,
                   aj.produto_nome AS produto_nome,
                   aj.tipo AS tipo,
                   aj.kg_delta AS kg_delta,
                   aj.estoque_antes AS estoque_antes,
                   aj.estoque_depois AS estoque_depois,
                   aj.motivo AS motivo,
                   'Ajuste' AS origem
            FROM estoque_ajustes aj
        ) mov
        WHERE 1=1
    """
    params: list = []
    if produto_id is not None:
        query += " AND produto_id=?"
        params.append(int(produto_id))
    if data_inicio and data_fim:
        query += " AND substr(data_hora, 1, 10) BETWEEN ? AND ?"
        params.extend([data_inicio, data_fim])
    query += " ORDER BY data_hora DESC"
    cur.execute(query, params)
    rows = []
    for row in cur.fetchall():
        rows.append({
            "data_hora": row["data_hora"],
            "produto_id": row["produto_id"],
            "produto_nome": row["produto_nome"],
            "tipo": row["tipo"],
            "kg_delta": float(row["kg_delta"] or 0),
            "estoque_antes": None if row["estoque_antes"] is None else float(row["estoque_antes"]),
            "estoque_depois": None if row["estoque_depois"] is None else float(row["estoque_depois"]),
            "motivo": row["motivo"],
            "origem": row["origem"],
        })
    conn.close()
    return rows


def buscar_totais_financeiros_produtos():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT produto_id, COALESCE(SUM(total_item_centavos), 0) AS total_centavos
        FROM venda_itens
        GROUP BY produto_id
    """)
    vendas = {row["produto_id"]: int(row["total_centavos"]) for row in cur.fetchall()}

    cur.execute("""
        SELECT produto_id, COALESCE(SUM(total_item_centavos), 0) AS total_centavos
        FROM compra_itens
        GROUP BY produto_id
    """)
    compras = {row["produto_id"]: int(row["total_centavos"]) for row in cur.fetchall()}

    conn.close()
    return {"vendas": vendas, "compras": compras}


# =========================
# VENDAS
# =========================

def criar_venda(data_hora: str, itens: list[dict]):
    """
    itens = [
      {"produto_id": 1, "produto_nome": "Lata", "kg": 2.5,
       "preco_kg_centavos": 1030, "total_item_centavos": 2575},
      # ou usando preco_kg e total_item em reais (float)
      ...
    ]
    """
    if not itens:
        raise ValueError("A venda precisa ter pelo menos 1 item.")

    total_centavos = 0

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "INSERT INTO vendas (data_hora, total_centavos) VALUES (?, ?)",
        (data_hora, 0)
    )
    venda_id = cur.lastrowid

    for i in itens:
        kg = float(i["kg"])
        preco_kg_centavos = i.get("preco_kg_centavos")
        if preco_kg_centavos is None:
            preco_kg_centavos = money_to_cents(float(i["preco_kg"]))

        total_item_centavos = i.get("total_item_centavos")
        if total_item_centavos is None:
            total_item_centavos = calc_total_centavos(kg, int(preco_kg_centavos))

        total_centavos += int(total_item_centavos)

        cur.execute("""
            INSERT INTO venda_itens (
                venda_id, produto_id, produto_nome, kg,
                preco_kg_centavos, total_item_centavos
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            int(venda_id),
            int(i["produto_id"]),
            str(i["produto_nome"]),
            kg,
            int(preco_kg_centavos),
            int(total_item_centavos)
        ))
        cur.execute(
            "UPDATE produtos SET preco_venda_kg_centavos=? WHERE id=?",
            (int(preco_kg_centavos), int(i["produto_id"]))
        )
        cur.execute(
            "UPDATE produtos SET estoque_kg = COALESCE(estoque_kg, 0) - ? WHERE id=?",
            (kg, int(i["produto_id"]))
        )

    cur.execute(
        "UPDATE vendas SET total_centavos=? WHERE id=?",
        (int(total_centavos), int(venda_id))
    )
    conn.commit()
    conn.close()
    return venda_id


# =========================
# COMPRAS
# =========================

def criar_compra(data_hora: str, itens: list[dict]):
    """
    itens = [
      {"produto_id": 1, "produto_nome": "Lata", "kg": 2.5,
       "preco_kg_centavos": 1030, "total_item_centavos": 2575},
      # ou usando preco_kg e total_item em reais (float)
      ...
    ]
    """
    if not itens:
        raise ValueError("A compra precisa ter pelo menos 1 item.")

    total_centavos = 0

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        "INSERT INTO compras (data_hora, total_centavos) VALUES (?, ?)",
        (data_hora, 0)
    )
    compra_id = cur.lastrowid

    for i in itens:
        kg = float(i["kg"])
        preco_kg_centavos = i.get("preco_kg_centavos")
        if preco_kg_centavos is None:
            preco_kg_centavos = money_to_cents(float(i["preco_kg"]))

        total_item_centavos = i.get("total_item_centavos")
        if total_item_centavos is None:
            total_item_centavos = calc_total_centavos(kg, int(preco_kg_centavos))

        total_centavos += int(total_item_centavos)

        cur.execute("""
            INSERT INTO compra_itens (
                compra_id, produto_id, produto_nome, kg,
                preco_kg_centavos, total_item_centavos
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            int(compra_id),
            int(i["produto_id"]),
            str(i["produto_nome"]),
            kg,
            int(preco_kg_centavos),
            int(total_item_centavos)
        ))
        cur.execute(
            "UPDATE produtos SET preco_compra_kg_centavos=? WHERE id=?",
            (int(preco_kg_centavos), int(i["produto_id"]))
        )
        cur.execute(
            "UPDATE produtos SET estoque_kg = COALESCE(estoque_kg, 0) + ? WHERE id=?",
            (kg, int(i["produto_id"]))
        )

    cur.execute(
        "UPDATE compras SET total_centavos=? WHERE id=?",
        (int(total_centavos), int(compra_id))
    )
    conn.commit()
    conn.close()
    return compra_id

def buscar_vendas_mes(ano: int, mes: int, produto_id: Optional[int] = None):
    conn = get_connection()
    cur = conn.cursor()

    query = """
        SELECT v.data_hora,
               i.produto_nome,
               i.kg,
               i.preco_kg_centavos,
               i.total_item_centavos
        FROM vendas v
        JOIN venda_itens i ON i.venda_id = v.id
        WHERE strftime('%Y', v.data_hora) = ?
          AND strftime('%m', v.data_hora) = ?
    """
    params = [str(ano), f"{mes:02d}"]
    if produto_id is not None:
        query += " AND i.produto_id = ?"
        params.append(int(produto_id))
    query += " ORDER BY v.data_hora"
    cur.execute(query, params)

    rows = []
    for row in cur.fetchall():
        rows.append((
            row["data_hora"],
            row["produto_nome"],
            row["kg"],
            cents_to_money(row["preco_kg_centavos"]),
            cents_to_money(row["total_item_centavos"]),
        ))
    conn.close()
    return rows


def buscar_vendas_dia(data: str, produto_id: Optional[int] = None):
    conn = get_connection()
    cur = conn.cursor()

    query = """
        SELECT v.data_hora,
               i.produto_nome,
               i.kg,
               i.preco_kg_centavos,
               i.total_item_centavos
        FROM vendas v
        JOIN venda_itens i ON i.venda_id = v.id
        WHERE substr(v.data_hora, 1, 10) = ?
    """
    params = [data]
    if produto_id is not None:
        query += " AND i.produto_id = ?"
        params.append(int(produto_id))
    query += " ORDER BY v.data_hora"
    cur.execute(query, params)

    rows = []
    for row in cur.fetchall():
        rows.append((
            row["data_hora"],
            row["produto_nome"],
            row["kg"],
            cents_to_money(row["preco_kg_centavos"]),
            cents_to_money(row["total_item_centavos"]),
        ))
    conn.close()
    return rows


def buscar_itens_vendas_dia(data: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT v.data_hora,
               v.id AS venda_id,
               i.produto_nome,
               i.kg,
               i.preco_kg_centavos,
               i.total_item_centavos
        FROM vendas v
        JOIN venda_itens i ON i.venda_id = v.id
        WHERE substr(v.data_hora, 1, 10) = ?
        ORDER BY v.data_hora
    """, (data,))
    rows = []
    for row in cur.fetchall():
        rows.append((
            row["data_hora"],
            row["venda_id"],
            row["produto_nome"],
            row["kg"],
            cents_to_money(row["preco_kg_centavos"]),
            cents_to_money(row["total_item_centavos"]),
        ))
    conn.close()
    return rows


def buscar_itens_compras_dia(data: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.data_hora,
               c.id AS compra_id,
               i.produto_nome,
               i.kg,
               i.preco_kg_centavos,
               i.total_item_centavos
        FROM compras c
        JOIN compra_itens i ON i.compra_id = c.id
        WHERE substr(c.data_hora, 1, 10) = ?
        ORDER BY c.data_hora
    """, (data,))
    rows = []
    for row in cur.fetchall():
        rows.append((
            row["data_hora"],
            row["compra_id"],
            row["produto_nome"],
            row["kg"],
            cents_to_money(row["preco_kg_centavos"]),
            cents_to_money(row["total_item_centavos"]),
        ))
    conn.close()
    return rows


def listar_vendas_dia(data: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT v.id,
               v.data_hora,
               v.total_centavos,
               GROUP_CONCAT(DISTINCT i.produto_nome) AS produtos
        FROM vendas v
        LEFT JOIN venda_itens i ON i.venda_id = v.id
        WHERE substr(v.data_hora, 1, 10) = ?
        GROUP BY v.id
        ORDER BY v.data_hora
    """, (data,))
    rows = cur.fetchall()
    conn.close()
    return rows


def listar_compras_dia(data: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.id,
               c.data_hora,
               c.total_centavos,
               GROUP_CONCAT(DISTINCT i.produto_nome) AS produtos
        FROM compras c
        LEFT JOIN compra_itens i ON i.compra_id = c.id
        WHERE substr(c.data_hora, 1, 10) = ?
        GROUP BY c.id
        ORDER BY c.data_hora
    """, (data,))
    rows = cur.fetchall()
    conn.close()
    return rows


def buscar_itens_vendas_mes(ano: int, mes: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT v.data_hora,
               v.id AS venda_id,
               i.produto_nome,
               i.kg,
               i.preco_kg_centavos,
               i.total_item_centavos
        FROM vendas v
        JOIN venda_itens i ON i.venda_id = v.id
        WHERE strftime('%Y', v.data_hora) = ?
          AND strftime('%m', v.data_hora) = ?
        ORDER BY v.data_hora
    """, (str(ano), f"{mes:02d}"))
    rows = []
    for row in cur.fetchall():
        rows.append((
            row["data_hora"],
            row["venda_id"],
            row["produto_nome"],
            row["kg"],
            cents_to_money(row["preco_kg_centavos"]),
            cents_to_money(row["total_item_centavos"]),
        ))
    conn.close()
    return rows


def buscar_itens_compras_mes(ano: int, mes: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.data_hora,
               c.id AS compra_id,
               i.produto_nome,
               i.kg,
               i.preco_kg_centavos,
               i.total_item_centavos
        FROM compras c
        JOIN compra_itens i ON i.compra_id = c.id
        WHERE strftime('%Y', c.data_hora) = ?
          AND strftime('%m', c.data_hora) = ?
        ORDER BY c.data_hora
    """, (str(ano), f"{mes:02d}"))
    rows = []
    for row in cur.fetchall():
        rows.append((
            row["data_hora"],
            row["compra_id"],
            row["produto_nome"],
            row["kg"],
            cents_to_money(row["preco_kg_centavos"]),
            cents_to_money(row["total_item_centavos"]),
        ))
    conn.close()
    return rows


def buscar_compras_mes(ano: int, mes: int, produto_id: Optional[int] = None):
    conn = get_connection()
    cur = conn.cursor()

    query = """
        SELECT c.data_hora,
               i.produto_nome,
               i.kg,
               i.preco_kg_centavos,
               i.total_item_centavos
        FROM compras c
        JOIN compra_itens i ON i.compra_id = c.id
        WHERE strftime('%Y', c.data_hora) = ?
          AND strftime('%m', c.data_hora) = ?
    """
    params = [str(ano), f"{mes:02d}"]
    if produto_id is not None:
        query += " AND i.produto_id = ?"
        params.append(int(produto_id))
    query += " ORDER BY c.data_hora"
    cur.execute(query, params)

    rows = []
    for row in cur.fetchall():
        rows.append((
            row["data_hora"],
            row["produto_nome"],
            row["kg"],
            cents_to_money(row["preco_kg_centavos"]),
            cents_to_money(row["total_item_centavos"]),
        ))
    conn.close()
    return rows


def buscar_compras_periodo(data_inicio: str, data_fim: str, produto_id: Optional[int] = None):
    conn = get_connection()
    cur = conn.cursor()

    query = """
        SELECT c.data_hora,
               i.produto_nome,
               i.kg,
               i.preco_kg_centavos,
               i.total_item_centavos
        FROM compras c
        JOIN compra_itens i ON i.compra_id = c.id
        WHERE substr(c.data_hora, 1, 10) BETWEEN ? AND ?
    """
    params = [data_inicio, data_fim]
    if produto_id is not None:
        query += " AND i.produto_id = ?"
        params.append(int(produto_id))
    query += " ORDER BY c.data_hora"
    cur.execute(query, params)

    rows = []
    for row in cur.fetchall():
        rows.append((
            row["data_hora"],
            row["produto_nome"],
            row["kg"],
            cents_to_money(row["preco_kg_centavos"]),
            cents_to_money(row["total_item_centavos"]),
        ))
    conn.close()
    return rows


def buscar_vendas_periodo(data_inicio: str, data_fim: str, produto_id: Optional[int] = None):
    conn = get_connection()
    cur = conn.cursor()

    query = """
        SELECT v.data_hora,
               i.produto_nome,
               i.kg,
               i.preco_kg_centavos,
               i.total_item_centavos
        FROM vendas v
        JOIN venda_itens i ON i.venda_id = v.id
        WHERE substr(v.data_hora, 1, 10) BETWEEN ? AND ?
    """
    params = [data_inicio, data_fim]
    if produto_id is not None:
        query += " AND i.produto_id = ?"
        params.append(int(produto_id))
    query += " ORDER BY v.data_hora"
    cur.execute(query, params)

    rows = []
    for row in cur.fetchall():
        rows.append((
            row["data_hora"],
            row["produto_nome"],
            row["kg"],
            cents_to_money(row["preco_kg_centavos"]),
            cents_to_money(row["total_item_centavos"]),
        ))
    conn.close()
    return rows


def buscar_movimentacao_estoque_mes(ano: int, mes: int, produto_id: Optional[int] = None):
    conn = get_connection()
    cur = conn.cursor()
    ano_str = str(ano)
    mes_str = f"{mes:02d}"

    query = """
        SELECT p.id,
               p.nome,
               p.preco_compra_kg_centavos,
               p.preco_venda_kg_centavos,
               p.estoque_kg,
               COALESCE((
                   SELECT SUM(ci.kg)
                   FROM compra_itens ci
                   JOIN compras c ON c.id = ci.compra_id
                   WHERE ci.produto_id = p.id
                     AND strftime('%Y', c.data_hora) = ?
                     AND strftime('%m', c.data_hora) = ?
               ), 0) AS compras_kg,
               COALESCE((
                   SELECT SUM(vi.kg)
                   FROM venda_itens vi
                   JOIN vendas v ON v.id = vi.venda_id
                   WHERE vi.produto_id = p.id
                     AND strftime('%Y', v.data_hora) = ?
                     AND strftime('%m', v.data_hora) = ?
               ), 0) AS vendas_kg,
               COALESCE((
                   SELECT SUM(aj.kg_delta)
                   FROM estoque_ajustes aj
                   WHERE aj.produto_id = p.id
                     AND strftime('%Y', aj.data_hora) = ?
                     AND strftime('%m', aj.data_hora) = ?
               ), 0) AS ajustes_kg
        FROM produtos p
    """
    params = [ano_str, mes_str, ano_str, mes_str, ano_str, mes_str]
    if produto_id is not None:
        query += " WHERE p.id = ?"
        params.append(int(produto_id))
    query += " ORDER BY p.nome"
    cur.execute(query, params)

    rows = []
    for row in cur.fetchall():
        compras_kg = float(row["compras_kg"] or 0)
        vendas_kg = float(row["vendas_kg"] or 0)
        ajustes_kg = float(row["ajustes_kg"] or 0)
        saldo_periodo = compras_kg - vendas_kg + ajustes_kg
        estoque_kg = float(row["estoque_kg"] or 0)
        rows.append((
            row["nome"],
            compras_kg,
            vendas_kg,
            ajustes_kg,
            saldo_periodo,
            estoque_kg,
            cents_to_money(row["preco_compra_kg_centavos"]),
            cents_to_money(row["preco_venda_kg_centavos"]),
        ))
    conn.close()
    return rows


def buscar_movimentacao_estoque_periodo(
    data_inicio: str,
    data_fim: str,
    produto_id: Optional[int] = None,
):
    conn = get_connection()
    cur = conn.cursor()

    query = """
        SELECT p.id,
               p.nome,
               p.preco_compra_kg_centavos,
               p.preco_venda_kg_centavos,
               p.estoque_kg,
               COALESCE((
                   SELECT SUM(ci.kg)
                   FROM compra_itens ci
                   JOIN compras c ON c.id = ci.compra_id
                   WHERE ci.produto_id = p.id
                     AND substr(c.data_hora, 1, 10) BETWEEN ? AND ?
               ), 0) AS compras_kg,
               COALESCE((
                   SELECT SUM(vi.kg)
                   FROM venda_itens vi
                   JOIN vendas v ON v.id = vi.venda_id
                   WHERE vi.produto_id = p.id
                     AND substr(v.data_hora, 1, 10) BETWEEN ? AND ?
               ), 0) AS vendas_kg,
               COALESCE((
                   SELECT SUM(aj.kg_delta)
                   FROM estoque_ajustes aj
                   WHERE aj.produto_id = p.id
                     AND substr(aj.data_hora, 1, 10) BETWEEN ? AND ?
               ), 0) AS ajustes_kg
        FROM produtos p
    """
    params = [data_inicio, data_fim, data_inicio, data_fim, data_inicio, data_fim]
    if produto_id is not None:
        query += " WHERE p.id = ?"
        params.append(int(produto_id))
    query += " ORDER BY p.nome"
    cur.execute(query, params)

    rows = []
    for row in cur.fetchall():
        compras_kg = float(row["compras_kg"] or 0)
        vendas_kg = float(row["vendas_kg"] or 0)
        ajustes_kg = float(row["ajustes_kg"] or 0)
        saldo_periodo = compras_kg - vendas_kg + ajustes_kg
        estoque_kg = float(row["estoque_kg"] or 0)
        rows.append((
            row["nome"],
            compras_kg,
            vendas_kg,
            ajustes_kg,
            saldo_periodo,
            estoque_kg,
            cents_to_money(row["preco_compra_kg_centavos"]),
            cents_to_money(row["preco_venda_kg_centavos"]),
        ))
    conn.close()
    return rows


# =========================
# CAIXA
# =========================

def criar_lancamento_caixa(data_hora: str, tipo: str, descricao: str, valor_centavos: int):
    if tipo not in ("entrada", "saida"):
        raise ValueError("Tipo de lançamento inválido.")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO caixa_lancamentos (data_hora, tipo, descricao, valor_centavos)
        VALUES (?, ?, ?, ?)
    """, (data_hora, tipo, descricao.strip(), int(valor_centavos)))
    conn.commit()
    conn.close()


def remover_lancamento_caixa(lancamento_id: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM caixa_lancamentos WHERE id=?", (int(lancamento_id),))
    conn.commit()
    conn.close()


def listar_lancamentos_caixa_dia(data: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, data_hora, tipo, descricao, valor_centavos
        FROM caixa_lancamentos
        WHERE substr(data_hora, 1, 10) = ?
        ORDER BY data_hora
    """, (data,))
    rows = cur.fetchall()
    conn.close()
    return rows


def obter_fechamento_caixa(data: str):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT saldo_inicial_centavos, saldo_final_centavos, fechado_em
        FROM caixa_fechamentos
        WHERE data=?
    """, (data,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "saldo_inicial_centavos": row["saldo_inicial_centavos"],
        "saldo_final_centavos": row["saldo_final_centavos"],
        "fechado_em": row["fechado_em"],
    }


def salvar_saldo_inicial_caixa(data: str, saldo_inicial_centavos: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO caixa_fechamentos (data, saldo_inicial_centavos)
        VALUES (?, ?)
        ON CONFLICT(data) DO UPDATE SET
            saldo_inicial_centavos=excluded.saldo_inicial_centavos
    """, (data, int(saldo_inicial_centavos)))
    conn.commit()
    conn.close()


def fechar_caixa(data: str, saldo_inicial_centavos: int, saldo_final_centavos: int):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO caixa_fechamentos (
            data, saldo_inicial_centavos, saldo_final_centavos, fechado_em
        )
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(data) DO UPDATE SET
            saldo_inicial_centavos=excluded.saldo_inicial_centavos,
            saldo_final_centavos=excluded.saldo_final_centavos,
            fechado_em=CURRENT_TIMESTAMP
    """, (data, int(saldo_inicial_centavos), int(saldo_final_centavos)))
    conn.commit()
    conn.close()


def _total_vendas_dia(cur, data: str) -> int:
    cur.execute("""
        SELECT COALESCE(SUM(total_centavos), 0) AS total
        FROM vendas
        WHERE substr(data_hora, 1, 10) = ?
    """, (data,))
    return int(cur.fetchone()["total"])


def _total_compras_dia(cur, data: str) -> int:
    cur.execute("""
        SELECT COALESCE(SUM(total_centavos), 0) AS total
        FROM compras
        WHERE substr(data_hora, 1, 10) = ?
    """, (data,))
    return int(cur.fetchone()["total"])


def _total_lancamentos_dia(cur, data: str, tipo: str) -> int:
    cur.execute("""
        SELECT COALESCE(SUM(valor_centavos), 0) AS total
        FROM caixa_lancamentos
        WHERE substr(data_hora, 1, 10) = ?
          AND tipo = ?
    """, (data, tipo))
    return int(cur.fetchone()["total"])


def obter_totais_caixa_dia(data: str):
    conn = get_connection()
    cur = conn.cursor()

    total_vendas = _total_vendas_dia(cur, data)
    total_compras = _total_compras_dia(cur, data)
    entradas = _total_lancamentos_dia(cur, data, "entrada")
    saidas = _total_lancamentos_dia(cur, data, "saida")

    cur.execute("""
        SELECT saldo_inicial_centavos
        FROM caixa_fechamentos
        WHERE data=?
    """, (data,))
    row = cur.fetchone()
    saldo_inicial = int(row["saldo_inicial_centavos"]) if row else 0

    saldo_final = saldo_inicial + total_vendas + entradas - total_compras - saidas
    conn.close()
    return {
        "saldo_inicial_centavos": saldo_inicial,
        "total_vendas_centavos": total_vendas,
        "total_compras_centavos": total_compras,
        "entradas_centavos": entradas,
        "saidas_centavos": saidas,
        "saldo_final_centavos": saldo_final,
    }


def buscar_caixa_mes(ano: int, mes: int):
    conn = get_connection()
    cur = conn.cursor()
    ym = f"{ano}-{mes:02d}"

    def fetch_map(query: str, params: tuple):
        cur.execute(query, params)
        return {row["data"]: int(row["total"]) for row in cur.fetchall()}

    vendas = fetch_map("""
        SELECT substr(data_hora, 1, 10) AS data,
               COALESCE(SUM(total_centavos), 0) AS total
        FROM vendas
        WHERE strftime('%Y', data_hora) = ?
          AND strftime('%m', data_hora) = ?
        GROUP BY data
    """, (str(ano), f"{mes:02d}"))

    compras = fetch_map("""
        SELECT substr(data_hora, 1, 10) AS data,
               COALESCE(SUM(total_centavos), 0) AS total
        FROM compras
        WHERE strftime('%Y', data_hora) = ?
          AND strftime('%m', data_hora) = ?
        GROUP BY data
    """, (str(ano), f"{mes:02d}"))

    entradas = fetch_map("""
        SELECT substr(data_hora, 1, 10) AS data,
               COALESCE(SUM(valor_centavos), 0) AS total
        FROM caixa_lancamentos
        WHERE strftime('%Y', data_hora) = ?
          AND strftime('%m', data_hora) = ?
          AND tipo = 'entrada'
        GROUP BY data
    """, (str(ano), f"{mes:02d}"))

    saidas = fetch_map("""
        SELECT substr(data_hora, 1, 10) AS data,
               COALESCE(SUM(valor_centavos), 0) AS total
        FROM caixa_lancamentos
        WHERE strftime('%Y', data_hora) = ?
          AND strftime('%m', data_hora) = ?
          AND tipo = 'saida'
        GROUP BY data
    """, (str(ano), f"{mes:02d}"))

    cur.execute("""
        SELECT data, saldo_inicial_centavos
        FROM caixa_fechamentos
        WHERE substr(data, 1, 7) = ?
    """, (ym,))
    saldos_iniciais = {row["data"]: int(row["saldo_inicial_centavos"]) for row in cur.fetchall()}

    datas = set(vendas) | set(compras) | set(entradas) | set(saidas) | set(saldos_iniciais)
    linhas = []
    for data in sorted(datas):
        saldo_inicial = saldos_iniciais.get(data, 0)
        total_vendas = vendas.get(data, 0)
        total_compras = compras.get(data, 0)
        total_entradas = entradas.get(data, 0)
        total_saidas = saidas.get(data, 0)
        saldo_final = saldo_inicial + total_vendas + total_entradas - total_compras - total_saidas

        linhas.append((
            data,
            cents_to_money(saldo_inicial),
            cents_to_money(total_vendas),
            cents_to_money(total_compras),
            cents_to_money(total_entradas),
            cents_to_money(total_saidas),
            cents_to_money(saldo_final),
        ))

    conn.close()
    return linhas


def buscar_caixa_periodo(data_inicio: str, data_fim: str):
    conn = get_connection()
    cur = conn.cursor()

    def fetch_map(query: str, params: tuple):
        cur.execute(query, params)
        return {row["data"]: int(row["total"]) for row in cur.fetchall()}

    vendas = fetch_map("""
        SELECT substr(data_hora, 1, 10) AS data,
               COALESCE(SUM(total_centavos), 0) AS total
        FROM vendas
        WHERE substr(data_hora, 1, 10) BETWEEN ? AND ?
        GROUP BY data
    """, (data_inicio, data_fim))

    compras = fetch_map("""
        SELECT substr(data_hora, 1, 10) AS data,
               COALESCE(SUM(total_centavos), 0) AS total
        FROM compras
        WHERE substr(data_hora, 1, 10) BETWEEN ? AND ?
        GROUP BY data
    """, (data_inicio, data_fim))

    entradas = fetch_map("""
        SELECT substr(data_hora, 1, 10) AS data,
               COALESCE(SUM(valor_centavos), 0) AS total
        FROM caixa_lancamentos
        WHERE substr(data_hora, 1, 10) BETWEEN ? AND ?
          AND tipo = 'entrada'
        GROUP BY data
    """, (data_inicio, data_fim))

    saidas = fetch_map("""
        SELECT substr(data_hora, 1, 10) AS data,
               COALESCE(SUM(valor_centavos), 0) AS total
        FROM caixa_lancamentos
        WHERE substr(data_hora, 1, 10) BETWEEN ? AND ?
          AND tipo = 'saida'
        GROUP BY data
    """, (data_inicio, data_fim))

    cur.execute("""
        SELECT data, saldo_inicial_centavos
        FROM caixa_fechamentos
        WHERE data BETWEEN ? AND ?
    """, (data_inicio, data_fim))
    saldos_iniciais = {row["data"]: int(row["saldo_inicial_centavos"]) for row in cur.fetchall()}

    datas = set(vendas) | set(compras) | set(entradas) | set(saidas) | set(saldos_iniciais)
    linhas = []
    for data in sorted(datas):
        saldo_inicial = saldos_iniciais.get(data, 0)
        total_vendas = vendas.get(data, 0)
        total_compras = compras.get(data, 0)
        total_entradas = entradas.get(data, 0)
        total_saidas = saidas.get(data, 0)
        saldo_final = saldo_inicial + total_vendas + total_entradas - total_compras - total_saidas

        linhas.append((
            data,
            cents_to_money(saldo_inicial),
            cents_to_money(total_vendas),
            cents_to_money(total_compras),
            cents_to_money(total_entradas),
            cents_to_money(total_saidas),
            cents_to_money(saldo_final),
        ))

    conn.close()
    return linhas
