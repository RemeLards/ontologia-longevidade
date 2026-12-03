"""Dados de referência: HGNC (normalização de genes), ontologias OBO e tabelas manuais."""
from __future__ import annotations

import collections
import csv
from dataclasses import dataclass
from pathlib import Path

from .config import DADOS, OBO, TABELAS
from .log import info

csv.field_size_limit(10 ** 9)


def ler_tsv(caminho: Path) -> list[dict]:
    with open(caminho, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


# --------------------------------------------------------------------------
# HGNC: normalização de genes (PROBLEMAS_JUNCAO.md 3.1)
# --------------------------------------------------------------------------
class HGNC:
    """Índices do hgnc_complete_set (só genes Approved). Todo gene do grafo é um hgncId."""

    def __init__(self, caminho: Path):
        self.simbolo: dict[str, str] = {}      # hgncId -> símbolo aprovado
        self.nome: dict[str, str] = {}         # hgncId -> nome aprovado
        self.ensembl_de: dict[str, str] = {}   # hgncId -> Ensembl
        self.apelidos = collections.defaultdict(set)   # hgncId -> símbolos anteriores e apelidos
        self.por_simbolo: dict[str, str] = {}
        self.por_entrez: dict[str, str] = {}
        self.por_ensembl: dict[str, str] = {}
        self.por_uniprot = collections.defaultdict(set)
        self.por_rnacentral = collections.defaultdict(set)
        self.por_anterior = collections.defaultdict(set)
        self.por_alias = collections.defaultdict(set)

        def lista(v: str) -> list[str]:
            return [x.strip() for x in v.strip('"').split("|") if x.strip()]

        with open(caminho, encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                if r["status"] != "Approved":
                    continue
                h = r["hgnc_id"]
                self.simbolo[h] = r["symbol"]
                self.nome[h] = r["name"]
                self.por_simbolo[r["symbol"].upper()] = h
                if r["entrez_id"]:
                    self.por_entrez[r["entrez_id"]] = h
                if r["ensembl_gene_id"]:
                    self.por_ensembl[r["ensembl_gene_id"]] = h
                    self.ensembl_de[h] = r["ensembl_gene_id"]
                for u in lista(r["uniprot_ids"]):
                    self.por_uniprot[u].add(h)
                for u in lista(r["rna_central_id"]):
                    self.por_rnacentral[u].add(h)
                for s in lista(r["prev_symbol"]):
                    self.por_anterior[s.upper()].add(h)
                    self.apelidos[h].add(s.upper())
                for s in lista(r["alias_symbol"]):
                    self.por_alias[s.upper()].add(h)
                    self.apelidos[h].add(s.upper())

    def resolver(self, simbolo: str | None = None, entrez: str | None = None):
        """-> (hgncId, método) ou (None, motivo). Ordem: Entrez, símbolo atual,
        símbolo anterior (se único), alias (se único)."""
        if entrez and entrez in self.por_entrez:
            return self.por_entrez[entrez], "entrez"
        if not simbolo:
            return None, "sem símbolo"
        s = simbolo.strip().upper()
        if s in self.por_simbolo:
            return self.por_simbolo[s], "simbolo_atual"
        ant = self.por_anterior.get(s, set())
        if len(ant) == 1:
            return next(iter(ant)), "simbolo_anterior"
        if len(ant) > 1:
            return None, f"símbolo anterior ambíguo ({len(ant)} genes)"
        ali = self.por_alias.get(s, set())
        if len(ali) == 1:
            return next(iter(ali)), "alias"
        if len(ali) > 1:
            return None, f"alias ambíguo ({len(ali)} genes)"
        return None, "símbolo desconhecido na HGNC"


# --------------------------------------------------------------------------
# OBO (GO, CL, SO)
# --------------------------------------------------------------------------
def ler_obo(caminho: Path, relacoes=("part_of",)):
    """-> (termos, alt_ids). termos: id -> {"id", "nome", "ns", "obs", "pais"}, com os
    pais por is_a e pelas relações pedidas. alt_ids: id alternativo -> id principal."""
    termos, alt = {}, {}
    cur = None
    with open(caminho, encoding="utf-8") as f:
        for l in f:
            l = l.rstrip("\n")
            if l.startswith("["):
                cur = {"pais": set(), "obs": False} if l == "[Term]" else None
                continue
            if cur is None or not l:
                continue
            chave, _, valor = l.partition(": ")
            if chave == "id":
                cur["id"] = valor
                termos[valor] = cur
            elif chave == "name":
                cur["nome"] = valor
            elif chave == "namespace":
                cur["ns"] = valor
            elif chave == "is_obsolete" and valor == "true":
                cur["obs"] = True
            elif chave == "alt_id":
                alt[valor] = cur["id"]
            elif chave == "is_a":
                cur["pais"].add(valor.split()[0])
            elif chave == "relationship":
                rel, alvo = valor.split()[:2]
                if rel in relacoes:
                    cur["pais"].add(alvo)
    return termos, alt


# --------------------------------------------------------------------------
# Tudo junto
# --------------------------------------------------------------------------
@dataclass
class Referencias:
    hgnc: HGNC
    go: dict                 # GO:x -> termo
    go_alt: dict             # alt_id -> GO:x
    cl: dict                 # CL:x -> termo
    so_por_nome: dict        # nome do termo SO -> SO:x (GWAS e VEP dão a consequência pelo nome)
    organismos: dict         # (fonte, nome na fonte) -> linha de tabelas/organismos.tsv
    correcoes_lm: dict       # id do registro -> correção (tabelas/correcoes_longevitymap.tsv)


def carregar_referencias() -> Referencias:
    info("HGNC e ontologias...")
    hgnc = HGNC(DADOS / "hgnc" / "hgnc_complete_set.txt")
    go, go_alt = ler_obo(OBO / "go-basic.obo")
    cl, _ = ler_obo(OBO / "cl-basic.obo")
    so, _ = ler_obo(OBO / "so.obo")
    so_por_nome = {t["nome"]: tid for tid, t in so.items() if "nome" in t and not t["obs"]}
    organismos = {(r["fonte"], r["nome_na_fonte"]): r for r in ler_tsv(TABELAS / "organismos.tsv")}

    def lista(v):
        return [x.strip() for x in v.split(",") if x.strip()]

    correcoes_lm = {
        r["id"]: {"genes_fonte": set(lista(r["genes_fonte"])), "variantes_fonte": set(lista(r["variantes_fonte"])),
                  "genes": lista(r["genes_corrigidos"]), "variantes": lista(r["variantes_corrigidas"]),
                  "motivo": r["motivo"]}
        for r in ler_tsv(TABELAS / "correcoes_longevitymap.tsv")}
    return Referencias(hgnc, go, go_alt, cl, so_por_nome, organismos, correcoes_lm)
