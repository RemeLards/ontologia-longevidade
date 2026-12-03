"""Os 12 hallmarks do envelhecimento (López-Otín et al., Cell 2023), como AgeingHallmark.

A revisão que os define entra como Publication sem Study próprio (é revisão, não estudo).
A ligação gene -> hallmark vem do Open Genes (opengenes.avaliacoes).
"""
from __future__ import annotations

from ..config import HALLMARKS, HALLMARKS_PMID
from ..contexto import Contexto
from ..log import info
from ..rdf import lh, lit, nn


def instanciar(ctx: Contexto):
    info("Hallmarks do envelhecimento (Open Genes)...")
    g = ctx.g
    revisao = ctx.publicacao(HALLMARKS_PMID)
    for hid, (nome, categoria) in HALLMARKS.items():
        no = nn("hallmark", hid)
        g.individuo(no, "AgeingHallmark", nome)
        g.add(no, lh("AgeingHallmark.name"), lit(nome))
        g.add(no, lh("AgeingHallmark.hallmarkCategory"), lh(f"HallmarkCategory.{categoria}"))
        g.add(no, lh("AgeingHallmark.describedIn"), revisao)
