"""GenAge-Human (PROBLEMAS_JUNCAO.md 3.3): cada gene vira uma CuratorAssessment, com os
motivos da coluna "why" como valores de GenAgeReason."""
from __future__ import annotations

import csv

from ..config import DADOS, MOTIVOS_GENAGE
from ..contexto import Contexto
from ..log import info
from ..rdf import lh, lit, nn

FONTE = "GenAge"


def instanciar(ctx: Contexto):
    info("GenAge...")
    with open(DADOS / "hagr" / "human_genes" / "genage_human.csv", encoding="utf-8", errors="replace") as f:
        linhas = list(csv.DictReader(f))
    g = ctx.g
    for r in linhas:
        gid = r["GenAge ID"].strip()
        simbolo = r["symbol"].strip()
        h = ctx.normaliza(FONTE, simbolo, r["entrez gene id"].strip())
        if not h:
            ctx.log.descarta(FONTE, gid, "gene sem hgncId", r["symbol"])
            continue
        motivos = _motivos(ctx, gid, r["why"])
        if not motivos:
            ctx.log.descarta(FONTE, gid, "sem motivo válido")
            continue

        e = nn("evid", f"GenAge_{gid}")
        g.individuo(e, "CuratorAssessment", f"GenAge {gid} ({simbolo})")
        g.add(e, lh("CuratorAssessment.sourceId"), lit(gid))
        for m in motivos:
            g.add(e, lh("CuratorAssessment.reason"), lh(f"GenAgeReason.{m}"))
        g.add(e, lh("CuratorAssessment.aboutGene"), ctx.gene(h))
        g.add(e, lh("AgeingEvidence.recordedIn"), nn("res", FONTE))
        ctx.genes_genage.add(h)

        ctx.n["genage_evidencias"] += 1
        if len(motivos) > 1:
            ctx.n["genage_varios_motivos"] += 1
        if simbolo.upper() != ctx.hgnc.simbolo[h].upper():
            ctx.n["genage_simbolo_antigo"] += 1


def _motivos(ctx: Contexto, gid: str, campo: str) -> list[str]:
    motivos = []
    for m in [x.strip().lower() for x in campo.split(",") if x.strip()]:
        if m in MOTIVOS_GENAGE:
            motivos.append(MOTIVOS_GENAGE[m])
        else:
            ctx.log.descarta(FONTE, gid, "motivo desconhecido (ignorado)", m)
    return motivos
