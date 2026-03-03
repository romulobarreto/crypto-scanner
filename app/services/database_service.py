"""Módulo de persistência de dados em SQLite.

Gerencia o histórico de alertas, monitoramento de break-even
e encerramento de trades com resultado.
"""

import sqlite3
from datetime import datetime
from typing import Dict, List, Optional

from app.utils.logger import setup_logger

logger = setup_logger(__name__)


class DatabaseService:
    """Gerencia o banco de dados SQLite de trades."""

    def __init__(self) -> None:
        """Inicializa a conexão e cria a tabela se não existir."""
        self.conn = sqlite3.connect('trades.db', check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_table()
        logger.info('Banco de dados inicializado com sucesso.')

    def _create_table(self) -> None:
        """Cria a tabela de trades caso não exista."""
        query = """
        CREATE TABLE IF NOT EXISTS trades (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol      TEXT    NOT NULL,
            side        TEXT    NOT NULL,
            strategy    TEXT    NOT NULL,
            entry_price REAL    NOT NULL,
            stop_loss   REAL    NOT NULL,
            take_profit REAL    NOT NULL,
            status      TEXT    NOT NULL DEFAULT 'OPEN',
            be_activated INTEGER NOT NULL DEFAULT 0,
            exit_price  REAL,
            timestamp   DATETIME NOT NULL
        )
        """
        self.conn.execute(query)
        self.conn.commit()

    def has_open_trade(self, symbol: str) -> bool:
        """Verifica se já existe um trade aberto para o ativo.

        Args:
            symbol: Par de negociação a verificar.

        Returns:
            True se houver trade aberto, False caso contrário.
        """
        cursor = self.conn.execute(
            "SELECT id FROM trades WHERE symbol = ? AND status = 'OPEN'",
            (symbol,),
        )
        return cursor.fetchone() is not None

    def save_trade(
        self,
        symbol: str,
        side: str,
        strategy: str,
        entry: float,
        sl: float,
        tp: float,
    ) -> int:
        """Salva um novo alerta de trade no banco.

        Args:
            symbol: Par de negociação.
            side: Direção ('BUY' ou 'SELL').
            strategy: Nome da estratégia usada.
            entry: Preço de entrada.
            sl: Stop loss calculado.
            tp: Take profit calculado.

        Returns:
            ID do registro inserido.
        """
        query = """
        INSERT INTO trades
            (symbol, side, strategy, entry_price, stop_loss, take_profit, status, timestamp)
        VALUES
            (?, ?, ?, ?, ?, ?, 'OPEN', ?)
        """
        cursor = self.conn.execute(
            query, (symbol, side, strategy, entry, sl, tp, datetime.now())
        )
        self.conn.commit()
        logger.info('Trade salvo: %s %s @ %.4f', side, symbol, entry)
        return cursor.lastrowid

    def get_open_trades(self) -> List[Dict]:
        """Retorna todos os trades com status OPEN.

        Returns:
            Lista de dicionários com os dados de cada trade aberto.
        """
        cursor = self.conn.execute(
            "SELECT * FROM trades WHERE status = 'OPEN'"
        )
        return [dict(row) for row in cursor.fetchall()]

    def activate_break_even(self, trade_id: int) -> None:
        """Marca o break-even como ativado para um trade.

        Args:
            trade_id: ID do trade a atualizar.
        """
        self.conn.execute(
            "UPDATE trades SET be_activated = 1 WHERE id = ?",
            (trade_id,),
        )
        self.conn.commit()
        logger.info('Break-even ativado para trade ID %d.', trade_id)

    def close_trade(self, trade_id: int, status: str, exit_price: float) -> None:
        """Encerra um trade com resultado final.

        Args:
            trade_id: ID do trade a encerrar.
            status: Resultado final ('WIN', 'LOSS' ou 'BE').
            exit_price: Preço no momento do encerramento.
        """
        self.conn.execute(
            "UPDATE trades SET status = ?, exit_price = ? WHERE id = ?",
            (status, exit_price, trade_id),
        )
        self.conn.commit()
        logger.info(
            'Trade ID %d encerrado com status %s @ %.4f',
            trade_id,
            status,
            exit_price,
        )

    def get_stats(self) -> Dict:
        """Retorna estatísticas gerais de assertividade do sistema.

        Returns:
            Dicionário com total, wins, losses, empates e win rate.
        """
        cursor = self.conn.execute(
            "SELECT status, COUNT(*) as total FROM trades WHERE status != 'OPEN' GROUP BY status"
        )
        rows = cursor.fetchall()
        stats = {'WIN': 0, 'LOSS': 0, 'BE': 0}
        for row in rows:
            stats[row['status']] = row['total']

        total = stats['WIN'] + stats['LOSS'] + stats['BE']
        win_rate = (stats['WIN'] / total * 100) if total > 0 else 0

        return {
            'total': total,
            'wins': stats['WIN'],
            'losses': stats['LOSS'],
            'empates': stats['BE'],
            'win_rate': f'{win_rate:.1f}%',
        }