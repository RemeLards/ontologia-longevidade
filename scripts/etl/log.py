"""Registro do que não entrou (ou entrou ajustado) e da normalização de genes.

Regra do ETL: nada sai do grafo em silêncio. Todo registro descartado, e todo ajuste
feito num registro que entrou, passa por Log.descarta, que vai para log/descartes.tsv
e para a tabela de descartes do relatório.
"""
from __future__ import annotations

import collections


class Log:
    def __init__(self):
        self.descartes: list[tuple[str, str, str, str]] = []           # (fonte, id, motivo, detalhe)
        self.normalizacao: dict[tuple[str, str], tuple[str, str]] = {}  # (fonte, símbolo) -> (hgncId, método)
        self.contagem = collections.Counter()                           # (fonte, motivo) -> n

    def descarta(self, fonte: str, ident: str, motivo: str, detalhe: str = ""):
        self.descartes.append((fonte, ident, motivo, detalhe))
        self.contagem[(fonte, motivo)] += 1


def info(msg: str):
    """Progresso no terminal."""
    print(msg, flush=True)


def br(n: int) -> str:
    """1234567 -> 1.234.567"""
    return f"{n:,}".replace(",", ".")
