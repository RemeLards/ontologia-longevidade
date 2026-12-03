"""LongevityMap (PROBLEMAS_JUNCAO.md 3.2): cada registro vira uma LongevityAssociation.

Por registro:
  1. significância (significant / non-significant);
  2. correção de curadoria conhecida (tabelas/correcoes_longevitymap.tsv);
  3. população (tabelas/populacoes_longevitymap.tsv) e PMID;
  4. genes normalizados pela HGNC;
  5. rótulos de variante limpos (rótulo que é o próprio gene, rsIDs colados);
  6. detector de "alelo ligado ao gene errado" (só avisa no log);
  7. emissão: GenomeWideAssociation se o PMID está no GWAS Catalog, senão
     CandidateGeneAssociation.
As variantes sem rsID recebem gene (locatedIn) depois, em vep.py.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field

from ..config import DADOS, TABELAS, TRAIT_LM
from ..contexto import Contexto, no_variante
from ..log import info
from ..referencias import ler_tsv
from ..rdf import lh, lit, nn

FONTE = "LongevityMap"
SIGNIFICANCIA = {"significant": "Significant", "non-significant": "NotSignificant"}


@dataclass
class ResultadoLM:
    """O que a etapa do VEP precisa da LongevityMap."""
    rsids: set[str] = field(default_factory=set)
    # (chave da variante sem rsID, hgncId): registros de um gene só, onde o gene da
    # variante é conhecido
    var_local: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class _Estado:
    pops: dict[str, list[str]]           # rótulo na fonte -> populações
    pmids_gwas: set[str]                 # PMIDs presentes no GWAS Catalog (qualquer traço)
    res: ResultadoLM
    nomes_gene: set[str] = field(default_factory=set)
    correcoes_usadas: set[str] = field(default_factory=set)


def _lista(v: str) -> list[str]:
    return [x.strip() for x in v.split(",") if x.strip()]


def instanciar(ctx: Contexto) -> ResultadoLM:
    info("LongevityMap...")
    pops = {r["rotulo_original"]: [p.strip() for p in r["populacoes"].split("|")]
            for r in ler_tsv(TABELAS / "populacoes_longevitymap.tsv")}
    with open(DADOS / "hagr" / "longevity_genes" / "longevity.csv", encoding="utf-8", errors="replace") as f:
        linhas = list(csv.DictReader(f))
    ctx.n["lm_registros"] = len(linhas)
    est = _Estado(pops, _pmids_no_gwas_catalog(), ResultadoLM())

    for r in linhas:
        _registro(ctx, est, r)

    for rid in sorted(set(ctx.ref.correcoes_lm) - est.correcoes_usadas):
        ctx.log.descarta(FONTE, rid, "correção da tabela sem registro na fonte (revisar)")
    if ctx.n["lm_suspeitas"]:
        info(f"  aviso: {ctx.n['lm_suspeitas']} rótulo(s) de variante com cara de alelo de outro gene; "
             "ver log/descartes.tsv e, se for erro, tabelas/correcoes_longevitymap.tsv")
    _contar_nomes_de_gene(ctx, est.nomes_gene)
    ctx.n["lm_rsids"] = len(est.res.rsids)
    return est.res


def _pmids_no_gwas_catalog() -> set[str]:
    """Desenho do estudo (3.2c): é GWAS se o artigo está no GWAS Catalog (qualquer traço)."""
    with open(DADOS / "gwas" / "gwas-catalog-download-associations-alt-full.tsv", encoding="utf-8") as f:
        return {r["PUBMEDID"].strip() for r in csv.DictReader(f, delimiter="\t")}


# --------------------------------------------------------------------------
# Um registro
# --------------------------------------------------------------------------
def _registro(ctx: Contexto, est: _Estado, r: dict):
    rid = r["id"].strip()
    sig = r["Association"].strip().lower()
    if not sig:
        ctx.log.descarta(FONTE, rid, "sem significância")
        return
    significancia = SIGNIFICANCIA.get(sig)
    if significancia is None:
        ctx.log.descarta(FONTE, rid, "significância desconhecida", sig)
        return

    genes_brutos, variantes_brutas = _lista(r["Gene(s)"]), _lista(r["Variant(s)"])
    if rid in ctx.ref.correcoes_lm:
        est.correcoes_usadas.add(rid)
        genes_brutos, variantes_brutas = _aplicar_correcao(ctx, rid, r, genes_brutos, variantes_brutas)

    rotulo = r["Population"].strip()
    if rotulo not in est.pops:
        ctx.log.descarta(FONTE, rid, "população fora da tabela", rotulo)
        return
    pmid = r["PubMed"].strip()
    if not pmid.isdigit():
        ctx.log.descarta(FONTE, rid, "sem PMID", pmid)
        return

    est.nomes_gene.update(genes_brutos)
    hgncs = _genes(ctx, rid, genes_brutos)
    rotulos = _rotulos_de_variante(ctx, rid, variantes_brutas, genes_brutos, hgncs)
    if not hgncs and not rotulos:
        ctx.log.descarta(FONTE, rid, "registro sem elemento genômico", r["Gene(s)"])
        return
    detectar_suspeitas(ctx, rid, rotulos, hgncs)

    # só agora as variantes entram (registro descartado não deixa variante órfã)
    chaves = _registrar_variantes(ctx, rotulos, est.res.rsids)
    if len(genes_brutos) == 1 and len(hgncs) == 1:
        # variante sem rsID num registro de um gene só: posição conhecida
        est.res.var_local.extend((c, hgncs[0]) for c in chaves if c.startswith("lm:"))
    elif len(genes_brutos) > 1 and any(c.startswith("lm:") for c in chaves):
        ctx.n["lm_registros_par_ambiguo"] += 1

    desenho = "GenomeWideAssociation" if pmid in est.pmids_gwas else "CandidateGeneAssociation"
    _emitir(ctx, rid, desenho, significancia, hgncs, chaves, pmid, est.pops[rotulo])


def _aplicar_correcao(ctx: Contexto, rid: str, r: dict, genes: list[str], variantes: list[str]):
    """Erros de curadoria conhecidos (alelo ligado ao gene errado): aplicados só se oo
    registro ainda tem os valores da tabela (PROBLEMAS_JUNCAO.md 3.2)."""
    corr = ctx.ref.correcoes_lm[rid]
    if set(genes) == corr["genes_fonte"] and set(variantes) == corr["variantes_fonte"]:
        ctx.log.descarta(FONTE, rid, "erro de curadoria corrigido (correcoes_longevitymap.tsv)",
                         f"{r['Variant(s)']} / {r['Gene(s)']} -> {', '.join(corr['variantes'])} / "
                         f"{', '.join(corr['genes'])}: {corr['motivo']}")
        ctx.n["lm_corrigidos"] += 1
        return list(corr["genes"]), list(corr["variantes"])
    ctx.log.descarta(FONTE, rid, "correção da tabela NÃO aplicada: o registro mudou na fonte (revisar)",
                     f"fonte: {r['Variant(s)']} / {r['Gene(s)']}")
    return genes, variantes


def _genes(ctx: Contexto, rid: str, genes_brutos: list[str]) -> list[str]:
    """Nomes de gene da fonte -> hgncIds (sem repetição, na ordem da fonte)."""
    hgncs = []
    for s in genes_brutos:
        h = ctx.normaliza(FONTE, s)
        if h:
            hgncs.append(h)
        else:
            ctx.log.descarta(FONTE, rid, "gene sem hgncId", s)
    return list(dict.fromkeys(hgncs))


def _rotulos_de_variante(ctx: Contexto, rid: str, variantes_brutas: list[str],
                         genes_brutos: list[str], hgncs: list[str]) -> list[str]:
    """Campo "Variant(s)" -> rótulos de variante de verdade."""
    rotulos = []
    brutos_up = {s.upper() for s in genes_brutos}
    for t in variantes_brutas:
        if t.upper() in brutos_up:          # "variante = nome do gene" -> só gene
            ctx.n["lm_variante_eh_gene"] += 1
            continue
        # o rótulo é o símbolo atual ou um símbolo ANTERIOR de um gene do registro
        # (IL8 no CXCL8, C12orf44 no ATG101) -> só gene. Apelido não conta: é por
        # apelido que um alelo vira outro gene (E4 é apelido do UBE4B); esses casos
        # ficam para o detector (detectar_suspeitas)
        h_t, metodo = ctx.hgnc.resolver(t)
        if h_t in hgncs and metodo in ("simbolo_atual", "simbolo_anterior"):
            ctx.n["lm_variante_eh_gene"] += 1
            ctx.log.descarta(FONTE, rid, "variante é o símbolo antigo do gene (só gene)", f"{t} = {ctx.hgnc.simbolo[h_t]}")
            continue
        if re.fullmatch(r"(rs\d+){2,}", t):  # rsIDs colados (rs3918188rs3918226)
            partes = re.findall(r"rs\d+", t)
            ctx.log.descarta(FONTE, rid, "rsIDs colados, separados", f"{t} -> {' '.join(partes)}")
        else:
            partes = [t]
        rotulos.extend(partes)
    return rotulos


def detectar_suspeitas(ctx: Contexto, rid: str, rotulos: list[str], hgncs: list[str]):
    """Detector do erro "alelo ligado ao gene errado" (PROBLEMAS_JUNCAO.md 3.2): o curador
    procurou o nome do alelo e achou outro gene. Não muda o dado; avisa no log para
    revisão (e, sendo erro, entrada nova em tabelas/correcoes_longevitymap.tsv).
    Sinais, para cada rótulo sem rsID e cada gene do registro:
      - o rótulo é apelido ou símbolo anterior do gene (E3 no DLD, E4 no UBE4B);
      - o rótulo aparece como palavra no nome do gene (E2 em "...transacylase E2", DBT);
      - o rótulo é um alelo X*n e X é outro gene (ADA*2 registrado no ADA2).
    """
    hgnc = ctx.hgnc
    for L in rotulos:
        if re.fullmatch(r"rs\d+", L):
            continue
        for h in hgncs:
            motivo = None
            if L.upper() in hgnc.apelidos[h]:
                motivo = "rótulo é apelido do gene"
            elif len(L) >= 2 and re.search(r"[A-Za-z]", L) and \
                    re.search(r"(?<![\w-])" + re.escape(L) + r"(?![\w-])", hgnc.nome.get(h, "")):
                motivo = "rótulo está no nome do gene"
            else:
                m = re.fullmatch(r"([A-Za-z0-9-]+)\*\w+", L)
                if m:
                    x = m.group(1)
                    s = hgnc.simbolo[h].upper()
                    mesmo = x.upper() in (s, s.removeprefix("HLA-")) or x.upper() in hgnc.apelidos[h]
                    if not mesmo and hgnc.resolver(x)[0] not in (None, h):
                        motivo = f"rótulo é alelo de outro gene ({x})"
            if motivo:
                ctx.n["lm_suspeitas"] += 1
                ctx.log.descarta(FONTE, rid, "SUSPEITA: alelo ligado ao gene errado? (revisar; dado mantido)",
                                 f"{L} no {hgnc.simbolo[h]}: {motivo}")


def _registrar_variantes(ctx: Contexto, rotulos: list[str], rsids: set[str]) -> list[str]:
    """Rótulos -> chaves de variante (rsNNN ou lm:<rótulo>), já registradas no contexto."""
    chaves = []
    for p in rotulos:
        if re.fullmatch(r"rs\d+", p):
            chaves.append(p)
            ctx.variante(p, p, p)
            rsids.add(p)
        else:
            chave = "lm:" + p
            chaves.append(chave)
            ctx.variante(chave, None, p)
    return list(dict.fromkeys(chaves))


def _emitir(ctx: Contexto, rid: str, desenho: str, significancia: str, hgncs: list[str],
            chaves: list[str], pmid: str, populacoes: list[str]):
    g = ctx.g
    a = nn("assoc", f"LM_{rid}")
    ctx.n[f"lm_{desenho}"] += 1
    g.individuo(a, desenho, f"LongevityMap {rid}")
    g.add(a, lh("LongevityAssociation.sourceId"), lit(rid))
    g.add(a, lh("LongevityAssociation.significance"), lh(f"Significance.{significancia}"))
    g.add(a, lh("LongevityAssociation.trait"), lit(TRAIT_LM))
    for h in hgncs:
        g.add(a, lh("LongevityAssociation.evaluatesElement"), ctx.gene(h))
        ctx.genes_lm.add(h)
    for c in chaves:
        g.add(a, lh("LongevityAssociation.evaluatesElement"), no_variante(c))
    g.add(a, lh("StudyEvidence.reportedIn"), ctx.estudo(pmid))
    for p in populacoes:
        g.add(a, lh("LongevityAssociation.observedIn"), ctx.coorte(f"PMID_{pmid}", p, pmid))
    g.add(a, lh("AgeingEvidence.recordedIn"), nn("res", FONTE))
    ctx.estudos[pmid]["fontes"].add(FONTE)
    ctx.n["lm_associacoes"] += 1
    ctx.n[f"lm_{significancia}"] += 1
    tipo = "gene+variante" if hgncs and chaves else ("só gene" if hgncs else "só variante")
    ctx.n[f"lm_{tipo}"] += 1


def _contar_nomes_de_gene(ctx: Contexto, nomes_gene: set[str]):
    metodo = {s: ctx.log.normalizacao.get((FONTE, s), ("", "")) for s in nomes_gene}
    ctx.n["lm_nomes_gene"] = len(nomes_gene)
    ctx.n["lm_nomes_gene_resolvidos"] = sum(1 for h, _ in metodo.values() if h)
    ctx.n["lm_nomes_gene_nao_atuais"] = sum(1 for _, m in metodo.values() if m != "simbolo_atual")
    ctx.n["lm_nomes_gene_resolvidos_hgnc"] = sum(1 for _, m in metodo.values() if m in ("simbolo_anterior", "alias"))
