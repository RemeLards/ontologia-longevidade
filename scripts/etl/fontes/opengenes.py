"""Open Genes (PROBLEMAS_JUNCAO.md 3.3b e 3.8): quatro tipos de dado, todos pela API.

  carregar_genes  todos os genes da base (mecanismos e doenças); define og_por_hgnc,
                  que pode entrar no recorte (--recorte opengenes)
  avaliacoes      CuratorAssessment de cada gene do recorte, explicada (explainedBy)
                  pelos hallmarks dos mecanismos (tabelas/opengenes_hallmarks.tsv)
  experimentos    GeneIntervention (experimentos de tempo de vida) e doenças
  pesquisas       AgeRelatedExpressionChange e ProgeroidSyndromeAssociation
"""
from __future__ import annotations

import collections
import sys
from decimal import Decimal

from .. import apis
from ..config import EFEITO_OPENGENES, HALLMARKS, TABELAS
from ..contexto import Contexto
from ..log import info
from ..rdf import dec, lh, lit, nn, slug
from ..referencias import ler_tsv

FONTE = "OpenGenes"


# --------------------------------------------------------------------------
# Genes e avaliações (3.3b)
# --------------------------------------------------------------------------
def carregar_genes(ctx: Contexto) -> list[dict]:
    """Todos os genes do Open Genes; preenche ctx.og_por_hgnc (gene -> registro)."""
    og = apis.mecanismos_opengenes(log=info, offline=ctx.offline)
    if not og:
        info("  aviso: Open Genes sem cache e --offline: evidências ficam sem hallmark")
    ctx.n["og_genes"] = len(og)
    for it in og:
        h = ctx.hgnc.resolver(it["symbol"], it["ncbiId"] or None)[0]
        if h:
            ctx.og_por_hgnc.setdefault(h, it)
    return og


def avaliacoes(ctx: Contexto, og: list[dict]):
    """Avaliação do Open Genes (CuratorAssessment) para cada gene do recorte que ele tem,
    explicada pelos hallmarks dos mecanismos que ele atribui ao gene. Precisa do recorte."""
    por_gene = _hallmarks_por_gene(ctx, og, _mapa_mecanismo_hallmark())
    ctx.n["genage_fora_opengenes"] = len(ctx.genes_genage - set(ctx.og_por_hgnc))
    g = ctx.g
    for h in sorted(set(ctx.og_por_hgnc) & ctx.recorte):
        it = ctx.og_por_hgnc[h]
        e = nn("evid", f"OpenGenes_{slug(it['symbol'])}")
        g.individuo(e, "CuratorAssessment", f"Open Genes {it['symbol']}")
        g.add(e, lh("CuratorAssessment.sourceId"), lit(it["symbol"]))
        g.add(e, lh("CuratorAssessment.aboutGene"), ctx.gene(h))
        g.add(e, lh("AgeingEvidence.recordedIn"), nn("res", FONTE))
        hs = por_gene.get(h, set())
        for hid in sorted(hs):
            g.add(e, lh("AgeingEvidence.explainedBy"), nn("hallmark", hid))
            ctx.n[f"og_hallmark_{hid}"] += 1
        ctx.n["og_avaliacoes"] += 1
        ctx.n["og_aval_com_hallmark" if hs else "og_aval_sem_hallmark"] += 1
        if len(hs) > 1:
            ctx.n["og_aval_varios_hallmarks"] += 1


def _mapa_mecanismo_hallmark() -> dict[str, str]:
    """Mecanismo do Open Genes -> id do hallmark ("" = mecanismo sem hallmark)."""
    mapa = {}
    for r in ler_tsv(TABELAS / "opengenes_hallmarks.tsv"):
        if r["hallmark"] and r["hallmark"] not in HALLMARKS:
            sys.exit(f"opengenes_hallmarks.tsv: hallmark desconhecido {r['hallmark']!r}")
        mapa[r["mecanismo_opengenes"]] = r["hallmark"]
    return mapa


def _hallmarks_por_gene(ctx: Contexto, og: list[dict], mapa: dict[str, str]) -> dict[str, set[str]]:
    por_gene: dict[str, set[str]] = collections.defaultdict(set)
    for it in og:
        if not it["mecanismos"]:
            continue
        h = ctx.normaliza(FONTE, it["symbol"], it["ncbiId"] or None)
        if not h:
            ctx.log.descarta(FONTE, it["symbol"], "gene sem hgncId")
            continue
        for m in it["mecanismos"]:
            if m not in mapa:
                ctx.log.descarta(FONTE, it["symbol"], "mecanismo fora da tabela (ignorado)", m)
            elif mapa[m]:
                por_gene[h].add(mapa[m])
            elif h in ctx.recorte:
                ctx.log.descarta(FONTE, it["symbol"], "mecanismo sem hallmark correspondente", m)
    return por_gene


def _simbolos_do_recorte(ctx: Contexto) -> dict[str, str]:
    """Símbolo no Open Genes -> hgncId, para os genes do recorte que estão na base."""
    return {it["symbol"]: h for h, it in ctx.og_por_hgnc.items() if h in ctx.recorte}


# --------------------------------------------------------------------------
# Experimentos de tempo de vida e doenças (3.8)
# --------------------------------------------------------------------------
def experimentos(ctx: Contexto):
    info("Open Genes (experimentos de tempo de vida e doenças)...")
    sel = _simbolos_do_recorte(ctx)
    exps = apis.experimentos_opengenes(set(sel), log=info, offline=ctx.offline)
    dois = {e["doi"].strip() for v in exps.values() for e in v
            if not str(e.get("pmid") or "").strip() and (e.get("doi") or "").strip()}
    pmid_do_doi = apis.pmids_por_doi(dois, log=info, offline=ctx.offline)

    # o mesmo experimento pode aparecer em mais de um gene (duplo nocaute etc.):
    # um relator só, com targetsGene para cada gene
    por_id: dict[str, dict] = {}
    alvos = collections.defaultdict(set)
    for sym in sorted(exps):
        for e in exps[sym]:
            por_id.setdefault(str(e["id"]), e)
            alvos[str(e["id"])].add(sel[sym])
    for eid in sorted(por_id, key=lambda x: int(x) if x.isdigit() else 0):
        _experimento(ctx, eid, por_id[eid], sorted(alvos[eid]), pmid_do_doi)
    ctx.n["og_genes_consultados"] = len(sel)
    _doencas(ctx)


def _experimento(ctx: Contexto, eid: str, e: dict, hs: list[str], pmid_do_doi: dict[str, str]):
    g = ctx.g
    ident = f"OpenGenes:{eid}"
    efeito, fundo = EFEITO_OPENGENES.get((e.get("interventionResultForLifespan") or "").strip(), (None, None))
    if efeito is None:
        ctx.log.descarta(FONTE, ident, "resultado não é efeito no tempo de vida", e.get("interventionResultForLifespan") or "")
        return
    pmid = str(e.get("pmid") or "").strip() or pmid_do_doi.get((e.get("doi") or "").strip(), "")
    if not pmid:
        ctx.log.descarta(FONTE, ident, "experimento sem PMID (nem por DOI)", e.get("doi") or "")
        return
    org = ctx.organismo(FONTE, (e.get("modelOrganism") or "").strip())
    if org is None:
        ctx.log.descarta(FONTE, ident, "organismo fora da tabela", e.get("modelOrganism") or "")
        return
    if not e["metodos"]:
        ctx.log.descarta(FONTE, ident, "experimento sem método de intervenção")
        return
    if not str(e.get("pmid") or "").strip():
        ctx.n["og_exp_pmid_por_doi"] += 1
    if len(hs) > 1:
        ctx.n["og_exp_varios_genes"] += 1

    no = nn("exp", f"OpenGenes_{eid}")
    simbolos = "+".join(ctx.hgnc.simbolo[h] for h in hs)
    g.individuo(no, "GeneIntervention", f"{simbolos} in {e['modelOrganism'].strip()} ({ident})")
    g.add(no, lh("LifespanExperiment.sourceId"), lit(ident))
    g.add(no, lh("LifespanExperiment.effect"), lh(f"LifespanEffect.{efeito}"))
    media = e.get("lifespanMeanChangePercent")
    if media is None:
        media = e.get("lifespanMedianChangePercent")
    if media is not None:
        g.add(no, lh("LifespanExperiment.meanChangePercent"), dec(Decimal(str(media))))
    if e.get("lifespanMaxChangePercent") is not None:
        g.add(no, lh("LifespanExperiment.maxChangePercent"), dec(Decimal(str(e["lifespanMaxChangePercent"]))))
    if (e.get("organismLine") or "").strip():
        g.add(no, lh("LifespanExperiment.strain"), lit(e["organismLine"].strip()))
    for m in e["metodos"]:
        g.add(no, lh("GeneIntervention.interventionMethod"), lit(m))
    g.add(no, lh("GeneIntervention.background"), lh(f"LifespanBackground.{fundo}"))
    ctx.n[f"og_exp_{efeito}_{fundo}"] += 1
    for h in hs:
        g.add(no, lh("GeneIntervention.targetsGene"), ctx.gene(h))
    g.add(no, lh("LifespanExperiment.inTaxon"), org)
    g.add(no, lh("StudyEvidence.reportedIn"), ctx.estudo(pmid))
    g.add(no, lh("AgeingEvidence.recordedIn"), nn("res", FONTE))
    ctx.estudos[pmid]["fontes"].add(FONTE)
    ctx.n["og_experimentos"] += 1
    ctx.n[f"og_exp_{efeito}"] += 1


def _doencas(ctx: Contexto):
    """Doenças (DiseaseType, com código CID) ligadas diretamente aos genes do recorte
    por Gene.associatedWithDisease (2026-12-02; antes, relator DiseaseAssociation)."""
    g = ctx.g
    doencas = {}
    for h, it in sorted(ctx.og_por_hgnc.items()):
        if h not in ctx.recorte:
            continue
        for d in it.get("doencas", []):
            if not d["icdCode"] or not d["name"]:
                ctx.log.descarta(FONTE, f"{it['symbol']} doença {d['id']}", "doença sem nome ou código CID")
                continue
            doencas[d["id"]] = d
            g.add(ctx.gene(h), lh("Gene.associatedWithDisease"), nn("dis", f"OG_{d['id']}"))
            ctx.n["og_assoc_doenca"] += 1
    for did, d in sorted(doencas.items()):
        no = nn("dis", f"OG_{did}")
        g.individuo(no, "DiseaseType", d["name"])
        g.add(no, lh("DiseaseType.name"), lit(d["name"]))
        g.add(no, lh("DiseaseType.icdCode"), lit(d["icdCode"]))
    ctx.n["og_doencas"] = len(doencas)


# --------------------------------------------------------------------------
# Mudanças com a idade e síndromes progeroides (3.8b)
# --------------------------------------------------------------------------
def pesquisas(ctx: Contexto):
    info("Open Genes (mudanças com a idade e síndromes progeroides)...")
    sel = _simbolos_do_recorte(ctx)
    pes = apis.pesquisas_opengenes(set(sel), log=info, offline=ctx.offline)
    dois = {(r.get("doi") or "").strip() for v in pes.values() for lst in v.values() for r in lst
            if not str(r.get("pmid") or "").strip().isdigit() and (r.get("doi") or "").strip()}
    pmid_do_doi = apis.pmids_por_doi(dois, log=info, offline=ctx.offline)

    def pmid_de(r):
        p = str(r.get("pmid") or "").strip()
        if p and not p.isdigit():          # ex.: "39,5" (erro de digitação na fonte)
            ctx.log.descarta(FONTE, p, "PMID malformado (usado o DOI)", r.get("doi") or "")
            p = ""
        return p or pmid_do_doi.get((r.get("doi") or "").strip(), "")

    vistos = collections.Counter()
    for sym in sorted(pes):
        h = sel[sym]
        for r in pes[sym].get("ageRelatedChangesOfGene") or []:
            _mudanca_com_idade(ctx, sym, h, r, pmid_de, vistos)
        for r in pes[sym].get("geneAssociatedWithProgeriaSyndromes") or []:
            _sindrome_progeroide(ctx, sym, h, r, pmid_de, vistos)


def _mudanca_com_idade(ctx: Contexto, sym: str, h: str, r: dict, pmid_de, vistos):
    g = ctx.g
    # o registro não tem ID no Open Genes: hash do conteúdo (e do gene), não a posição
    hid = ctx.id_registro(FONTE, {"gene": sym, "tipo": "ageRelatedChange", **r}, vistos)
    ident = f"OpenGenes:{sym}:ageRelatedChange:{hid}"
    tipo = (r.get("changeType") or "").strip()
    direcao = "Increased" if tipo.startswith("increased") else ("Decreased" if tipo.startswith("decreased") else None)
    if direcao is None:
        ctx.log.descarta(FONTE, ident, "mudança sem direção", tipo)
        return
    pmid = pmid_de(r)
    if not pmid:
        ctx.log.descarta(FONTE, ident, "registro sem PMID (nem por DOI)", r.get("doi") or "")
        return
    org = ctx.organismo(FONTE, (r.get("modelOrganism") or "").strip())
    if org is None:
        ctx.log.descarta(FONTE, ident, "organismo fora da tabela", r.get("modelOrganism") or "")
        return
    amostra = (r.get("sample") or "").strip()
    if not amostra:
        ctx.log.descarta(FONTE, ident, "mudança sem amostra")
        return

    no = nn("agechg", f"OG_{slug(sym)}_{hid}")
    g.individuo(no, "AgeRelatedExpressionChange",
                f"{ctx.hgnc.simbolo[h]} {tipo} with age in {amostra} ({r['modelOrganism'].strip()})")
    g.add(no, lh("AgeRelatedExpressionChange.direction"), lh(f"ChangeDirection.{direcao}"))
    g.add(no, lh("AgeRelatedExpressionChange.changeType"), lit(tipo))
    if (r.get("expressionEvaluationBy") or "").strip():
        g.add(no, lh("AgeRelatedExpressionChange.measuredBy"), lit(r["expressionEvaluationBy"].strip()))
    g.add(no, lh("AgeRelatedExpressionChange.sample"), lit(amostra))
    g.add(no, lh("AgeRelatedExpressionChange.concernsGene"), ctx.gene(h))
    g.add(no, lh("AgeRelatedExpressionChange.inTaxon"), org)
    g.add(no, lh("StudyEvidence.reportedIn"), ctx.estudo(pmid))
    g.add(no, lh("AgeingEvidence.recordedIn"), nn("res", FONTE))
    ctx.estudos[pmid]["fontes"].add(FONTE)
    ctx.n["og_mudancas_idade"] += 1
    ctx.n[f"og_mudanca_{direcao}"] += 1
    ctx.genes_mudanca.add(h)


def _sindrome_progeroide(ctx: Contexto, sym: str, h: str, r: dict, pmid_de, vistos):
    g = ctx.g
    hid = ctx.id_registro(FONTE, {"gene": sym, "tipo": "progeria", **r}, vistos)
    ident = f"OpenGenes:{sym}:progeria:{hid}"
    sindrome = (r.get("progeriaSyndrome") or "").strip()
    pmid = pmid_de(r)
    if not sindrome or not pmid:
        ctx.log.descarta(FONTE, ident, "síndrome sem nome ou sem PMID (nem por DOI)", r.get("doi") or "")
        return

    no = nn("progeroid", f"OG_{slug(sym)}_{hid}")
    g.individuo(no, "ProgeroidSyndromeAssociation", f"{ctx.hgnc.simbolo[h]} ~ {sindrome}")
    g.add(no, lh("ProgeroidSyndromeAssociation.syndrome"), lit(sindrome))
    g.add(no, lh("ProgeroidSyndromeAssociation.concernsGene"), ctx.gene(h))
    g.add(no, lh("StudyEvidence.reportedIn"), ctx.estudo(pmid))
    g.add(no, lh("AgeingEvidence.recordedIn"), nn("res", FONTE))
    ctx.estudos[pmid]["fontes"].add(FONTE)
    ctx.n["og_progeroides"] += 1
    ctx.genes_progeroides.add(h)
