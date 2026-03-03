"""Ponto de entrada principal do Crypto Scanner SMC.

Orquestra o scanner de mercado, detecção de setups, envio de alertas
e monitoramento de trades abertos com break-even automático.
Utiliza preço em tempo real via endpoint de Tickers para evitar atrasos.
"""

import asyncio

from app.config import settings
from app.services.bybit_service import BybitService
from app.services.database_service import DatabaseService
from app.services.scanner_service import ScannerService
from app.services.telegram_service import TelegramService
from app.utils.logger import setup_logger

logger = setup_logger(__name__)


async def monitor_open_trades(
    bybit: BybitService,
    db: DatabaseService,
    telegram: TelegramService,
) -> None:
    """Monitora trades abertos usando preço real (Tickers v5).

    Dispara alertas de break-even, take profit e stop loss.
    """
    open_trades = db.get_open_trades()

    for trade in open_trades:
        # Preço real via Tickers, sem delay de klines
        current_price = bybit.get_realtime_price(trade['symbol'])
        if current_price == 0:
            continue

        entry = trade['entry_price']
        sl = trade['stop_loss']
        tp = trade['take_profit']
        side = trade['side']

        total_range = abs(tp - entry)
        progress = (
            (current_price - entry) / total_range
            if side == 'BUY'
            else (entry - current_price) / total_range
        )

        # Break-even ao atingir 50% do caminho até o TP
        if progress >= 0.5 and not trade['be_activated']:
            db.activate_break_even(trade['id'])
            await telegram.send_message(
                f'⚡️ <b>PROTEÇÃO — BREAK-EVEN</b>\n\n'
                f'<b>Ativo:</b> {trade["symbol"]}\n'
                f'Mova seu Stop Loss para o ponto de entrada: '
                f'<b>${entry:.4f}</b>\n'
                f'Você está protegido contra prejuízo!'
            )
            logger.info('Break-even ativado: %s', trade['symbol'])

        # Take Profit atingido
        hit_tp = (
            current_price >= tp if side == 'BUY' else current_price <= tp
        )
        if hit_tp:
            gain_pct = abs(current_price - entry) / entry * 100
            db.close_trade(trade['id'], 'WIN', current_price)
            stats = db.get_stats()
            await telegram.send_message(
                f'✅ <b>TAKE PROFIT ATINGIDO!</b>\n\n'
                f'<b>Ativo:</b> {trade["symbol"]}\n'
                f'<b>Resultado:</b> WIN 🏆\n'
                f'<b>Saída:</b> ${current_price:.4f} (+{gain_pct:.2f}%)\n\n'
                f'📊 <b>Assertividade:</b> {stats["win_rate"]} '
                f'({stats["wins"]}W / {stats["losses"]}L / {stats["empates"]}BE)'
            )
            logger.info('WIN: %s @ %.4f', trade['symbol'], current_price)

        # Stop Loss atingido
        hit_sl = (
            current_price <= sl if side == 'BUY' else current_price >= sl
        )
        if hit_sl:
            status = 'BE' if trade['be_activated'] else 'LOSS'
            loss_pct = abs(current_price - entry) / entry * 100
            pct_label = '0.00%' if status == 'BE' else f'-{loss_pct:.2f}%'
            db.close_trade(trade['id'], status, current_price)
            stats = db.get_stats()
            emoji = '⚡️' if status == 'BE' else '❌'
            label = 'BREAK-EVEN (Zero a Zero)' if status == 'BE' else 'STOP LOSS'
            await telegram.send_message(
                f'{emoji} <b>{label}</b>\n\n'
                f'<b>Ativo:</b> {trade["symbol"]}\n'
                f'<b>Resultado:</b> {pct_label}\n'
                f'<b>Saída:</b> ${current_price:.4f}\n\n'
                f'📊 <b>Assertividade:</b> {stats["win_rate"]} '
                f'({stats["wins"]}W / {stats["losses"]}L / {stats["empates"]}BE)'
            )
            logger.info('%s: %s @ %.4f', status, trade['symbol'], current_price)


async def scan_market(
    bybit: BybitService,
    db: DatabaseService,
    scanner: ScannerService,
    telegram: TelegramService,
) -> None:
    """Varre o mercado injetando o preço real no DataFrame de análise."""
    symbols = bybit.get_top_volume_symbols(limit=settings.TOP_LIMIT)

    if 'BTCUSDT' not in symbols:
        symbols.append('BTCUSDT')

    logger.info('Iniciando scan nos ativos: %s', ', '.join(symbols))

    for symbol in symbols:
        if db.has_open_trade(symbol):
            logger.info('Trade aberto para %s, pulando...', symbol)
            continue

        df = bybit.get_klines(
            symbol=symbol,
            interval=settings.TIMEFRAME,
            limit=settings.CANDLES_LIMIT,
        )
        if df.empty:
            continue

        # Pulo do gato: injeta o preço real no último candle antes da análise
        current_real_price = bybit.get_realtime_price(symbol)
        if current_real_price == 0:
            continue

        df.loc[df.index[-1], 'close'] = current_real_price
        logger.info('DEBUG [%s] -> Preço Real: %.4f', symbol, current_real_price)

        obs = scanner.find_order_blocks(df)
        setup = scanner.detect_setup(df, obs)

        if not setup:
            continue

        targets = scanner.calculate_targets(setup, current_real_price)

        if not targets:
            logger.info(
                'Setup ignorado em %s (SL muito curto ou inválido).',
                symbol,
            )
            continue

        sl, tp = targets

        db.save_trade(
            symbol=symbol,
            side=setup['side'],
            strategy=setup['strategy'],
            entry=current_real_price,
            sl=sl,
            tp=tp,
        )

        side_icon = '🟢' if setup['side'] == 'BUY' else '🔴'
        side_label = 'COMPRA' if setup['side'] == 'BUY' else 'VENDA'
        risk_pct = abs(current_real_price - sl) / current_real_price * 100
        reward_pct = abs(tp - current_real_price) / current_real_price * 100

        await telegram.send_message(
            f'{side_icon} <b>SINAL DE {side_label} DETECTADO</b> {side_icon}\n\n'
            f'<b>Ativo:</b> {symbol}\n'
            f'<b>Estratégia:</b> {setup["strategy"]}\n\n'
            f'<b>📍 Entrada:</b> ${current_real_price:.4f}\n'
            f'<b>🛑 Stop Loss:</b> ${sl:.4f} (-{risk_pct:.2f}%)\n'
            f'<b>🎯 Take Profit:</b> ${tp:.4f} (+{reward_pct:.2f}%)\n'
            f'<b>⚖️ Risco/Retorno:</b> 1:{int(2)}'
        )
        logger.info('Sinal enviado: %s %s @ %.4f', setup['side'], symbol, current_real_price)


async def main() -> None:
    """Loop principal com delay de segurança entre monitoramento e scan."""
    bybit = BybitService()
    telegram = TelegramService()
    scanner = ScannerService()
    db = DatabaseService()

    logger.info('🚀💰 Crypto Scanner SMC iniciado.')

    while True:
        try:
            # 1. Monitora posições abertas com preço real
            await monitor_open_trades(bybit, db, telegram)

            # 2. Delay para garantir que o banco atualizou antes do novo scan
            await asyncio.sleep(2)

            # 3. Busca novos sinais com preço real injetado
            await scan_market(bybit, db, scanner, telegram)

            # 4. Aguarda o restante do ciclo de 1 minuto
            await asyncio.sleep(58)

        except Exception as error:
            logger.error('Erro no loop principal: %s', error)
            await asyncio.sleep(10)


if __name__ == '__main__':
    asyncio.run(main())