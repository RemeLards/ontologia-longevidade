"""GO Annotations, GAF (PROBLEMAS_JUNCAO.md 3.4): anotações de processo biológico dos
produtos dos genes do recorte.

Em duas fases, porque a anotação aponta para o produto (isoforma, cadeia ou
transcrito; M2), que só existe depois da cadeia molecular (molecular.py):
  extrair  filtra o GAF e junta as anotações por (produto, termo, evidência, referência);
           registra os produtos em ctx.produtos
  emitir   cria os BiologicalProcess (com ancestrais) e as FunctionalAnnotation
Entre as duas, medir_m4 calcula as medições do M4 (3.4b) para o relatório.
"""
from __future__ import annotations

import collections
import gzip
import re
from dataclasses import dataclass

import pyoxigraph as ox

from ..config import DADOS, EVIDENCIAS_EXPERIMENTAIS
from ..contexto import Contexto
from ..log import info
from ..rdf import curto, grupo_qc2, lh, lit, nn, sem_dois_pontos
from .molecular import CadeiaMolecular

FONTE = "GAF"


@dataclass
class AnotacoesGAF:
    # (produto, termo GO, evidência, referência) -> {"cl": {CL ids de occurs_in}}
    anotacoes: dict[tuple, dict]
    processos: set[str]      # termos GO anotados + ancestrais em biological_process


# --------------------------------------------------------------------------
# Extração
# --------------------------------------------------------------------------
def extrair(ctx: Contexto) -> AnotacoesGAF:
    info("GAF (anotações GO de processo)...")
    c = ctx.n
    anot: dict[tuple, dict] = {}
    with gzip.open(DADOS / "go" / "goa_human.gaf.gz", "rt", encoding="utf-8") as f:
        for l in f:
            if l.startswith("!"):
                continue
            col = l.rstrip("\n").split("\t")
            if col[8] != "P":
                continue
            c["gaf_linhas_P"] += 1
            if not _passa_filtros(c, col):
                continue
            prod, hs = _produto_e_genes(ctx, col)
            if prod is None:
                c["gaf_fora_tipo_produto"] += 1
                continue
            if not hs:
                c["gaf_sem_hgnc"] += 1
                continue
            c["gaf_linhas_filtradas"] += 1
            if not hs & ctx.recorte:
                continue
            c["gaf_linhas_recorte"] += 1
            go = ctx.ref.go_alt.get(col[4], col[4])
            t = ctx.ref.go.get(go)
            if t is None or t["obs"] or t.get("ns") != "biological_process":
                ctx.log.descarta(FONTE, f"{col[1]} {col[4]}", "termo GO ausente/obsoleto no go-basic")
                continue
            a = anot.setdefault((prod, go, col[6], col[5]), {"cl": set()})
            ctx.produtos[prod] |= hs
            for m in re.finditer(r"occurs_in\((CL:\d+)\)", col[15]):
                a["cl"].add(m.group(1))
    c["gaf_anotacoes"] = len(anot)
    processos = _processos_com_ancestrais(ctx, {k[1] for k in anot})
    return AnotacoesGAF(anot, processos)


def _passa_filtros(c: collections.Counter, col: list[str]) -> bool:
    """Fica: sem NOT, qualificador involved_in, evidência diferente de ND, produto que não
    é complexo (ComplexPortal). Cada exclusão é contada para o relatório."""
    if col[3].startswith("NOT"):
        c["gaf_fora_NOT"] += 1
    elif col[3] != "involved_in":
        c["gaf_fora_upstream"] += 1
    elif col[6] == "ND":
        c["gaf_fora_ND"] += 1
    elif col[0] == "ComplexPortal":
        c["gaf_fora_complexo"] += 1
    else:
        return True
    return False


def _produto_e_genes(ctx: Contexto, col: list[str]):
    """-> ((base, acesso, forma), genes) ou (None, None) se não é proteína nem RNA.

    A anotação é do produto (M2). A forma vem da coluna 17: isoforma (P05067-2) ou
    cadeia (PRO_...); vazia = isoforma canônica (resolvida em molecular.py). Os genes,
    pela HGNC (uniprot_ids, rna_central_id; símbolo como último recurso), servem só para
    o recorte e o M4: no grafo, o gene vem pela cadeia molecular (7.1)."""
    hgnc = ctx.hgnc
    if col[0] == "UniProtKB":
        acc = col[1].split("-")[0]
        forma = col[16].strip().removeprefix("UniProtKB:") if len(col) > 16 else ""
        if forma.startswith(acc + "-PRO_"):
            forma = forma[len(acc) + 1:]
        elif not re.fullmatch(re.escape(acc) + r"-\d+", forma):
            forma = ""
        prod = ("UniProt", acc, forma)
        hs = set(hgnc.por_uniprot.get(acc, set()))
    elif col[0] == "RNAcentral":
        prod = ("RNAcentral", col[1].split("_")[0], "")
        hs = set(hgnc.por_rnacentral.get(prod[1], set()))
    else:
        return None, None
    if not hs:
        h, _ = hgnc.resolver(col[2])
        if h:
            hs = {h}
    return prod, hs


def _processos_com_ancestrais(ctx: Contexto, usados: set[str]) -> set[str]:
    """Termos usados + ancestrais (is_a, part_of) dentro de biological_process, para a
    hierarquia subprocessOf ficar completa."""
    go = ctx.ref.go
    processos: set[str] = set()
    pilha = list(usados)
    while pilha:
        t = pilha.pop()
        if t in processos:
            continue
        processos.add(t)
        for p in go[t]["pais"]:
            if go.get(p, {}).get("ns") == "biological_process" and not go[p]["obs"]:
                pilha.append(p)
    ctx.n["go_termos_usados"] = len(usados)
    ctx.n["go_processos"] = len(processos)
    return processos


# --------------------------------------------------------------------------
# Medições do M4 (3.4b): quanto das anotações diz em que célula o processo ocorre
# --------------------------------------------------------------------------
def medir_m4(ctx: Contexto, gaf: AnotacoesGAF) -> dict[str, int]:
    anot, qc2, produtos = gaf.anotacoes, ctx.qc2, ctx.produtos
    organismo = _descendentes(ctx, ["GO:0032501", "GO:0007568"])   # multicellular organismal process, aging
    com_cl = [k for k, a in anot.items() if a["cl"]]
    org = [k for k in anot if k[1] in organismo]

    def padrao(k):                     # evidência experimental ou IBA
        return k[2] in EVIDENCIAS_EXPERIMENTAIS or k[2] == "IBA"

    def genes(ks):                     # genes da QC2 alcançados pelas anotações ks
        return {h for k in ks for h in produtos[k[0]] if h in qc2}

    qc2_anot = [k for k in anot if produtos[k[0]] & qc2]
    return {
        "anotacoes_recorte": len(anot),
        "anotacoes_com_cl": len(com_cl),
        "anotacoes_qc2": len(qc2_anot),
        "anotacoes_qc2_com_cl": sum(1 for k in qc2_anot if anot[k]["cl"]),
        "genes_qc2": len(qc2),
        "genes_qc2_com_cl": len(genes(com_cl)),
        "anotacoes_processo_organismo": len(org),
        "anotacoes_processo_organismo_com_cl": sum(1 for k in org if anot[k]["cl"]),
        "genes_qc3_todas": len(genes(anot)),
        "genes_qc3_so_com_cl": len(genes(com_cl)),
        "genes_qc3_padrao": len(genes(k for k in anot if padrao(k))),
        "genes_qc3_padrao_so_com_cl": len(genes(k for k in com_cl if padrao(k))),
    }


def _descendentes(ctx: Contexto, raizes: list[str]) -> set[str]:
    filhos = collections.defaultdict(set)
    for t, d in ctx.ref.go.items():
        for p in d["pais"]:
            filhos[p].add(t)
    vistos: set[str] = set()
    pilha = list(raizes)
    while pilha:
        t = pilha.pop()
        if t in vistos:
            continue
        vistos.add(t)
        pilha.extend(filhos.get(t, ()))
    return vistos


# --------------------------------------------------------------------------
# Emissão
# --------------------------------------------------------------------------
def emitir(ctx: Contexto, gaf: AnotacoesGAF, mol: CadeiaMolecular):
    _emitir_processos(ctx, gaf.processos)
    anot = _por_alvo(ctx, gaf, mol)
    ctx.n["gaf_anotacoes_emitidas"] = len(anot)
    g = ctx.g
    for (alvo, go, ev, ref), a in sorted(anot.items(), key=lambda x: (x[0][0].value, *x[0][1:])):
        grupo = grupo_qc2("gaf", a["genes"] & ctx.qc2)
        pid = alvo.value.rsplit("/", 1)[-1]
        no = nn("annot", f"{pid}_{sem_dois_pontos(go)}_{curto(pid, go, ev, ref)[:8]}")
        g.individuo(no, "FunctionalAnnotation", f"{mol.rotulos.get(alvo.value, pid)} {go} {ev}", grupo)
        g.add(no, lh("FunctionalAnnotation.evidenceCode"), lit(ev), grupo)
        g.add(no, lh("FunctionalAnnotation.reference"), lit(ref), grupo)
        g.add(no, lh("FunctionalAnnotation.annotatesProduct"), alvo, grupo)
        g.add(no, lh("FunctionalAnnotation.inProcess"), nn("proc", sem_dois_pontos(go)), grupo)
        g.add(no, lh("FunctionalAnnotation.annotatedIn"), nn("res", FONTE), grupo)
        for cl in sorted(a["cl"]):
            g.add(no, lh("FunctionalAnnotation.occursIn"), nn("cell", sem_dois_pontos(cl)), grupo)
            ctx.celulas.add(cl)
        if ref.startswith("PMID:"):
            g.add(no, lh("FunctionalAnnotation.basedOn"), ctx.publicacao(ref[5:]), grupo)
            ctx.n["gaf_baseada_em_estudo"] += 1
        if isinstance(alvo, ox.NamedNode) and "-PRO_" in alvo.value:
            ctx.n["gaf_em_cadeia"] += 1
        elif a["col17"] and not mol.iso.get(pid, {}).get("canonica"):
            ctx.n["gaf_em_isoforma_nao_canonica"] += 1


def _emitir_processos(ctx: Contexto, processos: set[str]):
    g, go = ctx.g, ctx.ref.go
    for t in sorted(processos):
        p = nn("proc", sem_dois_pontos(t))
        g.individuo(p, "BiologicalProcess", go[t].get("nome"))
        g.add(p, lh("BiologicalProcess.goId"), lit(t))
        for pai in sorted(go[t]["pais"]):
            if pai in processos:
                g.add(p, lh("BiologicalProcess.subprocessOf"), nn("proc", sem_dois_pontos(pai)))


def _por_alvo(ctx: Contexto, gaf: AnotacoesGAF, mol: CadeiaMolecular) -> dict[tuple, dict]:
    """Troca o produto pelo nó que o representa. Duas chaves podem cair no mesmo nó
    (coluna 17 = isoforma canônica): são fundidas."""
    anot: dict[tuple, dict] = {}
    for (prod, go, ev, ref), a in sorted(gaf.anotacoes.items()):
        alvo = mol.alvo(prod)
        if alvo is None:
            ctx.log.descarta(FONTE, f"{'-'.join(x for x in prod[1:] if x)} {go}",
                             "produto sem transcrito no Ensembl (anotação fora)")
            continue
        b = anot.setdefault((alvo, go, ev, ref), {"cl": set(), "genes": set(), "col17": False})
        b["col17"] |= bool(re.fullmatch(r"[A-Z0-9]+-\d+", prod[2]))
        b["cl"] |= a["cl"]
        b["genes"] |= ctx.produtos[prod]
    return anot
