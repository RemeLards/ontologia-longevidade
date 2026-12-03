"""CellAge (PROBLEMAS_JUNCAO.md 3.8): cada linha vira um SenescenceExperiment.

Entra inteira (não depende do recorte). A CellAge não tem ID de registro: o IRI é um
hash do conteúdo (Contexto.id_registro).
"""
from __future__ import annotations

import collections
import csv

from ..config import DADOS, EFEITOS_CELLAGE
from ..contexto import Contexto
from ..log import info
from ..rdf import booleano, lh, lit, nn

FONTE = "CellAge"


def instanciar(ctx: Contexto):
    info("CellAge...")
    with open(DADOS / "hagr" / "cellAge" / "cellage3.tsv", encoding="utf-8", errors="replace") as f:
        linhas = [r for r in csv.DictReader(f, delimiter="\t") if (r.get("Gene symbol") or "").strip()]
    g = ctx.g
    vistos = collections.Counter()
    for i, r in enumerate(linhas, start=2):        # i: só para o log
        hid = ctx.id_registro(FONTE, r, vistos)
        ident = f"CellAge:{hid}"
        onde = f"{ident} (linha {i})"
        h = ctx.normaliza(FONTE, r["Gene symbol"].strip(), r["Entrez ID"].strip())
        if not h:
            ctx.log.descarta(FONTE, onde, "gene sem hgncId", r["Gene symbol"])
            continue
        efeito = r["Senescence Effect"].strip()
        pmid = r["Reference"].strip()
        if efeito not in EFEITOS_CELLAGE or not pmid.isdigit():
            ctx.log.descarta(FONTE, onde, "efeito desconhecido ou sem PMID", f"{efeito} {pmid}")
            continue

        no = nn("senes", f"CellAge_{hid}")
        g.individuo(no, "SenescenceExperiment", f"{ctx.hgnc.simbolo[h]} {efeito.lower()} senescence ({ident})")
        g.add(no, lh("SenescenceExperiment.effect"), lh(f"SenescenceEffect.{efeito}"))
        g.add(no, lh("SenescenceExperiment.senescenceType"), lit(r["Type of senescence"].strip() or "Unclear"))
        g.add(no, lh("SenescenceExperiment.inCancerCell"), booleano(r["Cancer Cell"].strip().lower() == "yes"))
        g.add(no, lh("SenescenceExperiment.concernsGene"), ctx.gene(h))
        g.add(no, lh("StudyEvidence.reportedIn"), ctx.estudo(pmid))
        g.add(no, lh("AgeingEvidence.recordedIn"), nn("res", FONTE))
        ctx.estudos[pmid]["fontes"].add(FONTE)
        ctx.genes_cellage.add(h)
        ctx.n["cellage_evidencias"] += 1
        ctx.n[f"cellage_{efeito}"] += 1
    ctx.n["cellage_linhas"] = len(linhas)
