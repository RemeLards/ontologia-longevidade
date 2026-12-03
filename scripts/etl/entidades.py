"""Emissão das entidades compartilhadas, registradas no Contexto pelas fontes.

Cada uma é emitida uma vez, no fim, com tudo o que as fontes juntaram sobre ela (ex.:
uma variante citada pela LongevityMap e pelo GWAS, com soType e locatedIn das duas).
A ordem das funções em pipeline.py importa: genes por último entre os que citam genes,
táxons depois dos genes (o táxon humano entra por eles).
"""
from __future__ import annotations

from decimal import Decimal

from . import apis
from .config import TAXON_HUMANO
from .contexto import Contexto, no_variante
from .log import info
from .rdf import TIPO, dec, lh, lit, nn, sem_dois_pontos


def variantes(ctx: Contexto):
    g = ctx.g
    for chave, v in ctx.variantes.items():
        no = no_variante(chave)
        desc = sorted(v["descricoes"])
        g.individuo(no, "Variant", v["rs"] or desc[0])
        # Origem: LongevityMap e GWAS Catalog só têm variantes humanas (GRCh38), e o
        # locatedIn vai para genes humanos (HGNC); a redefinição exige isso da HumanVariant.
        g.add(no, TIPO, lh("HumanVariant"))
        for sub in (v["alteracao"], v["consequencia"]):     # subkinds (fontes/variacao.py)
            if sub:
                g.add(no, TIPO, lh(sub))
        if v["rs"]:
            g.add(no, lh("Variant.rsId"), lit(v["rs"]))
        for d in desc:
            g.add(no, lh("Variant.sourceLabel"), lit(d))
        for so in sorted(v["so"]):
            g.add(no, lh("Variant.soType"), lit(so))
        for h in sorted(v["genes"]):
            g.add(no, lh("Variant.locatedIn"), ctx.gene(h))
        if v["genes"]:
            ctx.n["variantes_com_gene"] += 1
        if v["rs"]:
            ctx.n["variantes_rs"] += 1


def tipos_celulares(ctx: Contexto):
    """CellType (citados pelo GAF, occurs_in, e pelo HPA), com o nome da CL."""
    g = ctx.g
    for cl in sorted(ctx.celulas):
        t = ctx.ref.cl.get(cl)
        if t is None or t["obs"]:
            ctx.log.descarta("CL", cl, "termo CL ausente/obsoleto no cl-basic (instanciado mesmo assim)")
        c = nn("cell", sem_dois_pontos(cl))
        g.individuo(c, "CellType", (t or {}).get("nome"))
        g.add(c, lh("CellType.clId"), lit(cl))


def estudos(ctx: Contexto):
    """Publicações (PMID e título), os estudos que elas descrevem (só os que alguma
    evidência relata), as coortes que participaram deles e as populações."""
    g = ctx.g
    pmids = set(ctx.publicacoes)
    info(f"PubMed ({len(pmids)} publicações, {len(ctx.estudos)} estudos)...")
    titulos = apis.titulos_pubmed(pmids, log=info, offline=ctx.offline)
    for p in sorted(pmids, key=int):
        titulo = titulos.get(p) or ctx.publicacoes[p]["titulo_fonte"]
        if not titulo:
            titulo = f"PMID:{p}"
            ctx.log.descarta("PubMed", p, "sem título no PubMed (título = PMID)")
        pub = nn("pub", f"PMID_{p}")
        g.individuo(pub, "Publication", titulo)
        g.add(pub, lh("Publication.title"), lit(titulo))
        g.add(pub, lh("Publication.pubmedId"), lit(p))
        if p in ctx.estudos:
            no = nn("study", f"PMID_{p}")
            g.individuo(no, "Study", f"Study reported in PMID {p}")
            g.add(pub, lh("Publication.describes"), no)
            for f in sorted(ctx.estudos[p]["fontes"]):   # relata: derivado dos relatores
                g.add(nn("res", f), lh("Dataset.reports"), no)
    for c in sorted(ctx.coortes.values(), key=lambda c: c["no"].value):
        no = c["no"]
        g.individuo(no, "Cohort", c["nome"])
        g.add(no, lh("Cohort.name"), lit(c["nome"]))
        if c["tamanho"]:
            g.add(no, lh("Cohort.size"), dec(Decimal(c["tamanho"])))
            ctx.n["coortes_com_tamanho"] += 1
        g.add(no, lh("Cohort.participatedIn"), nn("study", f"PMID_{c['pmid']}"))
        g.add(no, lh("Cohort.recruitedFrom"), ctx.populacao(c["pop"]))
    for nome, no in sorted(ctx.populacoes.items()):
        g.individuo(no, "Population", nome)
        g.add(no, lh("Population.name"), lit(nome))


def genes(ctx: Contexto):
    """Genes humanos (HGNC), com o táxon Homo sapiens (Gene ofTaxon [1])."""
    g = ctx.g
    humano = nn("taxon", sem_dois_pontos(TAXON_HUMANO))
    if ctx.genes:
        ctx.organismos[TAXON_HUMANO] = "Homo sapiens"
    for h in sorted(ctx.genes):
        no = nn("gene", sem_dois_pontos(h))
        s = ctx.hgnc.simbolo[h]
        g.individuo(no, "HumanGene", s)
        g.add(no, lh("Gene.symbol"), lit(s))
        g.add(no, lh("HumanGene.hgncId"), lit(h))
        g.add(no, lh("Gene.ofTaxon"), humano)


def tecidos_e_taxons(ctx: Contexto):
    g = ctx.g
    for u, nome in sorted(ctx.tecidos.items()):
        no = nn("tissue", sem_dois_pontos(u))
        g.individuo(no, "Tissue", nome)
        g.add(no, lh("Tissue.uberonId"), lit(u))
    for t, nome in sorted(ctx.organismos.items()):
        no = nn("taxon", sem_dois_pontos(t))
        g.individuo(no, "Taxon", nome)
        g.add(no, lh("Taxon.taxonId"), lit(t))
        g.add(no, lh("Taxon.name"), lit(nome))
