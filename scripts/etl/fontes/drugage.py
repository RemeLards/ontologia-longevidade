"""DrugAge (PROBLEMAS_JUNCAO.md 3.8): cada linha vira uma CompoundIntervention.

Entra inteira (não depende do recorte). Sem ID na fonte: o IRI é um hash do conteúdo.
Efeito: NoEffect se não significativo (NS) ou variação 0; senão, pelo sinal da
variação média (ou da máxima, se não há média).
"""
from __future__ import annotations

import collections
import csv
from decimal import Decimal, InvalidOperation

from ..config import DADOS
from ..contexto import Contexto
from ..log import info
from ..rdf import curto, dec, lh, lit, nn, slug

FONTE = "DrugAge"


def no_composto(chave: str):
    return nn("comp", f"{slug(chave)}_{curto(chave)[:6]}")


def instanciar(ctx: Contexto):
    info("DrugAge...")
    with open(DADOS / "hagr" / "drugage" / "drugage.csv", encoding="utf-8", errors="replace") as f:
        linhas = list(csv.DictReader(f))
    compostos = {}      # nome em minúsculas -> nome como na fonte (1ª ocorrência)
    vistos = collections.Counter()
    for i, r in enumerate(linhas, start=2):        # i: nº da linha no CSV, só para o log
        nome = _experimento(ctx, r, i, vistos)
        if nome:
            compostos.setdefault(nome.lower(), nome)
    g = ctx.g
    for chave, nome in sorted(compostos.items()):
        no = no_composto(chave)
        g.individuo(no, "Compound", nome)
        g.add(no, lh("Compound.name"), lit(nome))
    ctx.n["drugage_linhas"] = len(linhas)
    ctx.n["drugage_compostos"] = len(compostos)


def _experimento(ctx: Contexto, r: dict, linha: int, vistos) -> str | None:
    """Emite o experimento da linha; devolve o nome do composto (None se descartada)."""
    hid = ctx.id_registro(FONTE, r, vistos)
    ident = f"DrugAge:{hid}"
    onde = f"{ident} (linha {linha})"
    nome = r["compound_name"].strip()
    org = ctx.organismo(FONTE, r["species"].strip())
    if org is None:
        ctx.log.descarta(FONTE, onde, "organismo fora da tabela", r["species"])
        return None
    media, maxima = r["avg_lifespan_change_percent"].strip(), r["max_lifespan_change_percent"].strip()
    try:
        vm = Decimal(media) if media else None
        vx = Decimal(maxima) if maxima else None
    except InvalidOperation:
        ctx.log.descarta(FONTE, onde, "variação ilegível", f"{media} / {maxima}")
        return None
    if vm is not None:
        v, sig = vm, r["avg_lifespan_significance"].strip()
    elif vx is not None:
        v, sig = vx, r["max_lifespan_significance"].strip()
    else:
        ctx.log.descarta(FONTE, onde, "sem variação do tempo de vida")
        return None
    efeito = "NoEffect" if sig == "NS" or v == 0 else ("Increases" if v > 0 else "Decreases")
    pmid = r["pubmed_id"].strip()
    if not pmid.isdigit():
        ctx.log.descarta(FONTE, onde, "sem PMID", pmid)
        return None

    g = ctx.g
    no = nn("exp", f"DrugAge_{hid}")
    g.individuo(no, "CompoundIntervention", f"{nome} in {r['species'].strip()} ({ident})")
    g.add(no, lh("LifespanExperiment.sourceId"), lit(ident))
    g.add(no, lh("LifespanExperiment.effect"), lh(f"LifespanEffect.{efeito}"))
    if vm is not None:
        g.add(no, lh("LifespanExperiment.meanChangePercent"), dec(vm))
    if vx is not None:
        g.add(no, lh("LifespanExperiment.maxChangePercent"), dec(vx))
    if r["strain"].strip():
        g.add(no, lh("LifespanExperiment.strain"), lit(r["strain"].strip()))
    if r["dosage"].strip():
        g.add(no, lh("CompoundIntervention.dosage"), lit(r["dosage"].strip()))
    g.add(no, lh("CompoundIntervention.testsCompound"), no_composto(nome.lower()))
    g.add(no, lh("LifespanExperiment.inTaxon"), org)
    g.add(no, lh("StudyEvidence.reportedIn"), ctx.estudo(pmid))
    g.add(no, lh("AgeingEvidence.recordedIn"), nn("res", FONTE))
    ctx.estudos[pmid]["fontes"].add(FONTE)
    ctx.n["drugage_experimentos"] += 1
    ctx.n[f"drugage_{efeito}"] += 1
    return nome
