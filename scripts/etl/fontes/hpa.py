"""Human Protein Atlas: expressão dos genes do recorte.

  tipos_celulares  rna_single_cell_type.tsv -> GeneExpression (nCPM >= 1), tipo celular
                   mapeado para a CL por tabelas/hpa_cl.tsv (PROBLEMAS_JUNCAO.md 3.5)
  tecidos          rna_tissue_consensus.tsv -> TissueExpression (nTPM >= 1), tecido
                   mapeado para a UBERON por tabelas/hpa_uberon.tsv (3.8)
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from ..config import DADOS, TABELAS
from ..contexto import Contexto
from ..log import info
from ..rdf import dec, grupo_qc2, lh, nn, sem_dois_pontos, slug
from ..referencias import ler_tsv

LIMIAR = Decimal(1)


def tipos_celulares(ctx: Contexto):
    info("HPA (expressão por tipo celular)...")
    mapa = {r["tipo_hpa"]: r for r in ler_tsv(TABELAS / "hpa_cl.tsv")}
    g = ctx.g
    sem_mapa = set()
    for h, tipo, v in _linhas_do_recorte(ctx, "HPA", DADOS / "hpa" / "rna_single_cell_type.tsv", "hpa_linhas"):
        if v < LIMIAR:
            ctx.n["hpa_recorte_abaixo_1"] += 1
            continue
        m = mapa.get(tipo)
        if m is None:
            sem_mapa.add(tipo)
            continue
        cl = m["cl_id"]
        ctx.celulas.add(cl)
        grupo = grupo_qc2("hpa", h in ctx.qc2)
        e = nn("expr", f"{sem_dois_pontos(h)}_{slug(tipo)}")
        g.individuo(e, "GeneExpression", f"{ctx.hgnc.simbolo[h]} in {tipo} (HPA)", grupo)
        g.add(e, lh("GeneExpression.nCPM"), dec(v), grupo)
        g.add(e, lh("GeneExpression.expressesGene"), ctx.gene(h), grupo)
        g.add(e, lh("GeneExpression.inCell"), nn("cell", sem_dois_pontos(cl)), grupo)
        g.add(e, lh("GeneExpression.measuredIn"), nn("res", "HPA"), grupo)
        ctx.n["hpa_expressoes"] += 1
    for t in sorted(sem_mapa):
        ctx.log.descarta("HPA", t, "tipo celular fora da tabela HPA->CL")


def tecidos(ctx: Contexto):
    info("HPA (expressão por tecido)...")
    mapa = {r["tecido_hpa"]: r for r in ler_tsv(TABELAS / "hpa_uberon.tsv")}
    g = ctx.g
    sem_mapa = set()
    for h, tecido, v in _linhas_do_recorte(ctx, "HPA_tissue", DADOS / "hpa" / "rna_tissue_consensus.tsv", "hpat_linhas"):
        if v < LIMIAR:
            continue
        m = mapa.get(tecido)
        if m is None:
            sem_mapa.add(tecido)
            continue
        u = m["uberon_id"]
        ctx.tecidos[u] = m["uberon_nome"]
        grupo = grupo_qc2("hpat", h in ctx.qc2)
        e = nn("texpr", f"{sem_dois_pontos(h)}_{slug(tecido)}")
        g.individuo(e, "TissueExpression", f"{ctx.hgnc.simbolo[h]} in {tecido} (HPA)", grupo)
        g.add(e, lh("TissueExpression.nTPM"), dec(v), grupo)
        g.add(e, lh("TissueExpression.expressesGene"), ctx.gene(h), grupo)
        g.add(e, lh("TissueExpression.inTissue"), nn("tissue", sem_dois_pontos(u)), grupo)
        g.add(e, lh("TissueExpression.measuredIn"), nn("res", "HPA_tissue"), grupo)
        ctx.n["hpat_expressoes"] += 1
    for t in sorted(sem_mapa):
        ctx.log.descarta("HPA_tissue", t, "tecido fora da tabela HPA->UBERON")


def _linhas_do_recorte(ctx: Contexto, fonte: str, caminho: Path, contador: str):
    """(hgncId, tipo celular ou tecido, valor) das linhas de genes do recorte."""
    ens_no_arquivo = _ensembl_do_arquivo(caminho)
    outro_locus: set[str] = set()
    with open(caminho, encoding="utf-8") as f:
        next(f)
        for l in f:
            ens, sim, onde, valor = l.rstrip("\n").split("\t")
            ctx.n[contador] += 1
            h = _gene(ctx, fonte, ens, sim, ens_no_arquivo, outro_locus)
            if h is None or h not in ctx.recorte:
                continue
            yield h, onde, Decimal(valor)


def _ensembl_do_arquivo(caminho: Path) -> set[str]:
    with open(caminho, encoding="utf-8") as f:
        next(f)
        return {l.split("\t", 1)[0] for l in f}


def _gene(ctx: Contexto, fonte: str, ens: str, sim: str, ens_no_arquivo: set[str], outro_locus: set[str]) -> str | None:
    """Gene de uma linha do HPA. Pelo Ensembl; se a HGNC não conhece o Ensembl ID, pelo
    símbolo, mas só quando o Ensembl ID que a HGNC dá ao gene não está no arquivo (ID
    antigo). Senão a linha é de outro locus com o mesmo nome (ex.: ENSG00000277196,
    segunda cópia do PRODH) e o valor cairia em cima do gene da HGNC."""
    h = ctx.hgnc.por_ensembl.get(ens)
    if h is not None:
        return h
    h, _ = ctx.hgnc.resolver(sim)
    if h is not None and ctx.hgnc.ensembl_de.get(h) in ens_no_arquivo:
        if h in ctx.recorte and ens not in outro_locus:
            outro_locus.add(ens)
            ctx.log.descarta(fonte, ens, "Ensembl sem hgncId com o símbolo de outro gene (outro locus; fora)",
                             f"{sim} = {ctx.hgnc.ensembl_de[h]} na HGNC")
        return None
    return h
