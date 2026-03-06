"""Módulo de configurações do projeto.

Carrega as variáveis de ambiente do arquivo .env e as disponibiliza
para os demais módulos da aplicação.
"""

import os

from dotenv import load_dotenv

load_dotenv()

# Bybit
BYBIT_API_KEY: str = os.getenv("BYBIT_API_KEY", "")
BYBIT_API_SECRET: str = os.getenv("BYBIT_API_SECRET", "")

# Configurações do Scanner
TIMEFRAME: str = "3"
TOP_LIMIT: int = 10
CANDLES_LIMIT: int = 100
OB_THRESHOLD: float = 0.003
PRICE_PROXIMITY: float = 0.002