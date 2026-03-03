"""Módulo de configuração centralizada de logs do sistema."""

import logging
import sys
import os
from datetime import datetime


def setup_logger(name: str) -> logging.Logger:
    """Configura logger que exibe no console e salva em arquivo na pasta /logs."""
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)

    # 1. Criar pasta de logs se não existir
    log_dir = "logs"
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    # Formatação
    formatter = logging.Formatter(
        fmt='%(asctime)s | %(levelname)s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    )

    # 2. Handler para o Console (Terminal)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 3. Handler para Arquivo (Salva em logs/scanner_2026-03-02.log)
    file_name = f"{log_dir}/scanner_{datetime.now().strftime('%Y-%m-%d')}.log"
    file_handler = logging.FileHandler(file_name, encoding='utf-8')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger