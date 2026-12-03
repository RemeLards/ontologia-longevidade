"""GWAS Catalog (PROBLEMAS_JUNCAO.md 3.2b): associações com traços de longevidade viram
GenomeWideAssociation.

  - filtro por traço: algum de TRAITS_GWAS e nenhum de TRAITS_EXCLUIDOS;
  - população e tamanho da coorte: arquivo de ancestralidade, estágio "initial"
    (estudos sem ancestralidade: tabelas/populacoes_gwas_nr.tsv);
  - variantes: rsID (o atual, se foi fundido) ou rótulo; soType pelo CONTEXT e
    locatedIn pelos genes sobrepostos (SNP_GENE_IDS);
  - significância pelo p-valor: <= 5e-8 Significant, senão Suggestive.
"""
from __future__ import annotations

import collections
import csv
import re
from decimal import Decimal, InvalidOperation

from ..config import DADOS, GWAS_LIMIAR, TABELAS, TRAITS_EXCLUIDOS, TRAITS_GWAS
from ..contexto import Contexto, no_variante
from ..log import info
from ..rdf import dec, lh, lit, nn, slug
from ..referencias import ler_tsv

FONTE = "GWAS"
ARQ_ASSOCIACOES = DADOS / "gwas" / "gwas-catalog-download-associations-alt-full.tsv"
ARQ_ANCESTRALIDADE = DADOS / "gwas" / "gwas-catalog-ancestry.tsv"


def instanciar(ctx: Contexto):
    info("GWAS Catalog (filtro de longevidade)...")
    sel = _associacoes_de_longevidade()
    gcsts = {r["STUDY ACCESSION"] for r in sel}
    populacoes, tamanho = _populacoes(ctx, gcsts)
    for r in sel:
        _associacao(ctx, r, populacoes, tamanho)
    ctx.n["gwas_gcst"] = len(gcsts)
    ctx.n["gwas_pmids"] = len({r["PUBMEDID"] for r in sel})


def _associacoes_de_longevidade() -> list[dict]:
    """Linhas do catálogo com traço de longevidade; r["_uris"] = URIs dos traços."""
    manter = set(TRAITS_GWAS)
    sel = []
    with open(ARQ_ASSOCIACOES, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            uris = [u.strip() for u in r["MAPPED_TRAIT_URI"].split(",") if u.strip()]
            ids = {u.rsplit("/", 1)[-1] for u in uris}
            if ids & manter and not ids & TRAITS_EXCLUIDOS:
                r["_uris"] = uris
                sel.append(r)
    return sel


def _populacoes(ctx: Contexto, gcsts: set[str]):
    """-> (GCST -> [rótulos de população], função (GCST, população) -> tamanho ou None).

    Rótulo: "categoria ancestral (países de recrutamento)". Tamanho da coorte: soma de
    NUMBER OF INDIVIDUALS das linhas do estágio initial com a mesma população (grupos
    disjuntos da mesma análise); se alguma linha não tem número, fica sem tamanho."""
    nr = {r["gcst"]: r["populacao"] for r in ler_tsv(TABELAS / "populacoes_gwas_nr.tsv")}
    anc = collections.defaultdict(list)
    tamanho: dict[tuple[str, str], int] = collections.Counter()
    sem_n: set[tuple[str, str]] = set()
    total_n: dict[str, int] = collections.Counter()
    with open(ARQ_ANCESTRALIDADE, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["STUDY ACCESSION"] not in gcsts or r["STAGE"] != "initial":
                continue
            gc = r["STUDY ACCESSION"]
            # "INDIVDUALS" (sic) é o nome da coluna no arquivo do catálogo
            n_txt = (r.get("NUMBER OF INDIVDUALS") or r.get("NUMBER OF INDIVIDUALS") or "").strip()
            n = int(n_txt) if n_txt.isdigit() else None
            if n is not None:
                total_n[gc] += n
            cat = r["BROAD ANCESTRAL CATEGORY"].strip()
            paises = [p.strip() for p in r["COUNTRY OF RECRUITMENT"].split(",") if p.strip() and p.strip() != "NR"]
            if cat in ("", "NR"):
                continue
            rot = f"{cat} ({', '.join(paises)})" if paises else cat
            if rot not in anc[gc]:
                anc[gc].append(rot)
            if n is None:
                sem_n.add((gc, rot))
            else:
                tamanho[(gc, rot)] += n
    for gc in gcsts:
        if not anc.get(gc) and gc in nr:
            anc[gc] = [nr[gc]]     # Framingham: a população vem do artigo, o N do catálogo
            if total_n.get(gc):
                tamanho[(gc, nr[gc])] = total_n[gc]
            ctx.n["gwas_estudos_pop_derivada"] += 1

    def tam(gc: str, pop: str) -> int | None:
        return None if (gc, pop) in sem_n or (gc, pop) not in tamanho else tamanho[(gc, pop)]
    return anc, tam


def _variantes(ctx: Contexto, r: dict, gc: str, snps: str) -> list[str]:
    """Campo SNPS (separado por ";" ou " x ") -> chaves de variante, já registradas."""
    chaves = []
    for s in [s.strip() for s in re.split(r";| x ", snps) if s.strip()]:
        if re.fullmatch(r"rs\d+", s):
            rs = s
            if r["MERGED"] == "1" and r["SNP_ID_CURRENT"].strip():
                rs = "rs" + r["SNP_ID_CURRENT"].strip()
                ctx.log.descarta(FONTE, f"{gc}:{s}", "rsID fundido, usado o atual", rs)
            ctx.variante(rs, rs, rs)
            chaves.append(rs)
        else:
            chave = "gwas:" + s
            ctx.variante(chave, None, s)
            chaves.append(chave)
            ctx.n["gwas_variante_sem_rs"] += 1
    return chaves


def _anotar_variantes(ctx: Contexto, r: dict, chaves: list[str], gc: str, snps: str):
    """soType (CONTEXT, pelo nome do termo na SO) e locatedIn (SNP_GENE_IDS, Ensembl)."""
    for c in chaves:
        v = ctx.variantes[c]
        for contexto in [x.strip() for x in r["CONTEXT"].split(";") if x.strip()]:
            if contexto in ctx.ref.so_por_nome:
                v["so"].add(ctx.ref.so_por_nome[contexto])
            else:
                ctx.log.descarta(FONTE, f"{gc}:{snps}", "CONTEXT fora da SO", contexto)
        for ens in [x.strip() for x in r["SNP_GENE_IDS"].split(",") if x.strip()]:
            h = ctx.hgnc.por_ensembl.get(ens)
            if h:
                v["genes"].add(h)
            else:
                ctx.log.descarta(FONTE, f"{gc}:{snps}", "gene sobreposto sem hgncId (locatedIn)", ens)


def _associacao(ctx: Contexto, r: dict, populacoes: dict[str, list[str]], tamanho):
    gc = r["STUDY ACCESSION"]
    snps = r["SNPS"].strip()
    idf = f"{gc}:{snps}"
    if not populacoes.get(gc):
        ctx.log.descarta(FONTE, idf, "estudo sem população")
        return
    chaves = _variantes(ctx, r, gc, snps)
    _anotar_variantes(ctx, r, chaves, gc, snps)

    # associação com vários traços: recebe o primeiro traço de longevidade listado
    trait = next(u for u in r["_uris"] if u.rsplit("/", 1)[-1] in TRAITS_GWAS)
    if len(r["_uris"]) > 1:
        ctx.n["gwas_varios_traits"] += 1
    try:
        pval = Decimal(r["P-VALUE"].strip())
    except InvalidOperation:
        # sem p-valor não há como dizer a significância (o atributo é [1])
        ctx.log.descarta(FONTE, idf, "p-valor ilegível (sem significância)", r["P-VALUE"])
        return
    significancia = "Significant" if pval <= GWAS_LIMIAR else "Suggestive"
    pmid = r["PUBMEDID"].strip()

    g = ctx.g
    a = nn("assoc", f"GWAS_{gc}_{slug(snps)}")
    g.individuo(a, "GenomeWideAssociation", f"GWAS {idf}")
    g.add(a, lh("LongevityAssociation.sourceId"), lit(idf))
    g.add(a, lh("LongevityAssociation.significance"), lh(f"Significance.{significancia}"))
    g.add(a, lh("LongevityAssociation.trait"), lit(trait))
    g.add(a, lh("LongevityAssociation.pValue"), dec(pval))
    for c in chaves:
        g.add(a, lh("LongevityAssociation.evaluatesElement"), no_variante(c))
    g.add(a, lh("StudyEvidence.reportedIn"), ctx.estudo(pmid))
    for p in populacoes[gc]:
        g.add(a, lh("LongevityAssociation.observedIn"), ctx.coorte(gc, p, pmid, tamanho(gc, p)))
    g.add(a, lh("AgeingEvidence.recordedIn"), nn("res", FONTE))
    ctx.estudos[pmid]["fontes"].add(FONTE)
    ctx.publicacoes[pmid]["titulo_fonte"] = r["STUDY"].strip()   # reserva, se o PubMed não tiver título
    ctx.n[f"gwas_{significancia}"] += 1
    ctx.n["gwas_associacoes"] += 1
    if any(u.endswith("EFO_0007796") for u in r["_uris"]):
        ctx.n["gwas_parental"] += 1
