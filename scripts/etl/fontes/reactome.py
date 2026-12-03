"""Reactome (PROBLEMAS_JUNCAO.md 3.8): vias dos produtos dos genes do recorte.

Também em duas fases, como o GAF:
  extrair  emite as Pathway (as usadas e seus ancestrais, com subpathwayOf) e guarda
           as participações; registra os produtos em ctx.produtos
  emitir   PathwayParticipation, depois da cadeia molecular (o participante é o nó
           do produto)
"""
from __future__ import annotations

import collections
import re
from dataclasses import dataclass

from ..config import DADOS
from ..contexto import Contexto
from ..log import info
from ..rdf import grupo_qc2, lh, lit, nn
from .molecular import CadeiaMolecular

FONTE = "Reactome"


@dataclass
class ParticipacoesReactome:
    participacoes: dict[tuple, bool]   # (produto, via, evidência) -> True
    nomes: dict[str, str]          # id da via -> nome


def extrair(ctx: Contexto) -> ParticipacoesReactome:
    info("Reactome (vias dos produtos dos genes do recorte)...")
    R = DADOS / "reactome"
    nomes = _vias_humanas(R / "ReactomePathways.txt")
    pais = _pais(R / "ReactomePathwaysRelation.txt", nomes)
    part = _participacoes(ctx, R / "UniProt2Reactome.txt", nomes)

    usadas = {k[1] for k in part}
    vias = _com_ancestrais(usadas, pais)
    g = ctx.g
    for v in sorted(vias):
        no = nn("pway", v)
        g.individuo(no, "Pathway", nomes[v])
        g.add(no, lh("Pathway.reactomeId"), lit(v))
        for pai in sorted(pais.get(v, ())):
            g.add(no, lh("Pathway.subpathwayOf"), nn("pway", pai))
    ctx.n["reactome_linhas"] = len(part)
    ctx.n["reactome_vias_usadas"] = len(usadas)
    ctx.n["reactome_vias"] = len(vias)
    ctx.n["reactome_genes"] = len({h for (prod, _, _) in part for h in ctx.produtos[prod] if h in ctx.recorte})
    return ParticipacoesReactome(part, nomes)


def _vias_humanas(caminho) -> dict[str, str]:
    nomes = {}
    with open(caminho, encoding="utf-8") as f:
        for l in f:
            pid, nome, esp = l.rstrip("\n").split("\t")
            if esp == "Homo sapiens":
                nomes[pid] = nome
    return nomes


def _pais(caminho, nomes: dict[str, str]) -> dict[str, set[str]]:
    pais = collections.defaultdict(set)
    with open(caminho, encoding="utf-8") as f:
        for l in f:
            pai, filho = l.rstrip("\n").split("\t")
            if pai in nomes and filho in nomes:
                pais[filho].add(pai)
    return pais


def _participacoes(ctx: Contexto, caminho, nomes: dict[str, str]) -> dict[tuple, bool]:
    """(produto, via, evidência) dos produtos humanos de genes do recorte. Um dict (e não
    um set) para manter a ordem do arquivo."""
    part = {}
    with open(caminho, encoding="utf-8") as f:
        for l in f:
            col = l.rstrip("\n").split("\t")
            if col[5] != "Homo sapiens":
                continue
            acc = col[0].split("-")[0]
            hs = ctx.hgnc.por_uniprot.get(acc, set())
            if not hs & ctx.recorte:
                continue
            if col[1] not in nomes:
                ctx.log.descarta(FONTE, f"{acc} {col[1]}", "via ausente do ReactomePathways.txt")
                continue
            forma = col[0] if re.fullmatch(re.escape(acc) + r"-\d+", col[0]) else ""
            prod = ("UniProt", acc, forma)
            ctx.produtos[prod] |= hs
            part[(prod, col[1], col[4])] = True
    return part


def _com_ancestrais(usadas: set[str], pais: dict[str, set[str]]) -> set[str]:
    vias, pilha = set(), list(usadas)
    while pilha:
        v = pilha.pop()
        if v not in vias:
            vias.add(v)
            pilha.extend(pais.get(v, ()))
    return vias


def emitir(ctx: Contexto, reac: ParticipacoesReactome, mol: CadeiaMolecular):
    g = ctx.g
    feitas = set()
    for (prod, v, ev) in sorted(reac.participacoes):
        alvo = mol.alvo(prod)
        if alvo is None:
            ctx.log.descarta(FONTE, f"{'-'.join(x for x in prod[1:] if x)} {v}",
                             "produto sem transcrito no Ensembl (participação fora)")
            continue
        pid = alvo.value.rsplit("/", 1)[-1]
        if (pid, v, ev) in feitas:      # duas formas que caem no mesmo nó
            continue
        feitas.add((pid, v, ev))
        grupo = grupo_qc2("reactome", ctx.produtos[prod] & ctx.qc2)
        no = nn("ppart", f"{pid}_{v}_{ev}")
        g.individuo(no, "PathwayParticipation", f"{mol.rotulos.get(alvo.value, pid)} in {reac.nomes[v]}", grupo)
        g.add(no, lh("PathwayParticipation.evidenceCode"), lit(ev), grupo)
        g.add(no, lh("PathwayParticipation.participant"), alvo, grupo)
        g.add(no, lh("PathwayParticipation.inPathway"), nn("pway", v), grupo)
        g.add(no, lh("PathwayParticipation.recordedIn"), nn("res", FONTE), grupo)
    ctx.n["reactome_participacoes"] = len(feitas)
