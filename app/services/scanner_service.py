"""Módulo de lógica avançada do scanner.

Implementa filtros de EMA 200, detecção de Rejeição vs Rompimento
e lógica de alvos dinâmicos com foco em candles recentes.
"""

import logging
from typing import Dict, List, Optional, Tuple
import pandas as pd

logger = logging.getLogger(__name__)


class ScannerService:
    """Scanner profissional com filtros de tendência e múltiplos setups."""

    def calculate_ema(self, df: pd.DataFrame, period: int = 200) -> pd.Series:
        """Calcula a Média Móvel Exponencial."""
        return df['close'].ewm(span=period, adjust=False).mean()

    def find_order_blocks(self, df: pd.DataFrame, max_age: int = 10) -> List[Dict]:
        """Identifica zonas de OB apenas nos últimos candles para evitar sinais antigos."""
        obs = []
        avg_body = df['close'].sub(df['open']).abs().mean()

        # Analisa apenas os últimos candles (max_age + margem de segurança)
        recent_df = df.iloc[-(max_age + 5):]

        for i in range(2, len(recent_df) - 1):
            curr = recent_df.iloc[i]
            prev = recent_df.iloc[i-1]
            body = abs(curr['close'] - curr['open'])

            # Vela de ignição forte (2x a média do corpo)
            if body > (avg_body * 2.0):
                if curr['close'] > curr['open'] and prev['close'] < prev['open']:
                    obs.append({
                        'type': 'BULLISH',
                        'top': prev['high'],
                        'bottom': prev['low']
                    })
                elif curr['close'] < curr['open'] and prev['close'] > prev['open']:
                    obs.append({
                        'type': 'BEARISH',
                        'top': prev['high'],
                        'bottom': prev['low']
                    })
        return obs

    def detect_setup(self, df: pd.DataFrame, obs: List[Dict]) -> Optional[Dict]:
        """Detecta se há Rompimento ou Rejeição no candle ATUAL respeitando a EMA 200."""
        last = df.iloc[-1]       # Candle atual (fechado ou em fechamento)
        prev = df.iloc[-2]       # Candle anterior
        ema200 = self.calculate_ema(df).iloc[-1]
        price = last['close']
        
        # Limite de distância aceitável entre preço e OB (3% do preço)
        max_distance_pct = 0.03

        for ob in obs:
            ob_mid = (ob['top'] + ob['bottom']) / 2
            distance_pct = abs(price - ob_mid) / price

            if distance_pct > max_distance_pct:
                continue

            # --- CONTEXTO DE COMPRA (Acima da EMA 200) ---
            if price > ema200:
                if ob['type'] != 'BULLISH':
                    continue

                # Rompimento (BOS): Anterior estava abaixo/dentro, Atual fechou acima
                if prev['close'] <= ob['top'] and last['close'] > ob['top']:
                    return {'strategy': 'ROMPIMENTO (BOS)', 'side': 'BUY', 'ob': ob}

                # Rejeição (SUPORTE): Tocou a zona e fechou acima com força
                touched = last['low'] <= ob['top'] and last['low'] >= ob['bottom']
                rejected = last['close'] > last['open'] and last['close'] > ob['top']
                if touched and rejected:
                    return {'strategy': 'REJEIÇÃO (SUPORTE)', 'side': 'BUY', 'ob': ob}

            # --- CONTEXTO DE VENDA (Abaixo da EMA 200) ---
            elif price < ema200:
                if ob['type'] != 'BEARISH':
                    continue

                # Rompimento (BOS): Anterior estava acima/dentro, Atual fechou abaixo
                if prev['close'] >= ob['bottom'] and last['close'] < ob['bottom']:
                    return {'strategy': 'ROMPIMENTO (BOS)', 'side': 'SELL', 'ob': ob}

                # Rejeição (RESISTÊNCIA): Tocou a zona e fechou abaixo com força
                touched = last['high'] >= ob['bottom'] and last['high'] <= ob['top']
                rejected = last['close'] < last['open'] and last['close'] < ob['bottom']
                if touched and rejected:
                    return {'strategy': 'REJEIÇÃO (RESISTÊNCIA)', 'side': 'SELL', 'ob': ob}

        return None

    @staticmethod
    def calculate_targets(
        setup: dict,
        entry_price: float,
        min_sl_pct: float = 0.01,
        rr: float = 2.0,
    ) -> Optional[Tuple[float, float]]:
        """Calcula Stop Loss e Take Profit com SL mínimo e RR fixo.

        Regras:
            - Stop mínimo de `min_sl_pct` (padrão: 1%).
            - Take Profit em RR fixo (padrão: 2:1).
            - Se o stop calculado ficar menor que o mínimo -> setup é ignorado.

        Args:
            setup: Dicionário com informações do setup, incluindo:
                - 'side': 'BUY' ou 'SELL'
                - 'stop_price': preço sugerido para stop pelo SMC.
            entry_price: Preço atual de entrada.
            min_sl_pct: Percentual mínimo de distância do stop (ex: 0.01 = 1%).
            rr: Razão risco/retorno (ex: 2.0 = 2:1).

        Returns:
            Tupla (stop_loss, take_profit) ou None se o trade não for válido.
        """
        side = setup.get('side')
        stop_price = setup.get('stop_price')

        if side not in {'BUY', 'SELL'} or stop_price is None:
            return None

        if entry_price <= 0 or stop_price <= 0:
            return None

        if side == 'BUY':
            # Stop abaixo da entrada
            raw_sl = stop_price
            risk_abs = entry_price - raw_sl
        else:  # SELL
            # Stop acima da entrada
            raw_sl = stop_price
            risk_abs = raw_sl - entry_price

        if risk_abs <= 0:
            # Stop inválido (do mesmo lado ou além da entrada)
            return None

        risk_pct = risk_abs / entry_price

        # Se o stop estiver muito apertado, ignoramos o setup
        if risk_pct < min_sl_pct:
            return None

        # Calcula TP com base no RR fixo
        if side == 'BUY':
            stop_loss = raw_sl
            take_profit = entry_price + rr * risk_abs
        else:
            stop_loss = raw_sl
            take_profit = entry_price - rr * risk_abs

        return stop_loss, take_profit