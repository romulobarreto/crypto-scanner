"""Módulo de comunicação com a API V5 da Bybit.

Responsável por buscar os ativos com maior volume financeiro
nas últimas 24h, incluindo preço, variação e tendência.
"""

import logging
from typing import List, Dict

import pandas as pd
from pybit.unified_trading import HTTP

from app.config import settings

logger = logging.getLogger(__name__)


class BybitService:
    """Serviço para interface com a exchange Bybit."""

    def __init__(self) -> None:
        """Inicializa a sessão HTTP com as credenciais da Bybit."""
        self.session = HTTP(
            testnet=False,
            api_key=settings.BYBIT_API_KEY,
            api_secret=settings.BYBIT_API_SECRET,
        )

    def get_top_volume_assets(self, limit: int = 10) -> List[Dict]:
        """Retorna os ativos com maior volume financeiro nas últimas 24h.

        Args:
            limit: Quantidade de ativos a retornar.

        Returns:
            Lista de dicts com symbol, price, change_pct, volume e trend.
        """
        try:
            response = self.session.get_tickers(category='linear')
            df = pd.DataFrame(response['result']['list'])

            df['turnover24h'] = df['turnover24h'].astype(float)
            df['lastPrice'] = df['lastPrice'].astype(float)
            df['price24hPcnt'] = df['price24hPcnt'].astype(float) * 100

            top_df = df.sort_values(
                by='turnover24h',
                ascending=False,
            ).head(limit)

            assets = []
            for _, row in top_df.iterrows():
                change = row['price24hPcnt']
                assets.append({
                    'symbol': row['symbol'],
                    'price': row['lastPrice'],
                    'change_pct': change,
                    'volume_usdt': row['turnover24h'],
                    'trend': '🟢 ALTA' if change >= 0 else '🔴 QUEDA',
                })

            return assets

        except Exception as error:
            logger.error('Erro ao buscar top ativos: %s', error)
            return []