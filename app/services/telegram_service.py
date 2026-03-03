"""Módulo responsável pela comunicação com o Telegram.

Encapsula toda a lógica de envio de mensagens e alertas
para o bot configurado via variáveis de ambiente.
"""

import logging

from telegram import Bot

from app.config import settings

logger = logging.getLogger(__name__)


class TelegramService:
    """Serviço de comunicação com o bot do Telegram."""

    def __init__(self) -> None:
        """Inicializa o bot com o token e o chat_id configurados."""
        self.bot = Bot(token=settings.TELEGRAM_TOKEN)
        self.chat_id = settings.TELEGRAM_CHAT_ID

    async def send_message(self, text: str) -> None:
        """Envia uma mensagem de texto simples ao chat configurado.

        Args:
            text: Conteúdo da mensagem a ser enviada.
        """
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode='HTML',
            )
            logger.info('Mensagem enviada ao Telegram com sucesso.')
        except Exception as error:
            logger.error('Erro ao enviar mensagem ao Telegram: %s', error)

    async def send_alert(
        self,
        symbol: str,
        side: str,
        price: float,
        zone_type: str,
    ) -> None:
        """Envia um alerta formatado de SMC ao Telegram.

        Args:
            symbol: Par de negociação (ex: BTCUSDT).
            side: Direção da operação ('BUY' ou 'SELL').
            price: Preço atual do ativo no momento do alerta.
            zone_type: Tipo de zona detectada (ex: 'Order Block Bearish').
        """
        emoji = '🔴' if side == 'SELL' else '🔵'
        message = (
            f'{emoji} <b>ALERTA DE SMC</b> {emoji}\n\n'
            f'<b>Ativo:</b> {symbol}\n'
            f'<b>Tipo:</b> {zone_type}\n'
            f'<b>Preço Atual:</b> ${price:.2f}\n'
            f'<b>Sugestão:</b> Monitorar região de {side}'
        )
        await self.send_message(message)