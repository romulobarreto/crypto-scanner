"""Modelo de dados para alertas de trade."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class TradeAlert:
    """Representa um alerta de trade gerado pelo scanner.

    Attributes:
        symbol: Par de negociação (ex: BTCUSDT).
        side: Direção da operação ('BUY' ou 'SELL').
        strategy: Estratégia que gerou o sinal (Rompimento ou Rejeição).
        entry_price: Preço de entrada sugerido.
        stop_loss: Preço de stop loss calculado.
        take_profit: Preço de take profit calculado.
        timestamp: Momento em que o alerta foi gerado.
        status: Status atual do trade (OPEN, WIN, LOSS, BE).
        be_activated: Indica se o break-even já foi ativado.
        exit_price: Preço de saída quando o trade encerrar.
    """

    symbol: str
    side: str
    strategy: str
    entry_price: float
    stop_loss: float
    take_profit: float
    timestamp: datetime
    status: str = 'OPEN'
    be_activated: bool = False
    exit_price: Optional[float] = None