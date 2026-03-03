"""Módulo de comunicação com a API V5 da Bybit.

Garante a obtenção de preços em tempo real via endpoint de Tickers
e histórico de candles para análise técnica.
"""

import logging
from typing import Dict, List, Optional

import pandas as pd
from pybit.unified_trading import HTTP

from app.config import settings

logger = logging.getLogger(__name__)


class BybitService:
    """Serviço para interface com a exchange Bybit."""

    def __init__(self) -> None:
        """Inicializa a sessão HTTP com as credenciais do usuário."""
        self.session = HTTP(
            testnet=False,
            api_key=settings.BYBIT_API_KEY,
            api_secret=settings.BYBIT_API_SECRET,
        )

    def get_realtime_price(self, symbol: str) -> float:
        """Busca o preço atual (last price) sem o delay do endpoint de klines.

        Args:
            symbol: Par de negociação (ex: BTCUSDT).

        Returns:
            Preço atual em float ou 0.0 em caso de erro.
        """
        try:
            response = self.session.get_tickers(
                category='linear',
                symbol=symbol
            )
            price = float(response['result']['list'][0]['lastPrice'])
            return price
        except (KeyError, IndexError, Exception) as error:
            logger.error('Erro ao buscar preço real de %s: %s', symbol, error)
            return 0.0

    def get_top_volume_symbols(self, limit: int = 10) -> List[str]:
        """Retorna os símbolos com maior volume financeiro nas últimas 24h."""
        try:
            tickers = self.session.get_tickers(category='linear')
            df = pd.DataFrame(tickers['result']['list'])
            df['turnover24h'] = df['turnover24h'].astype(float)
            top_df = df.sort_values(
                by='turnover24h',
                ascending=False
            ).head(limit)
            return top_df['symbol'].tolist()
        except Exception as error:
            logger.error('Erro ao buscar top símbolos: %s', error)
            return []

    def get_klines(
        self,
        symbol: str,
        interval: str = '3',
        limit: int = 100
    ) -> pd.DataFrame:
        """Busca o histórico de candles OHLCV.

        Inverte a ordem da API para garantir que o índice [-1] seja o atual.
        """
        try:
            response = self.session.get_kline(
                category='linear',
                symbol=symbol,
                interval=interval,
                limit=limit,
            )
            # Inverte a lista: Bybit manda [Novo -> Antigo]
            data = response['result']['list'][::-1]
            df = pd.DataFrame(
                data,
                columns=[
                    'start_time', 'open', 'high', 'low',
                    'close', 'volume', 'turnover'
                ]
            )
            numeric_cols = ['open', 'high', 'low', 'close', 'volume']
            df[numeric_cols] = df[numeric_cols].astype(float)
            return df
        except Exception as error:
            logger.error('Erro ao buscar candles de %s: %s', symbol, error)
            return pd.DataFrame()