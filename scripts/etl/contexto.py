"""Estado compartilhado entre as etapas do ETL.

Cada fonte (etl/fontes/) recebe o Contexto e escreve triplas em ctx.g. Entidades que
várias fontes citam (genes, variantes, estudos, publicações, coortes, populações,
táxons, tecidos e tipos celulares) não são emitidas por quem as cita: as fontes só as
*registram* aqui, pelos métodos abaixo, e etl/entidades.py emite cada uma uma vez,
no fim, com tudo o que se juntou sobre ela.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

import pyoxigraph as ox

from .log import Log
from .rdf import Grafo, curto, nn, sem_dois_pontos, slug
from .referencias import Referencias


def no_variante(chave: str) -> ox.NamedNode:
    """Nó da variante: var:rsNNN, ou var:<fonte>_<rótulo>_<hash> se não tem rsID."""
    if re.fullmatch(r"rs\d+", chave):
        return nn("var", chave)
    fonte, _, nome = chave.partition(":")
    return nn("var", f"{fonte}_{slug(nome)}_{curto(chave)[:6]}")


class Contexto:
    def __init__(self, ref: Referencias, offline: bool, fontes_recorte: list[str], saida: Path):
        self.ref = ref
        self.hgnc = ref.hgnc
        self.offline = offline
        self.fontes_recorte = fontes_recorte
        self.saida = saida

        self.g = Grafo()
        self.log = Log()
        self.n = collections.Counter()          # números para o relatório
        self.n["hgnc_genes"] = len(self.hgnc.simbolo)

        # Entidades compartilhadas, emitidas no fim (etl/entidades.py)
        self.genes: set[str] = set()                    # hgncIds citados por alguma tripla
        self.variantes: dict[str, dict] = {}            # chave -> {rs, descricoes, so, genes}
        self.estudos: dict[str, dict] = collections.defaultdict(lambda: {"fontes": set()})          # PMID
        self.publicacoes: dict[str, dict] = collections.defaultdict(lambda: {"titulo_fonte": ""})   # PMID
        self.coortes: dict[str, dict] = {}              # IRI -> {no, pop, pmid, nome, tamanho}
        self.populacoes: dict[str, ox.NamedNode] = {}   # nome -> nó
        self.organismos: dict[str, str] = {}            # taxonId -> nome científico
        self.tecidos: dict[str, str] = {}               # uberonId -> nome
        self.celulas: set[str] = set()                  # CL ids

        # Genes de cada fonte (para o recorte e o relatório)
        self.genes_lm: set[str] = set()
        self.genes_genage: set[str] = set()
        self.genes_cellage: set[str] = set()
        self.genes_mudanca: set[str] = set()
        self.genes_progeroides: set[str] = set()
        self.og_por_hgnc: dict[str, dict] = {}          # gene -> registro do Open Genes

        # Definidos em definir_recorte()
        self.recorte: set[str] = set()
        self.qc2: set[str] = set()

        # Produtos gênicos citados pelo GAF e pelo Reactome: (base, acesso, forma) -> genes.
        # Resolvidos em nós (isoforma, cadeia, transcrito) por etl/fontes/molecular.py
        self.produtos: dict[tuple[str, str, str], set[str]] = collections.defaultdict(set)

    # ---------------- recorte
    def definir_recorte(self):
        """Genes do recorte: a união dos genes das fontes de --recorte (padrão: LongevityMap e
        GenAge). As fontes grandes (GAF, HPA, Reactome, HCOP, UniProt/Ensembl e as fichas do
        Open Genes) entram só para esses genes. CellAge e DrugAge entram inteiras sempre (são
        pequenas e curadas); um gene da CellAge fora do recorte fica sem anotações, expressão,
        vias e ortólogos (contado no relatório).
        QC2 = LongevityMap ∩ GenAge: os genes cujos dados volumosos vão para a amostra."""
        por_fonte = {"longevitymap": self.genes_lm, "genage": self.genes_genage,
                     "cellage": self.genes_cellage, "opengenes": set(self.og_por_hgnc)}
        self.recorte = set().union(*(por_fonte[f] for f in self.fontes_recorte))
        self.qc2 = self.genes_lm & self.genes_genage
        self.n["genes_cellage_fora_recorte"] = len(self.genes_cellage - self.recorte)

    # ---------------- genes
    def gene(self, hgnc: str) -> ox.NamedNode:
        """Nó do gene humano; registra o gene para ser emitido no fim."""
        self.genes.add(hgnc)
        return nn("gene", sem_dois_pontos(hgnc))

    def normaliza(self, fonte: str, simbolo: str | None, entrez: str | None = None) -> str | None:
        """Símbolo (e Entrez) da fonte -> hgncId ou None; anota em log/normalizacao_genes.tsv."""
        h, metodo = self.hgnc.resolver(simbolo, entrez)
        self.log.normalizacao[(fonte, simbolo or f"entrez:{entrez}")] = (h or "", metodo)
        return h

    # ---------------- variantes
    def variante(self, chave: str, rs: str | None, descricao: str) -> ox.NamedNode:
        v = self.variantes.setdefault(chave, {"rs": rs, "descricoes": set(), "so": set(), "genes": set(),
                                              "alteracao": None, "consequencia": None})
        v["descricoes"].add(descricao)
        return no_variante(chave)

    # ---------------- organismos e populações
    def organismo(self, fonte: str, nome: str) -> ox.NamedNode | None:
        """Nome do organismo na fonte -> nó do táxon (tabela organismos.tsv) ou None."""
        r = self.ref.organismos.get((fonte, nome))
        if not r or not r["taxon_id"]:
            return None
        self.organismos[r["taxon_id"]] = r["nome_cientifico"]
        return nn("taxon", sem_dois_pontos(r["taxon_id"]))

    def populacao(self, nome: str) -> ox.NamedNode:
        if nome not in self.populacoes:
            self.populacoes[nome] = nn("pop", slug(nome))
        return self.populacoes[nome]

    # ---------------- publicações, estudos e coortes
    def publicacao(self, pmid: str) -> ox.NamedNode:
        """Publicação (artigo ou revisão) pelo PMID; os títulos vêm do PubMed no fim."""
        self.publicacoes[pmid]  # cria
        return nn("pub", f"PMID_{pmid}")

    def estudo(self, pmid: str) -> ox.NamedNode:
        """Estudo relatado num artigo (um por PMID); cria também a publicação que o descreve."""
        self.estudos[pmid]  # cria
        self.publicacao(pmid)
        return nn("study", f"PMID_{pmid}")

    def coorte(self, chave: str, pop: str, pmid: str, tamanho: int | None = None) -> ox.NamedNode:
        """Coorte: as pessoas de uma população que participaram de um estudo (pesquisa.tonto).
        chave: o estudo como a fonte o identifica (LongevityMap: PMID_x; GWAS: a análise GCST)."""
        no = nn("cohort", f"{chave}_{slug(pop)}")
        self.coortes.setdefault(no.value, {"no": no, "pop": pop, "pmid": pmid, "tamanho": tamanho,
                                           "nome": f"{pop}, {chave.replace('PMID_', 'PMID ')}"})
        self.populacao(pop)
        self.estudo(pmid)
        return no

    # ---------------- identificadores
    def id_registro(self, fonte: str, campos: dict, vistos: collections.Counter) -> str:
        """Identificador estável de um registro que não tem ID na fonte (DrugAge, CellAge,
        pesquisas do Open Genes): hash do conteúdo (todos os campos, pela ordem dos nomes),
        não a posição. Linha inserida ou removida na fonte não muda os outros IRIs; se a
        fonte corrigir o registro, ele vira outro (como acontece com um ID de verdade).
        Repetição exata na fonte ganha sufixo -2, -3... (e vai para o log)."""
        base = curto(*(f"{k}={json.dumps(v, sort_keys=True, ensure_ascii=False)}" for k, v in sorted(campos.items())))
        vistos[base] += 1
        if vistos[base] > 1:
            self.log.descarta(fonte, base, "registro repetido na fonte (mantido à parte, com sufixo)", f"ocorrência {vistos[base]}")
            return f"{base}-{vistos[base]}"
        return base
