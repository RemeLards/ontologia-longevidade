"""HCOP (PROBLEMAS_JUNCAO.md 3.8): ortólogos dos genes do recorte em 6 organismos modelo.

Cada predição com suporte >= HCOP_SUPORTE_MIN vira uma OrthologyPrediction entre o gene
humano e um ModelOrganismGene (ID da autoridade da espécie; sem ele, Ensembl ou NCBI).
"""
from __future__ import annotations

import gzip
from decimal import Decimal

from ..config import DADOS, HCOP_ESPECIES, HCOP_SUPORTE_MIN
from ..contexto import Contexto
from ..log import info
from ..rdf import dec, grupo_qc2, lh, lit, nn, sem_dois_pontos, slug

FONTE = "HCOP"


def instanciar(ctx: Contexto):
    info("HCOP (ortólogos em 6 organismos modelo)...")
    preds, mgenes = _ler_predicoes(ctx)
    g = ctx.g
    for alvo, mg in sorted(mgenes.items()):
        grupo = grupo_qc2("hcop", mg["humanos"] & ctx.qc2)
        no = nn("mgene", slug(alvo))
        g.individuo(no, "ModelOrganismGene", mg["symbol"], grupo)
        g.add(no, lh("Gene.symbol"), lit(mg["symbol"]), grupo)
        g.add(no, lh("ModelOrganismGene.sourceId"), lit(alvo), grupo)
        g.add(no, lh("Gene.ofTaxon"), mg["org"], grupo)
    for h, alvo, sup, esp in sorted(set(preds)):
        grupo = grupo_qc2("hcop", h in ctx.qc2)
        no = nn("ortho", f"{sem_dois_pontos(h)}_{slug(alvo)}")
        g.individuo(no, "OrthologyPrediction", f"{ctx.hgnc.simbolo[h]} ~ {mgenes[alvo]['symbol']} ({esp})", grupo)
        g.add(no, lh("OrthologyPrediction.supportCount"), dec(Decimal(sup)), grupo)
        g.add(no, lh("OrthologyPrediction.humanGene"), ctx.gene(h), grupo)
        g.add(no, lh("OrthologyPrediction.orthologGene"), nn("mgene", slug(alvo)), grupo)
        g.add(no, lh("OrthologyPrediction.predictedIn"), nn("res", FONTE), grupo)
        ctx.n[f"hcop_{esp}"] += 1
    ctx.n["hcop_predicoes"] = len(set(preds))
    ctx.n["hcop_genes_modelo"] = len(mgenes)
    ctx.n["hcop_genes_humanos"] = len({p[0] for p in preds})


def _ler_predicoes(ctx: Contexto):
    """-> ([(hgncId, ID do ortólogo, nº de recursos, espécie)],
           ID do ortólogo -> {"symbol", "org", "humanos"})."""
    preds, mgenes = [], {}
    for esp, autoridade in HCOP_ESPECIES.items():
        org = ctx.organismo(FONTE, esp)
        with gzip.open(DADOS / "hcop" / f"human_{esp}_hcop_fifteen_column.txt.gz", "rt", encoding="utf-8") as f:
            next(f)
            for l in f:
                c = l.rstrip("\n").split("\t")
                h = c[2]
                if h not in ctx.recorte:
                    continue
                suporte = [x for x in c[14].split(",") if x]
                if len(suporte) < HCOP_SUPORTE_MIN:
                    ctx.n["hcop_abaixo_suporte"] += 1
                    continue
                alvo = _id_do_ortologo(c, autoridade)
                if alvo is None:
                    ctx.log.descarta(FONTE, f"{h} {esp}", "ortólogo sem ID")
                    continue
                mg = mgenes.setdefault(alvo, {"symbol": c[11] if c[11] != "-" else alvo, "org": org, "humanos": set()})
                mg["humanos"].add(h)
                preds.append((h, alvo, len(suporte), esp))
    return preds, mgenes


def _id_do_ortologo(c: list[str], autoridade: str) -> str | None:
    """Coluna 10 (ID da autoridade da espécie); sem ela, Ensembl (9) ou NCBI Gene (8)."""
    alvo = next((x for x in (c[9], c[8], c[7]) if x and x != "-"), None)
    if alvo is None:
        return None
    if c[9] in ("", "-"):
        return ("Ensembl:" if alvo == c[8] else "NCBIGene:") + alvo
    if ":" not in alvo:
        return f"{autoridade}:{alvo}"
    return alvo
