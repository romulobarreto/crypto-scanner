"""Crypto Volume Scanner — Exibe os ativos com maior volume da Bybit.

Roda em loop no terminal, atualizando a cada 60 segundos.
"""

import time
from datetime import datetime

from app.services.bybit_service import BybitService
from app.utils.logger import setup_logger

logger = setup_logger(__name__)

TOP_LIMIT = 10
REFRESH_SECONDS = 60


def format_volume(value: float) -> str:
    """Formata volume em B (bilhões) ou M (milhões) para leitura fácil."""
    if value >= 1_000_000_000:
        return f'${value / 1_000_000_000:.2f}B'
    if value >= 1_000_000:
        return f'${value / 1_000_000:.1f}M'
    return f'${value:,.0f}'


def print_panel(assets: list) -> None:
    """Imprime o painel de volume no terminal."""
    now = datetime.now().strftime('%d/%m/%Y %H:%M:%S')
    separator = '─' * 65

    print(f'\n🔥 TOP {TOP_LIMIT} ATIVOS POR VOLUME — {now}\n')
    print(f' {"#":<4} {"Ativo":<14} {"Preço":>12} {"Var 24h":>10} {"Volume 24h":>12}  Tendência')
    print(separator)

    for i, asset in enumerate(assets, start=1):
        change = asset['change_pct']
        change_str = f'+{change:.2f}%' if change >= 0 else f'{change:.2f}%'
        print(
            f' {i:<4} {asset["symbol"]:<14} '
            f'${asset["price"]:>11,.4f} '
            f'{change_str:>10} '
            f'{format_volume(asset["volume_usdt"]):>12}  '
            f'{asset["trend"]}'
        )

    print(separator)
    print(f'Próxima atualização em {REFRESH_SECONDS}s...\n')


def main() -> None:
    """Loop principal: busca e exibe os top ativos por volume."""
    bybit = BybitService()
    logger.info('🚀 Volume Scanner iniciado.')

    while True:
        try:
            assets = bybit.get_top_volume_assets(limit=TOP_LIMIT)

            if assets:
                print_panel(assets)
            else:
                logger.warning('Nenhum ativo retornado pela API.')

            time.sleep(REFRESH_SECONDS)

        except KeyboardInterrupt:
            print('\n⛔ Scanner encerrado pelo usuário.')
            break

        except Exception as error:
            logger.error('Erro no loop principal: %s', error)
            time.sleep(10)


if __name__ == '__main__':
    main()