#!/usr/bin/env python3
"""Instancia a ontologia longevidadehumana com os dados das fontes.

Segue as regras de ontologia-tonto/src/PROBLEMAS_JUNCAO.md (seção 3) e
modulos/pesquisa/src/PROBLEMAS.md. Lê os arquivos baixados por baixar_dados.sh,
as tabelas manuais de tabelas/ e quatro APIs (PubMed, Ensembl VEP, Open Genes e
UniProt, com cache em dados/cache/).

Uso:
    .venv/bin/python scripts/instanciar.py            # tudo
    .venv/bin/python scripts/instanciar.py --offline  # sem rede: usa só o cache

Saídas (instancias/):
    longevidadehumana-instancias.ttl  indivíduos de todas as fontes (importa o modelo)
    longevidadehumana-amostra.ttl     recorte para o Protégé: GAF e HPA só dos genes da QC2
    catalog-v001.xml                  faz o Protégé achar o modelo no disco
    log/descartes.tsv                 tudo o que não entrou, com o motivo
    log/normalizacao_genes.tsv        símbolo de cada fonte -> hgncId, com o método
    relatorio.md                      números da instanciação e medições do M4
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pyoxigraph as ox

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fontes_externas  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados"
OBO = RAIZ / "ontologias-geneticas"
TABELAS = RAIZ / "tabelas"
SAIDA = RAIZ / "instancias"
MODELO_TTL = RAIZ / "ontologia-tonto" / "generated" / "longevidadehumana.ttl"

csv.field_size_limit(10 ** 9)

# --------------------------------------------------------------------------
# Vocabulário
# --------------------------------------------------------------------------
BASE = "https://remelards.github.io/ontologia-longevidade/"
LH = BASE + "longevidadehumana#"
MODELO_IRI = BASE + "longevidadehumana"
INST = BASE + "instancias/"
INST_IRI = BASE + "longevidadehumana-instancias"

RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
OWL = "http://www.w3.org/2002/07/owl#"
XSD = "http://www.w3.org/2001/XMLSchema#"
DCT = "http://purl.org/dc/terms/"

PREFIXOS = {
    "rdf": RDF, "rdfs": RDFS, "owl": OWL, "xsd": XSD, "dcterms": DCT,
    "lh": LH,
    "gene": INST + "gene/", "var": INST + "variant/", "proc": INST + "process/",
    "cell": INST + "celltype/", "study": INST + "study/", "pop": INST + "population/",
    "assoc": INST + "association/", "evid": INST + "evidence/", "annot": INST + "annotation/",
    "expr": INST + "expression/", "res": INST + "resource/", "org": INST + "organization/",
    "hallmark": INST + "hallmark/",
    "prot": INST + "protein/", "tx": INST + "transcript/", "pway": INST + "pathway/",
    "ppart": INST + "pathway-participation/", "taxon": INST + "organism/",
    "mgene": INST + "model-gene/", "ortho": INST + "orthology/", "exp": INST + "experiment/",
    "comp": INST + "compound/", "dis": INST + "disease/", "dassoc": INST + "disease-association/",
    "tissue": INST + "tissue/", "texpr": INST + "tissue-expression/", "senes": INST + "senescence/",
    "agechg": INST + "age-change/", "progeroid": INST + "progeroid/",
}

TRAIT_LM = "http://purl.obolibrary.org/obo/OBA_VT0005372"   # life span
# Traços de longevidade do GWAS (PROBLEMAS_JUNCAO.md 3.2b). EFO_0022597 (aging) NÃO
# entra sozinho: no download de 2026-11-30 ele cobre relógios epigenéticos, idade
# biológica e "eyeAge" (391 associações), que medem envelhecimento, não longevidade.
# Com ele fora, o recorte volta aos números documentados (708 / 49 / 28).
TRAITS_GWAS = ["EFO_0007796", "OBA_VT0005372", "EFO_0009762", "EFO_0005056"]
TRAITS_EXCLUIDOS = {"EFO_0008354", "EFO_0004703", "EFO_0004704", "EFO_0006527"}

EXPERIMENTAIS = {"EXP", "IDA", "IPI", "IMP", "IGI", "IEP", "HTP", "HDA", "HMP", "HGI", "HEP"}

MOTIVOS = {
    "functional": "Functional", "putative": "Putative", "mammal": "Mammal",
    "downstream": "Downstream", "upstream": "Upstream", "model": "Model",
    "cell": "Cell", "human_link": "HumanLink", "human": "Human",
}

# Recursos (Dataset / Ontology) e organizações (PROBLEMAS.md, "Fontes")
ORGANIZACOES = {
    "HAGR": "Human Ageing Genomic Resources (HAGR)",
    "NHGRI_EBI": "NHGRI-EBI",
    "HGNC": "HUGO Gene Nomenclature Committee (HGNC)",
    "GOC": "Gene Ontology Consortium",
    "OBO": "OBO Foundry",
    "HPA": "Human Protein Atlas",
    "EMBL_EBI": "EMBL-EBI",
    "OpenLongevity": "Open Longevity",
    "Reactome": "Reactome",
}
CONJUNTOS = {  # id: (nome, url, mantenedor)
    "LongevityMap": ("LongevityMap", "https://genomics.senescence.info/longevity/", "HAGR"),
    "GenAge": ("GenAge-Human", "https://genomics.senescence.info/genes/", "HAGR"),
    "GWAS": ("GWAS Catalog", "https://www.ebi.ac.uk/gwas/", "NHGRI_EBI"),
    "HGNC": ("HGNC", "https://www.genenames.org/", "HGNC"),
    "GAF": ("GO Annotations (GAF)", "https://current.geneontology.org/products/pages/downloads.html", "GOC"),
    "HPA": ("Human Protein Atlas (single cell type)", "https://www.proteinatlas.org/", "HPA"),
    "OpenGenes": ("Open Genes", "https://open-genes.com/", "OpenLongevity"),
    "Reactome": ("Reactome", "https://reactome.org/", "Reactome"),
    "HCOP": ("HCOP (HGNC Comparison of Orthology Predictions)", "https://www.genenames.org/tools/hcop/", "HGNC"),
    "DrugAge": ("DrugAge", "https://genomics.senescence.info/drugs/", "HAGR"),
    "CellAge": ("CellAge", "https://genomics.senescence.info/cells/", "HAGR"),
    "HPA_tissue": ("Human Protein Atlas (tissue consensus)", "https://www.proteinatlas.org/", "HPA"),
}
ONTOLOGIAS = {
    "GO": ("Gene Ontology", "https://geneontology.org/", "GOC"),
    "CL": ("Cell Ontology", "https://obofoundry.org/ontology/cl.html", "OBO"),
    "SO": ("Sequence Ontology", "https://obofoundry.org/ontology/so.html", "OBO"),
    "EFO": ("Experimental Factor Ontology", "https://www.ebi.ac.uk/efo/", "EMBL_EBI"),
    "UBERON": ("Uberon", "https://obofoundry.org/ontology/uberon.html", "OBO"),
}
# Usos reais de vocabulário. HPA -> CL não entra: o mapeamento é nosso.
USA_VOCABULARIO = [("GAF", "GO"), ("GAF", "CL"), ("GWAS", "EFO"), ("GWAS", "SO"), ("OpenGenes", "GO")]

# Hallmarks of aging: an expanding universe (López-Otín et al., Cell 2023; PMID 36599349).
# id: (nome no artigo, categoria). A ligação gene -> hallmark vem do Open Genes
# (PROBLEMAS_JUNCAO.md 3.3b, tabela tabelas/opengenes_hallmarks.tsv).
# Extensões (PROBLEMAS_JUNCAO.md 3.8)
HCOP_ESPECIES = {  # arquivo -> autoridade do ID do gene (coluna 10)
    "mouse": "MGI", "rat": "RGD", "zebrafish": "ZFIN", "fruitfly": "FlyBase",
    "c.elegans": "WormBase", "s.cerevisiae": "SGD",
}
HCOP_SUPORTE_MIN = 2     # nº mínimo de recursos que concordam. Com 3 (corte usual para
                         # vertebrados) caem FOXO1/FOXO3 -> daf-16 (2 recursos no verme)
EFEITO_OPENGENES = {
    "increases lifespan": "Increases",
    "increases lifespan in animals with decreased lifespans": "Increases",
    "decreases lifespan": "Decreases",
    "decreases lifespan in animals with increased lifespans": "Decreases",
    "no change": "NoEffect",
}
BOOLEANO = ox.NamedNode(XSD + "boolean")

HALLMARKS_PMID = "36599349"
HALLMARKS = {
    "GenomicInstability": ("genomic instability", "Primary"),
    "TelomereAttrition": ("telomere attrition", "Primary"),
    "EpigeneticAlterations": ("epigenetic alterations", "Primary"),
    "LossOfProteostasis": ("loss of proteostasis", "Primary"),
    "DisabledMacroautophagy": ("disabled macroautophagy", "Primary"),
    "DeregulatedNutrientSensing": ("deregulated nutrient-sensing", "Antagonistic"),
    "MitochondrialDysfunction": ("mitochondrial dysfunction", "Antagonistic"),
    "CellularSenescence": ("cellular senescence", "Antagonistic"),
    "StemCellExhaustion": ("stem cell exhaustion", "Integrative"),
    "AlteredIntercellularCommunication": ("altered intercellular communication", "Integrative"),
    "ChronicInflammation": ("chronic inflammation", "Integrative"),
    "Dysbiosis": ("dysbiosis", "Integrative"),
}


def nn(prefixo: str, local: str) -> ox.NamedNode:
    return ox.NamedNode(PREFIXOS[prefixo] + local)


def lh(nome: str) -> ox.NamedNode:
    return ox.NamedNode(LH + nome)


TIPO = ox.NamedNode(RDF + "type")
LABEL = ox.NamedNode(RDFS + "label")
NAMED = ox.NamedNode(OWL + "NamedIndividual")
DECIMAL = ox.NamedNode(XSD + "decimal")


def lit(v: str) -> ox.Literal:
    return ox.Literal(v)


def dec(v: Decimal) -> ox.Literal:
    s = format(v, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".") or "0"
    return ox.Literal(s, datatype=DECIMAL)


def slug(texto: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", texto).strip("_")
    return s or "x"


def curto(*partes: str) -> str:
    return hashlib.sha1("\x1f".join(partes).encode()).hexdigest()[:10]


# --------------------------------------------------------------------------
# Grafo e log
# --------------------------------------------------------------------------
class Grafo:
    """Triplas agrupadas por "grupo" para gerar o arquivo completo e a amostra."""

    def __init__(self):
        self.triplas: dict[str, list[ox.Triple]] = collections.defaultdict(list)
        self.tipos = collections.Counter()

    def add(self, s, p, o, grupo="base"):
        self.triplas[grupo].append(ox.Triple(s, p, o))

    def individuo(self, s, classe: str, rotulo: str | None = None, grupo="base"):
        self.add(s, TIPO, NAMED, grupo)
        self.add(s, TIPO, lh(classe), grupo)
        if rotulo:
            self.add(s, LABEL, lit(rotulo), grupo)
        self.tipos[classe] += 1


class Log:
    def __init__(self):
        self.descartes: list[tuple[str, str, str, str]] = []
        self.normalizacao: dict[tuple[str, str], tuple[str, str]] = {}
        self.contagem = collections.Counter()

    def descarta(self, fonte: str, ident: str, motivo: str, detalhe: str = ""):
        self.descartes.append((fonte, ident, motivo, detalhe))
        self.contagem[(fonte, motivo)] += 1


def br(n: int) -> str:
    """1234567 -> 1.234.567"""
    return f"{n:,}".replace(",", ".")


def info(msg: str):
    print(msg, flush=True)


# --------------------------------------------------------------------------
# HGNC: normalização de genes (PROBLEMAS_JUNCAO.md 3.1)
# --------------------------------------------------------------------------
class HGNC:
    def __init__(self, caminho: Path):
        self.simbolo: dict[str, str] = {}      # hgncId -> símbolo aprovado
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
                self.por_simbolo[r["symbol"].upper()] = h
                if r["entrez_id"]:
                    self.por_entrez[r["entrez_id"]] = h
                if r["ensembl_gene_id"]:
                    self.por_ensembl[r["ensembl_gene_id"]] = h
                for u in lista(r["uniprot_ids"]):
                    self.por_uniprot[u].add(h)
                for u in lista(r["rna_central_id"]):
                    self.por_rnacentral[u].add(h)
                for s in lista(r["prev_symbol"]):
                    self.por_anterior[s.upper()].add(h)
                for s in lista(r["alias_symbol"]):
                    self.por_alias[s.upper()].add(h)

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
# Leitura das tabelas manuais
# --------------------------------------------------------------------------
def ler_tsv(caminho: Path) -> list[dict]:
    with open(caminho, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


# --------------------------------------------------------------------------
# Instanciação
# --------------------------------------------------------------------------
class Instanciador:
    def __init__(self, offline: bool):
        self.offline = offline
        self.g = Grafo()
        self.log = Log()
        self.n = collections.Counter()          # números para o relatório
        self.genes: set[str] = set()            # hgncIds instanciados
        self.genes_lm: set[str] = set()
        self.genes_genage: set[str] = set()
        self.produtos: dict[tuple[str, str], set[str]] = collections.defaultdict(set)  # (classe, id) -> genes
        self.organismos: dict[str, str] = {}    # taxonId -> nome científico
        self.tecidos: dict[str, str] = {}       # uberonId -> nome
        self.og_por_hgnc: dict[str, dict] = {}  # gene -> registro do Open Genes
        self.genes_cellage: set[str] = set()
        self.genes_mudanca: set[str] = set()
        self.genes_progeroides: set[str] = set()
        self.variantes: dict[str, dict] = {}    # chave -> {rs, descricao, so, genes}
        self.estudos: dict[str, dict] = collections.defaultdict(lambda: {"pops": set(), "fontes": set(), "titulo_fonte": ""})
        self.populacoes: dict[str, ox.NamedNode] = {}
        self.celulas: set[str] = set()
        self.processos: set[str] = set()

    # ---------------- utilidades
    def gene(self, hgnc: str) -> ox.NamedNode:
        self.genes.add(hgnc)
        return nn("gene", hgnc.replace(":", "_"))

    def normaliza(self, fonte: str, simbolo: str | None, entrez: str | None = None):
        h, metodo = self.hgnc.resolver(simbolo, entrez)
        chave = (fonte, simbolo or f"entrez:{entrez}")
        self.log.normalizacao[chave] = (h or "", metodo)
        return h

    def variante(self, chave: str, rs: str | None, descricao: str) -> ox.NamedNode:
        v = self.variantes.setdefault(chave, {"rs": rs, "descricoes": set(), "so": set(), "genes": set(),
                                              "alteracao": None, "consequencia": None})
        v["descricoes"].add(descricao)
        return self._no_variante(chave)

    @staticmethod
    def _no_variante(chave: str) -> ox.NamedNode:
        if re.fullmatch(r"rs\d+", chave):
            return nn("var", chave)
        fonte, _, nome = chave.partition(":")
        return nn("var", f"{fonte}_{slug(nome)}_{curto(chave)[:6]}")

    def organismo(self, fonte: str, nome: str):
        """Nome do organismo na fonte -> nó (tabela organismos.tsv) ou None."""
        r = self.tab_organismos.get((fonte, nome))
        if not r or not r["taxon_id"]:
            return None
        self.organismos[r["taxon_id"]] = r["nome_cientifico"]
        return nn("taxon", r["taxon_id"].replace(":", "_"))

    def populacao(self, nome: str) -> ox.NamedNode:
        if nome not in self.populacoes:
            self.populacoes[nome] = nn("pop", slug(nome))
        return self.populacoes[nome]

    def estudo(self, pmid: str) -> ox.NamedNode:
        self.estudos[pmid]  # cria
        return nn("study", f"PMID_{pmid}")

    # ---------------- 0. carga de referência
    def carregar_referencias(self):
        info("HGNC e ontologias...")
        self.hgnc = HGNC(DADOS / "hgnc" / "hgnc_complete_set.txt")
        self.go, self.go_alt = ler_obo(OBO / "go-basic.obo")
        self.cl, _ = ler_obo(OBO / "cl-basic.obo")
        so, _ = ler_obo(OBO / "so.obo")
        self.so_por_nome = {t["nome"]: tid for tid, t in so.items() if "nome" in t and not t["obs"]}
        self.n["hgnc_genes"] = len(self.hgnc.simbolo)
        self.tab_organismos = {(r["fonte"], r["nome_na_fonte"]): r for r in ler_tsv(TABELAS / "organismos.tsv")}

    # ---------------- 1. recursos, organizações
    def recursos(self):
        g = self.g
        for oid, nome in ORGANIZACOES.items():
            o = nn("org", oid)
            g.individuo(o, "Organization", nome)
            g.add(o, lh("Organization.name"), lit(nome))
        for cid, (nome, url, org) in CONJUNTOS.items():
            c = nn("res", cid)
            g.individuo(c, "Dataset", nome)
            g.add(c, lh("Dataset.name"), lit(nome))
            g.add(c, lh("Dataset.url"), lit(url))
            g.add(c, lh("InformationResource.maintainedBy"), nn("org", org))
        for oid, (nome, url, org) in ONTOLOGIAS.items():
            o = nn("res", oid)
            g.individuo(o, "Ontology", nome)
            g.add(o, lh("Ontology.name"), lit(nome))
            g.add(o, lh("Ontology.url"), lit(url))
            g.add(o, lh("InformationResource.maintainedBy"), nn("org", org))
        for c, o in USA_VOCABULARIO:
            g.add(nn("res", c), lh("Dataset.usesVocabulary"), nn("res", o))

    # ---------------- 2. LongevityMap (3.2)
    def longevitymap(self):
        info("LongevityMap...")
        pops = {r["rotulo_original"]: [p.strip() for p in r["populacoes"].split("|")]
                for r in ler_tsv(TABELAS / "populacoes_longevitymap.tsv")}
        with open(DADOS / "hagr" / "longevity_genes" / "longevity.csv", encoding="utf-8", errors="replace") as f:
            linhas = list(csv.DictReader(f))
        self.n["lm_registros"] = len(linhas)
        fonte = nn("res", "LongevityMap")
        # desenho do estudo (3.2c): GWAS se o artigo está no GWAS Catalog (qualquer traço)
        self.pmids_gwas_catalogo = set()
        with open(DADOS / "gwas" / "gwas-catalog-download-associations-alt-full.tsv", encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                self.pmids_gwas_catalogo.add(r["PUBMEDID"].strip())
        nomes_gene = set()
        self.lm_rsids: set[str] = set()
        self.lm_var_local: list[tuple[str, str]] = []   # (chave variante, hgnc) por posição única
        for r in linhas:
            rid = r["id"].strip()
            sig = r["Association"].strip().lower()
            if not sig:
                self.log.descarta("LongevityMap", rid, "sem significância")
                continue
            significancia = {"significant": "Significant", "non-significant": "NotSignificant"}.get(sig)
            if significancia is None:
                self.log.descarta("LongevityMap", rid, "significância desconhecida", sig)
                continue
            genes_brutos = [x.strip() for x in r["Gene(s)"].split(",") if x.strip()]
            # Erro de curadoria da LongevityMap: os alelos do APOE (E2, E3, E4) foram ligados
            # aos genes que têm "E2/E3/E4" como apelido ou nome na HGNC (DBT, DLD, UBE4B).
            # 5 registros (PMIDs 24534555 e 24746514). Corrige para APOE, com o mesmo rótulo
            # de variante dos outros registros do APOE (E2/E3/E4).
            variantes_brutas = {x.strip() for x in r["Variant(s)"].split(",") if x.strip()}
            if variantes_brutas and variantes_brutas <= {"E2", "E3", "E4"} \
                    and set(genes_brutos) <= {"DBT", "DLD", "UBE4B"}:
                self.log.descarta("LongevityMap", rid, "alelo do APOE ligado a gene errado, corrigido para APOE",
                                  f"{r['Variant(s)']} / {r['Gene(s)']} -> E2/E3/E4 / APOE")
                genes_brutos = ["APOE"]
                r = {**r, "Variant(s)": "E2/E3/E4"}
            # Mesmo tipo de erro: o alelo ADA*2 (polimorfismo G22A, rs73598374, do gene ADA)
            # virou o gene ADA2 (antigo CECR1). Registro 242, PMID 20174870; o mesmo grupo
            # registra rs73598374 no ADA (PMID 21865054).
            if variantes_brutas == {"ADA*2"} and genes_brutos == ["ADA2"]:
                self.log.descarta("LongevityMap", rid, "alelo ADA*2 ligado ao gene ADA2, corrigido para ADA",
                                  f"{r['Variant(s)']} / {r['Gene(s)']} -> ADA*2 / ADA")
                genes_brutos = ["ADA"]
            nomes_gene.update(genes_brutos)
            hgncs = []
            for s in genes_brutos:
                h = self.normaliza("LongevityMap", s)
                if h:
                    hgncs.append(h)
                else:
                    self.log.descarta("LongevityMap", rid, "gene sem hgncId", s)
            # variantes
            chaves = []
            brutos_up = {s.upper() for s in genes_brutos}
            for t in [x.strip() for x in r["Variant(s)"].split(",") if x.strip()]:
                if t.upper() in brutos_up:          # "variante = nome do gene" -> só gene
                    self.n["lm_variante_eh_gene"] += 1
                    continue
                if re.fullmatch(r"(rs\d+){2,}", t):  # rsIDs colados (rs3918188rs3918226)
                    partes = re.findall(r"rs\d+", t)
                    self.log.descarta("LongevityMap", rid, "rsIDs colados, separados", f"{t} -> {' '.join(partes)}")
                else:
                    partes = [t]
                for p in partes:
                    if re.fullmatch(r"rs\d+", p):
                        chaves.append(p)
                        self.variante(p, p, p)
                        self.lm_rsids.add(p)
                    else:
                        chave = "lm:" + p
                        chaves.append(chave)
                        self.variante(chave, None, p)
            chaves = list(dict.fromkeys(chaves))
            hgncs = list(dict.fromkeys(hgncs))
            if not hgncs and not chaves:
                self.log.descarta("LongevityMap", rid, "registro sem elemento genômico", r["Gene(s)"])
                continue
            # variante sem rsID num registro de um gene só: posição conhecida
            if len(genes_brutos) == 1 and len(hgncs) == 1:
                for c in chaves:
                    if c.startswith("lm:"):
                        self.lm_var_local.append((c, hgncs[0]))
            elif len(genes_brutos) > 1 and any(c.startswith("lm:") for c in chaves):
                self.n["lm_registros_par_ambiguo"] += 1
            rotulo = r["Population"].strip()
            if rotulo not in pops:
                self.log.descarta("LongevityMap", rid, "população fora da tabela", rotulo)
                continue
            pmid = r["PubMed"].strip()
            a = nn("assoc", f"LM_{rid}")
            g = self.g
            desenho = "GenomeWideAssociation" if pmid in self.pmids_gwas_catalogo else "CandidateGeneAssociation"
            self.n[f"lm_{desenho}"] += 1
            g.individuo(a, desenho, f"LongevityMap {rid}")
            g.add(a, lh("LongevityAssociation.sourceId"), lit(rid))
            g.add(a, lh("LongevityAssociation.significance"), lh(f"Significance.{significancia}"))
            g.add(a, lh("LongevityAssociation.trait"), lit(TRAIT_LM))
            for h in hgncs:
                g.add(a, lh("LongevityAssociation.evaluatesElement"), self.gene(h))
                self.genes_lm.add(h)
            for c in chaves:
                g.add(a, lh("LongevityAssociation.evaluatesElement"), self._no_variante(c))
            g.add(a, lh("StudyEvidence.reportedIn"), self.estudo(pmid))
            for p in pops[rotulo]:
                g.add(a, lh("LongevityAssociation.observedIn"), self.populacao(p))
                self.estudos[pmid]["pops"].add(p)
            g.add(a, lh("AgeingEvidence.recordedIn"), fonte)
            self.estudos[pmid]["fontes"].add("LongevityMap")
            self.n["lm_associacoes"] += 1
            self.n[f"lm_{significancia}"] += 1
            tipo = "gene+variante" if hgncs and chaves else ("só gene" if hgncs else "só variante")
            self.n[f"lm_{tipo}"] += 1
        self.n["lm_nomes_gene"] = len(nomes_gene)
        resolvidos = {s for s in nomes_gene if self.log.normalizacao.get(("LongevityMap", s), ("",))[0]}
        self.n["lm_nomes_gene_resolvidos"] = len(resolvidos)
        self.n["lm_nomes_gene_nao_atuais"] = sum(
            1 for s in nomes_gene if self.log.normalizacao.get(("LongevityMap", s), ("", ""))[1] != "simbolo_atual")
        self.n["lm_nomes_gene_resolvidos_hgnc"] = sum(
            1 for s in nomes_gene if self.log.normalizacao.get(("LongevityMap", s), ("", ""))[1] in ("simbolo_anterior", "alias"))

    # ---------------- 3. GenAge (3.3)
    def genage(self):
        info("GenAge...")
        with open(DADOS / "hagr" / "human_genes" / "genage_human.csv", encoding="utf-8", errors="replace") as f:
            linhas = list(csv.DictReader(f))
        fonte = nn("res", "GenAge")
        for r in linhas:
            gid = r["GenAge ID"].strip()
            h = self.normaliza("GenAge", r["symbol"].strip(), r["entrez gene id"].strip())
            if not h:
                self.log.descarta("GenAge", gid, "gene sem hgncId", r["symbol"])
                continue
            motivos = []
            for m in [x.strip().lower() for x in r["why"].split(",") if x.strip()]:
                if m in MOTIVOS:
                    motivos.append(MOTIVOS[m])
                else:
                    self.log.descarta("GenAge", gid, "motivo desconhecido (ignorado)", m)
            if not motivos:
                self.log.descarta("GenAge", gid, "sem motivo válido")
                continue
            e = nn("evid", f"GenAge_{gid}")
            g = self.g
            g.individuo(e, "CuratorAssessment", f"GenAge {gid} ({r['symbol'].strip()})")
            g.add(e, lh("CuratorAssessment.sourceId"), lit(gid))
            for m in motivos:
                g.add(e, lh("CuratorAssessment.reason"), lh(f"GenAgeReason.{m}"))
            g.add(e, lh("CuratorAssessment.aboutGene"), self.gene(h))
            g.add(e, lh("AgeingEvidence.recordedIn"), fonte)
            self.genes_genage.add(h)
            self.n["genage_evidencias"] += 1
            if len(motivos) > 1:
                self.n["genage_varios_motivos"] += 1
            if r["symbol"].strip().upper() != self.hgnc.simbolo[h].upper():
                self.n["genage_simbolo_antigo"] += 1

    # ---------------- 3b. Hallmarks (3.3b)
    def hallmarks(self):
        info("Hallmarks do envelhecimento (Open Genes)...")
        g = self.g
        estudo = self.estudo(HALLMARKS_PMID)
        for hid, (nome, cat) in HALLMARKS.items():
            no = nn("hallmark", hid)
            g.individuo(no, "AgeingHallmark", nome)
            g.add(no, lh("AgeingHallmark.name"), lit(nome))
            g.add(no, lh("AgeingHallmark.hallmarkCategory"), lh(f"HallmarkCategory.{cat}"))
            g.add(no, lh("AgeingHallmark.describedIn"), estudo)
        mapa = {}
        for r in ler_tsv(TABELAS / "opengenes_hallmarks.tsv"):
            if r["hallmark"] and r["hallmark"] not in HALLMARKS:
                sys.exit(f"opengenes_hallmarks.tsv: hallmark desconhecido {r['hallmark']!r}")
            mapa[r["mecanismo_opengenes"]] = r["hallmark"]
        og = fontes_externas.mecanismos_opengenes(log=info, offline=self.offline)
        if not og:
            info("  aviso: Open Genes sem cache e --offline: evidências ficam sem hallmark")
        self.n["og_genes"] = len(og)
        por_gene: dict[str, set[str]] = collections.defaultdict(set)
        for it in og:
            if not it["mecanismos"]:
                continue
            h = self.normaliza("OpenGenes", it["symbol"], it["ncbiId"] or None)
            if not h:
                self.log.descarta("OpenGenes", it["symbol"], "gene sem hgncId")
                continue
            for m in it["mecanismos"]:
                if m not in mapa:
                    self.log.descarta("OpenGenes", it["symbol"], "mecanismo fora da tabela (ignorado)", m)
                elif mapa[m]:
                    por_gene[h].add(mapa[m])
                elif h in self.genes_lm | self.genes_genage:
                    self.log.descarta("OpenGenes", it["symbol"], "mecanismo sem hallmark correspondente", m)
        for it in og:
            h = self.hgnc.resolver(it["symbol"], it["ncbiId"] or None)[0]
            if h:
                self.og_por_hgnc.setdefault(h, it)
        # Avaliação do Open Genes (CuratorAssessment) para cada gene do recorte que ele
        # tem, explicada pelos hallmarks dos mecanismos que ele atribui ao gene
        recorte = self.genes_lm | self.genes_genage
        self.n["genage_fora_opengenes"] = len(self.genes_genage - set(self.og_por_hgnc))
        self.n_hallmark = collections.Counter()
        fonte_og = nn("res", "OpenGenes")
        for h in sorted(set(self.og_por_hgnc) & recorte):
            it = self.og_por_hgnc[h]
            e = nn("evid", f"OpenGenes_{slug(it['symbol'])}")
            g.individuo(e, "CuratorAssessment", f"Open Genes {it['symbol']}")
            g.add(e, lh("CuratorAssessment.sourceId"), lit(it["symbol"]))
            g.add(e, lh("CuratorAssessment.aboutGene"), self.gene(h))
            g.add(e, lh("AgeingEvidence.recordedIn"), fonte_og)
            hs = por_gene.get(h, set())
            for hid in sorted(hs):
                g.add(e, lh("AgeingEvidence.explainedBy"), nn("hallmark", hid))
                self.n_hallmark[hid] += 1
            self.n["og_avaliacoes"] += 1
            self.n["og_aval_com_hallmark" if hs else "og_aval_sem_hallmark"] += 1
            if len(hs) > 1:
                self.n["og_aval_varios_hallmarks"] += 1

    # ---------------- 4. GWAS Catalog (3.2b)
    def gwas(self):
        info("GWAS Catalog (filtro de longevidade)...")
        manter = set(TRAITS_GWAS)
        sel = []
        with open(DADOS / "gwas" / "gwas-catalog-download-associations-alt-full.tsv", encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                uris = [u.strip() for u in r["MAPPED_TRAIT_URI"].split(",") if u.strip()]
                ids = {u.rsplit("/", 1)[-1] for u in uris}
                if ids & manter and not ids & TRAITS_EXCLUIDOS:
                    r["_uris"] = uris
                    sel.append(r)
        gcsts = {r["STUDY ACCESSION"] for r in sel}
        # populações: ancestralidade (estágio initial) + país de recrutamento
        nr = {r["gcst"]: r["populacao"] for r in ler_tsv(TABELAS / "populacoes_gwas_nr.tsv")}
        anc = collections.defaultdict(list)
        with open(DADOS / "gwas" / "gwas-catalog-ancestry.tsv", encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                if r["STUDY ACCESSION"] in gcsts and r["STAGE"] == "initial":
                    cat = r["BROAD ANCESTRAL CATEGORY"].strip()
                    paises = [p.strip() for p in r["COUNTRY OF RECRUITMENT"].split(",") if p.strip() and p.strip() != "NR"]
                    if cat in ("", "NR"):
                        continue
                    anc[r["STUDY ACCESSION"]].append(f"{cat} ({', '.join(paises)})" if paises else cat)
        for gc in gcsts:
            if not anc.get(gc):
                if gc in nr:
                    anc[gc] = [nr[gc]]
                    self.n["gwas_estudos_pop_derivada"] += 1
        fonte = nn("res", "GWAS")
        g = self.g
        for r in sel:
            gc = r["STUDY ACCESSION"]
            snps = r["SNPS"].strip()
            if not anc.get(gc):
                self.log.descarta("GWAS", f"{gc}:{snps}", "estudo sem população")
                continue
            partes = [s.strip() for s in re.split(r";| x ", snps) if s.strip()]
            chaves = []
            for s in partes:
                if re.fullmatch(r"rs\d+", s):
                    rs = s
                    if r["MERGED"] == "1" and r["SNP_ID_CURRENT"].strip():
                        rs = "rs" + r["SNP_ID_CURRENT"].strip()
                        self.log.descarta("GWAS", f"{gc}:{s}", "rsID fundido, usado o atual", rs)
                    self.variante(rs, rs, rs)
                    chaves.append(rs)
                else:
                    chave = "gwas:" + s
                    self.variante(chave, None, s)
                    chaves.append(chave)
                    self.n["gwas_variante_sem_rs"] += 1
            v = self.variantes
            for c in chaves:
                for ctx in [x.strip() for x in r["CONTEXT"].split(";") if x.strip()]:
                    if ctx in self.so_por_nome:
                        v[c]["so"].add(self.so_por_nome[ctx])
                    else:
                        self.log.descarta("GWAS", f"{gc}:{snps}", "CONTEXT fora da SO", ctx)
                for ens in [x.strip() for x in r["SNP_GENE_IDS"].split(",") if x.strip()]:
                    h = self.hgnc.por_ensembl.get(ens)
                    if h:
                        v[c]["genes"].add(h)
                    else:
                        self.log.descarta("GWAS", f"{gc}:{snps}", "gene sobreposto sem hgncId (locatedIn)", ens)
            trait = next(u for u in r["_uris"] if u.rsplit("/", 1)[-1] in manter)
            if len(r["_uris"]) > 1:
                self.n["gwas_varios_traits"] += 1
            try:
                pval = Decimal(r["P-VALUE"].strip())
            except InvalidOperation:
                pval = None
                self.log.descarta("GWAS", f"{gc}:{snps}", "p-valor ilegível (associação entra sem pValor)", r["P-VALUE"])
            idf = f"{gc}:{snps}"
            a = nn("assoc", f"GWAS_{gc}_{slug(snps)}")
            pmid = r["PUBMEDID"].strip()
            g.individuo(a, "GenomeWideAssociation", f"GWAS {idf}")
            g.add(a, lh("LongevityAssociation.sourceId"), lit(idf))
            g.add(a, lh("LongevityAssociation.significance"), lh("Significance.Significant"))
            g.add(a, lh("LongevityAssociation.trait"), lit(trait))
            if pval is not None:
                g.add(a, lh("LongevityAssociation.pValue"), dec(pval))
            for c in chaves:
                g.add(a, lh("LongevityAssociation.evaluatesElement"), self._no_variante(c))
            g.add(a, lh("StudyEvidence.reportedIn"), self.estudo(pmid))
            for p in anc[gc]:
                g.add(a, lh("LongevityAssociation.observedIn"), self.populacao(p))
                self.estudos[pmid]["pops"].add(p)
            g.add(a, lh("AgeingEvidence.recordedIn"), fonte)
            self.estudos[pmid]["fontes"].add("GWAS")
            self.estudos[pmid]["titulo_fonte"] = r["STUDY"].strip()
            self.n["gwas_associacoes"] += 1
            if any(u.endswith("EFO_0007796") for u in r["_uris"]):
                self.n["gwas_parental"] += 1
        self.n["gwas_gcst"] = len(gcsts)
        self.n["gwas_pmids"] = len({r["PUBMEDID"] for r in sel})

    # ---------------- 5. VEP para as variantes da LongevityMap
    def vep_longevitymap(self):
        info("Ensembl VEP (variantes da LongevityMap)...")
        if self.offline:
            cache = fontes_externas._ler("vep.json")
            res = {r: cache.get(r, {}) for r in self.lm_rsids}
        else:
            res = fontes_externas.anotar_vep(self.lm_rsids, log=info)
        for rs in sorted(self.lm_rsids):
            d = res.get(rs) or {}
            if not d:
                self.log.descarta("LongevityMap", rs, "rsID desconhecido no VEP (sem soType nem locatedIn)")
                continue
            so = d.get("so")
            if so in self.so_por_nome:
                self.variantes[rs]["so"].add(self.so_por_nome[so])
            elif so:
                self.log.descarta("LongevityMap", rs, "consequência VEP fora da SO", so)
            for h in d.get("genes", []):
                if h in self.hgnc.simbolo:
                    self.variantes[rs]["genes"].add(h)
            self.n["lm_rsids_vep"] += 1
        for c, h in self.lm_var_local:
            self.variantes[c]["genes"].add(h)

    # ---------------- 5b. Subtipos de variante (SNV/Indel)
    # Com rsID: classe (var_class) e cromossomo do Ensembl. Sem rsID: pelo rótulo da
    # fonte, só nos padrões claros; o resto fica sem tipo de alteração (genset
    # incompleto) e é registrado no log.
    RE_INDEL = re.compile(r"(?i)ins|del|\d+G/\d+G")      # repetição (VNTR, (GT)n) não é indel na SO
    RE_SNV = re.compile(r"(?i)^(mt)?-?\d{2,5}[ACGT](>|/)?[ACGT]?$|^(mt)?[ACGT]-?\d{2,5}[ACGT]$|^-?\d+[ACGT]>[ACGT]$")

    # Termos SO de consequência na ordem de gravidade do VEP -> subkind de Variant.
    CONSEQUENCIAS = [
        ("SO:0001574", "SpliceVariant"),                # splice_acceptor_variant
        ("SO:0001575", "SpliceVariant"),                # splice_donor_variant
        ("SO:0001587", "NonsenseVariant"),              # stop_gained
        ("SO:0001589", "FrameshiftVariant"),            # frameshift_variant
        ("SO:0001578", "CodingVariant"),                # stop_lost
        ("SO:0002012", "CodingVariant"),                # start_lost
        ("SO:0001821", "CodingVariant"),                # inframe_insertion
        ("SO:0001822", "CodingVariant"),                # inframe_deletion
        ("SO:0001583", "MissenseVariant"),              # missense_variant
        ("SO:0001818", "CodingVariant"),                # protein_altering_variant
        ("SO:0001787", "SpliceVariant"),                # splice_donor_5th_base_variant
        ("SO:0001630", "SpliceVariant"),                # splice_region_variant
        ("SO:0002170", "SpliceVariant"),                # splice_donor_region_variant
        ("SO:0002169", "SpliceVariant"),                # splice_polypyrimidine_tract_variant
        ("SO:0001626", "CodingVariant"),                # incomplete_terminal_codon_variant
        ("SO:0002019", "CodingVariant"),                # start_retained_variant
        ("SO:0001567", "CodingVariant"),                # stop_retained_variant
        ("SO:0001819", "SynonymousVariant"),            # synonymous_variant
        ("SO:0001580", "CodingVariant"),                # coding_sequence_variant
        ("SO:0001620", "NoncodingVariant"),             # mature_miRNA_variant
        ("SO:0001623", "NoncodingVariant"),             # 5_prime_UTR_variant
        ("SO:0001624", "NoncodingVariant"),             # 3_prime_UTR_variant
        ("SO:0001792", "NoncodingVariant"),             # non_coding_transcript_exon_variant
        ("SO:0001627", "NoncodingVariant"),             # intron_variant
        ("SO:0001619", "NoncodingVariant"),             # non_coding_transcript_variant
        ("SO:0001631", "NoncodingVariant"),             # upstream_gene_variant
        ("SO:0001632", "NoncodingVariant"),             # downstream_gene_variant
        ("SO:0001782", "NoncodingVariant"),             # TF_binding_site_variant
        ("SO:0001566", "NoncodingVariant"),             # regulatory_region_variant
        ("SO:0001628", "NoncodingVariant"),             # intergenic_variant
    ]

    def classificar_variantes(self):
        info("Ensembl variation (subtipos de variante)...")
        rsids = {v["rs"] for v in self.variantes.values() if v["rs"]}
        if self.offline:
            cache = fontes_externas._ler("ensembl_variacao.json")
            res = {r: cache.get(r, {}) for r in rsids}
        else:
            res = fontes_externas.classes_variantes(rsids, log=info)
        classe = {"SNP": "SNV", "indel": "Indel", "insertion": "Indel", "deletion": "Indel",
                  "CNV": "CNV", "copy_number_variation": "CNV"}
        for chave, v in self.variantes.items():
            rotulos = sorted(v["descricoes"])
            if v["rs"]:
                d = res.get(v["rs"]) or {}
                v["alteracao"] = classe.get(d.get("var_class"))
                if not v["alteracao"]:
                    self.log.descarta("Ensembl", v["rs"], "classe da variante desconhecida (fica sem SNV/Indel)",
                                      d.get("var_class") or "rsID retirado")
            else:
                r = rotulos[0]
                if self.RE_INDEL.search(r):
                    v["alteracao"] = "Indel"
                elif self.RE_SNV.match(r):
                    v["alteracao"] = "SNV"
                else:
                    self.log.descarta("variantes", r, "rótulo sem tipo de alteração claro (fica sem SNV/Indel)")
            self.n[f"var_{v['alteracao'] or 'sem_alteracao'}"] += 1
            # Consequência mais grave (genset VariantConsequences), na ordem do VEP.
            for so, sub in self.CONSEQUENCIAS:
                if so in v["so"]:
                    v["consequencia"] = sub
                    break
            if v["consequencia"]:
                self.n[f"var_{v['consequencia']}"] += 1

    def emitir_variantes(self):
        g = self.g
        for chave, v in self.variantes.items():
            no = self._no_variante(chave)
            desc = sorted(v["descricoes"])
            g.individuo(no, "Variant", v["rs"] or desc[0])
            for sub in (v["alteracao"], v["consequencia"]):
                if sub:
                    g.add(no, TIPO, lh(sub))
            if v["rs"]:
                g.add(no, lh("Variant.rsId"), lit(v["rs"]))
            for d in desc:
                g.add(no, lh("Variant.sourceLabel"), lit(d))
            for so in sorted(v["so"]):
                g.add(no, lh("Variant.soType"), lit(so))
            for h in sorted(v["genes"]):
                g.add(no, lh("Variant.locatedIn"), self.gene(h))
            if v["genes"]:
                self.n["variantes_com_gene"] += 1
            if v["rs"]:
                self.n["variantes_rs"] += 1

    # ---------------- 6. GAF (3.4)
    def gaf(self):
        info("GAF (anotações GO de processo)...")
        recorte = self.genes_lm | self.genes_genage
        self.recorte = recorte
        self.qc2 = self.genes_lm & self.genes_genage
        anot: dict[tuple, dict] = {}
        c = self.n
        with gzip.open(DADOS / "go" / "goa_human.gaf.gz", "rt", encoding="utf-8") as f:
            for l in f:
                if l.startswith("!"):
                    continue
                col = l.rstrip("\n").split("\t")
                if col[8] != "P":
                    continue
                c["gaf_linhas_P"] += 1
                if col[3].startswith("NOT"):
                    c["gaf_fora_NOT"] += 1
                    continue
                if col[3] != "involved_in":
                    c["gaf_fora_upstream"] += 1
                    continue
                if col[6] == "ND":
                    c["gaf_fora_ND"] += 1
                    continue
                if col[0] == "ComplexPortal":
                    c["gaf_fora_complexo"] += 1
                    continue
                # a anotação é do produto (M2): (base, acesso, forma). A forma vem da
                # coluna 17 (isoforma P05067-2 ou cadeia PRO_...); vazia = isoforma canônica
                # (resolvida em molecular()). Genes pela HGNC (uniprot_ids, rna_central_id)
                # só para o recorte e o M4; no grafo, o gene vem pela cadeia molecular (7.1)
                if col[0] == "UniProtKB":
                    acc = col[1].split("-")[0]
                    forma = col[16].strip().removeprefix("UniProtKB:") if len(col) > 16 else ""
                    if forma.startswith(acc + "-PRO_"):
                        forma = forma[len(acc) + 1:]
                    elif not re.fullmatch(re.escape(acc) + r"-\d+", forma):
                        forma = ""
                    prod = ("UniProt", acc, forma)
                    hs = set(self.hgnc.por_uniprot.get(acc, set()))
                elif col[0] == "RNAcentral":
                    prod = ("RNAcentral", col[1].split("_")[0], "")
                    hs = set(self.hgnc.por_rnacentral.get(prod[1], set()))
                else:
                    c["gaf_fora_tipo_produto"] += 1
                    continue
                if not hs:
                    h, _ = self.hgnc.resolver(col[2])
                    if h:
                        hs = {h}
                if not hs:
                    c["gaf_sem_hgnc"] += 1
                    continue
                c["gaf_linhas_filtradas"] += 1
                if not hs & recorte:
                    continue
                c["gaf_linhas_recorte"] += 1
                go = self.go_alt.get(col[4], col[4])
                t = self.go.get(go)
                if t is None or t["obs"] or t.get("ns") != "biological_process":
                    self.log.descarta("GAF", f"{col[1]} {col[4]}", "termo GO ausente/obsoleto no go-basic")
                    continue
                chave = (prod, go, col[6], col[5])
                a = anot.setdefault(chave, {"cl": set()})
                self.produtos[prod] |= hs
                for m in re.finditer(r"occurs_in\((CL:\d+)\)", col[15]):
                    a["cl"].add(m.group(1))
        self.anotacoes = anot
        c["gaf_anotacoes"] = len(anot)
        # processos: termos usados + ancestrais (is_a, part_of) dentro de biological_process
        usados = {k[1] for k in anot}
        pilha = list(usados)
        while pilha:
            t = pilha.pop()
            if t in self.processos:
                continue
            self.processos.add(t)
            for p in self.go[t]["pais"]:
                if self.go.get(p, {}).get("ns") == "biological_process" and not self.go[p]["obs"]:
                    pilha.append(p)
        c["go_termos_usados"] = len(usados)
        c["go_processos"] = len(self.processos)

    def emitir_gaf(self):
        g = self.g
        fonte = nn("res", "GAF")
        for t in sorted(self.processos):
            p = nn("proc", t.replace(":", "_"))
            g.individuo(p, "BiologicalProcess", self.go[t].get("nome"))
            g.add(p, lh("BiologicalProcess.goId"), lit(t))
            for pai in sorted(self.go[t]["pais"]):
                if pai in self.processos:
                    g.add(p, lh("BiologicalProcess.subprocessOf"), nn("proc", pai.replace(":", "_")))
        # duas chaves podem cair no mesmo produto (coluna 17 = isoforma canônica)
        anot: dict[tuple, dict] = {}
        for (prod, go, ev, ref), a in sorted(self.anotacoes.items()):
            alvo = self.alvo(prod)
            if alvo is None:
                self.log.descarta("GAF", f"{'-'.join(x for x in prod[1:] if x)} {go}", "produto sem transcrito no Ensembl (anotação fora)")
                continue
            b = anot.setdefault((alvo, go, ev, ref), {"cl": set(), "genes": set(), "col17": False})
            b["col17"] |= bool(re.fullmatch(r"[A-Z0-9]+-\d+", prod[2]))
            b["cl"] |= a["cl"]
            b["genes"] |= self.produtos[prod]
        self.n["gaf_anotacoes_emitidas"] = len(anot)
        for (alvo, go, ev, ref), a in sorted(anot.items(), key=lambda x: (x[0][0].value, *x[0][1:])):
            grupo = "gaf_qc2" if a["genes"] & self.qc2 else "gaf_resto"
            pid = alvo.value.rsplit("/", 1)[-1]
            no = nn("annot", f"{pid}_{go.replace(':', '_')}_{curto(pid, go, ev, ref)[:8]}")
            g.individuo(no, "FunctionalAnnotation", f"{self.rotulos.get(alvo.value, pid)} {go} {ev}", grupo)
            g.add(no, lh("FunctionalAnnotation.evidenceCode"), lit(ev), grupo)
            g.add(no, lh("FunctionalAnnotation.reference"), lit(ref), grupo)
            g.add(no, lh("FunctionalAnnotation.annotatesProduct"), alvo, grupo)
            g.add(no, lh("FunctionalAnnotation.inProcess"), nn("proc", go.replace(":", "_")), grupo)
            g.add(no, lh("FunctionalAnnotation.annotatedIn"), fonte, grupo)
            for cl in sorted(a["cl"]):
                g.add(no, lh("FunctionalAnnotation.occursIn"), nn("cell", cl.replace(":", "_")), grupo)
                self.celulas.add(cl)
            if ref.startswith("PMID:"):
                pmid = ref[5:]
                g.add(no, lh("FunctionalAnnotation.basedOn"), self.estudo(pmid), grupo)
                self.estudos[pmid]["fontes"].add("GAF")
                self.n["gaf_baseada_em_estudo"] += 1
            if isinstance(alvo, ox.NamedNode) and "-PRO_" in alvo.value:
                self.n["gaf_em_cadeia"] += 1
            elif a["col17"] and not self.iso.get(pid, {}).get("canonica"):
                self.n["gaf_em_isoforma_nao_canonica"] += 1

    # ---------------- 7. M4 (3.4b)
    def medir_m4(self):
        anot = self.anotacoes
        # descendentes de GO:0032501 (multicellular organismal process) e GO:0007568 (aging)
        filhos = collections.defaultdict(set)
        for t, d in self.go.items():
            for p in d["pais"]:
                filhos[p].add(t)
        organismo = set()
        pilha = ["GO:0032501", "GO:0007568"]
        while pilha:
            t = pilha.pop()
            if t in organismo:
                continue
            organismo.add(t)
            pilha.extend(filhos.get(t, ()))
        com_cl = [k for k, a in anot.items() if a["cl"]]
        org = [k for k in anot if k[1] in organismo]
        padrao = lambda k: k[2] in EXPERIMENTAIS or k[2] == "IBA"  # noqa: E731
        genes = lambda ks: {h for k in ks for h in self.produtos[k[0]] if h in self.qc2}  # noqa: E731
        genes_qc3 = genes(anot)
        genes_qc3_cl = genes(com_cl)
        genes_qc3p = genes(k for k in anot if padrao(k))
        genes_qc3p_cl = genes(k for k in com_cl if padrao(k))
        qc2_anot = [k for k in anot if self.produtos[k[0]] & self.qc2]
        self.m4 = {
            "anotacoes_recorte": len(anot),
            "anotacoes_com_cl": len(com_cl),
            "anotacoes_qc2": len(qc2_anot),
            "anotacoes_qc2_com_cl": sum(1 for k in qc2_anot if anot[k]["cl"]),
            "genes_qc2": len(self.qc2),
            "genes_qc2_com_cl": len(genes_qc3_cl),
            "anotacoes_processo_organismo": len(org),
            "anotacoes_processo_organismo_com_cl": sum(1 for k in org if anot[k]["cl"]),
            "genes_qc3_todas": len(genes_qc3),
            "genes_qc3_so_com_cl": len(genes_qc3_cl),
            "genes_qc3_padrao": len(genes_qc3p),
            "genes_qc3_padrao_so_com_cl": len(genes_qc3p_cl),
        }

    # ---------------- 7a. Cadeia molecular: gene -> transcrito -> isoforma -> cadeia (7.1)
    def molecular(self):
        info("UniProt e Ensembl (transcritos, isoformas e cadeias)...")
        g, c = self.g, self.n
        accs = {p[1] for p in self.produtos if p[0] == "UniProt"}
        up = fontes_externas.proteinas_uniprot(accs, log=info, offline=self.offline)
        self.iso: dict[str, dict] = {}       # isoforma -> {"acc", "canonica", "tx": {(ENST, ENSG)}}
        self.canonica: dict[str, str] = {}   # acesso -> isoforma canônica
        cadeias: dict[str, dict] = {}        # "acc-PRO_x" -> {"acc", "nome"}
        self.cadeias_inteiras: dict[str, str] = {}   # cadeia = isoforma inteira -> acesso
        nomes: dict[str, str] = {}
        ensg = set()
        for acc in sorted(accs):
            d = up.get(acc) or {}
            if not d:
                self.log.descarta("UniProt", acc, "acesso obsoleto ou desconhecido no UniProt")
                continue
            nomes[acc] = d.get("nome") or acc
            isos = [i for i in d["isoformas"] if i["id"].startswith(acc + "-")]
            can = next((i["id"] for i in isos if i["canonica"]), isos[0]["id"]) if isos else acc
            self.canonica[acc] = can
            for i in ([i["id"] for i in isos] or [acc]):
                self.iso[i] = {"acc": acc, "canonica": i == can, "tx": set()}
            for x in d["ensembl"]:
                i = x["isoforma"] or can
                if i in self.iso and x["transcrito"]:
                    self.iso[i]["tx"].add((x["transcrito"], x["gene"]))
                    ensg.add(x["gene"])
            for cd in d["cadeias"]:
                if cd["inicio"] is None or cd["fim"] is None:
                    self.log.descarta("UniProt", f"{acc}-{cd['id']}", "cadeia com posição incerta")
                    continue
                if cd["inicio"] == 1 and cd["fim"] == d["tamanho"]:
                    c["cadeias_iguais_a_isoforma"] += 1       # sem corte: é a própria isoforma
                    self.cadeias_inteiras[f"{acc}-{cd['id']}"] = acc
                    continue
                cadeias[f"{acc}-{cd['id']}"] = {"acc": acc, "nome": cd["nome"] or cd["id"], "tipo": cd["tipo"]}
        ens_por_hgnc = {h: e for e, h in self.hgnc.por_ensembl.items()}
        for h in self.recorte | {h for p, hs in self.produtos.items() if p[0] == "RNAcentral" for h in hs}:
            if h in ens_por_hgnc:
                ensg.add(ens_por_hgnc[h])
        tx = fontes_externas.transcritos_ensembl(ensg, log=info, offline=self.offline)
        info_tx: dict[str, tuple] = {}       # ENST -> (hgnc, biotipo, canônico)
        for e, d in sorted(tx.items()):
            h = self.hgnc.por_ensembl.get(e)
            if not d or not h:
                self.log.descarta("Ensembl", e, "gene sem transcritos no Ensembl ou sem hgncId")
                continue
            for t in d["transcritos"]:
                info_tx[t["id"]] = (h, t["biotipo"], t["canonico"])
        usados = {t for t, v in info_tx.items() if v[0] in self.recorte}
        for i, v in self.iso.items():
            v["ok"] = sorted(t for t, _ in v["tx"] if t in info_tx)
            for t, _ in v["tx"]:
                if t not in info_tx:
                    self.log.descarta("UniProt", f"{i} {t}", "transcrito ausente do Ensembl atual")
            if v["ok"]:
                usados |= set(v["ok"])
            elif v["canonica"] or v["tx"]:
                self.log.descarta("UniProt", i, "isoforma sem transcrito no Ensembl (fora)")
        # anotação sem forma (coluna 17 vazia) -> isoforma canônica; se o UniProt não liga
        # a canônica a nenhum transcrito, a 1ª isoforma que tem transcrito (3.4c, M8)
        self.representante: dict[str, str] = {}
        for acc, can in self.canonica.items():
            if self.iso[can]["ok"]:
                self.representante[acc] = can
            else:
                outras = sorted(i for i, v in self.iso.items() if v["acc"] == acc and v["ok"])
                if outras:
                    self.representante[acc] = outras[0]
                    c["acessos_canonica_sem_transcrito"] += 1
        # RNAcentral -> transcrito canônico do gene (3.4c)
        self.rna_tx: dict[str, str] = {}
        for p, hs in self.produtos.items():
            if p[0] != "RNAcentral":
                continue
            cands = sorted(t for t, v in info_tx.items() if v[0] in hs and v[2])
            if len(cands) == 1:
                self.rna_tx[p[1]] = cands[0]
                usados.add(cands[0])
            else:
                self.log.descarta("RNAcentral", p[1], "sem transcrito canônico único", str(len(cands)))
        # emissão
        self.rotulos: dict[str, str] = {}
        sim = lambda hs: "/".join(sorted(self.hgnc.simbolo[h] for h in hs))  # noqa: E731
        self.genes_tx = {t: info_tx[t][0] for t in usados}
        urs_por_tx = {t: u for u, t in self.rna_tx.items()}
        for t in sorted(usados):
            h, bio, can = info_tx[t]
            no = nn("tx", t)
            grupo = "prod_qc2" if h in self.qc2 else "prod_resto"
            rot = f"{t} ({self.hgnc.simbolo[h]}, {bio})"
            self.rotulos[no.value] = rot
            g.individuo(no, "Transcript", rot, grupo)
            g.add(no, lh("Transcript.ensemblId"), lit(t), grupo)
            g.add(no, lh("Transcript.biotype"), lit(bio), grupo)
            g.add(no, lh("Transcript.isCanonical"), ox.Literal("true" if can else "false", datatype=BOOLEANO), grupo)
            if t in urs_por_tx:
                g.add(no, lh("Transcript.rnacentralId"), lit(urs_por_tx[t]), grupo)
            g.add(no, lh("Transcript.transcribedFrom"), self.gene(h), grupo)
            c["transcritos"] += 1
            c[f"transcritos_{'codificantes' if bio == 'protein_coding' else 'outros'}"] += 1
        self.genes_iso: dict[str, set] = {}
        for i, v in sorted(self.iso.items()):
            if not v["ok"]:
                continue
            hs = {info_tx[t][0] for t in v["ok"]}
            self.genes_iso[i] = hs
            no = nn("prot", i)
            grupo = "prod_qc2" if hs & self.qc2 else "prod_resto"
            rot = f"{i} {nomes[v['acc']]} ({sim(hs)})"
            self.rotulos[no.value] = rot
            g.individuo(no, "ProteinIsoform", rot, grupo)
            g.add(no, lh("Protein.uniprotId"), lit(i), grupo)
            g.add(no, lh("ProteinIsoform.isCanonical"), ox.Literal("true" if v["canonica"] else "false", datatype=BOOLEANO), grupo)
            for t in v["ok"]:
                g.add(no, lh("ProteinIsoform.translatedFrom"), nn("tx", t), grupo)
            c["isoformas"] += 1
            if not v["canonica"]:
                c["isoformas_nao_canonicas"] += 1
            if len(hs) > 1:
                c["isoformas_varios_genes"] += 1
        self.cadeias = {}
        for k, v in sorted(cadeias.items()):
            can = self.canonica[v["acc"]]
            if not self.iso.get(can, {}).get("ok"):
                continue
            self.cadeias[k] = v
            hs = self.genes_iso[can]
            no = nn("prot", k)
            grupo = "prod_qc2" if hs & self.qc2 else "prod_resto"
            rot = f"{v['nome']} ({k}, {sim(hs)})"
            self.rotulos[no.value] = rot
            g.individuo(no, "ProteinChain", rot, grupo)
            g.add(no, lh("Protein.uniprotId"), lit(k), grupo)
            g.add(no, lh("ProteinChain.name"), lit(v["nome"]), grupo)
            g.add(no, lh("ProteinChain.cleavedFrom"), nn("prot", can), grupo)
            c["cadeias"] += 1
        c["proteinas_acessos"] = len(accs)
        c["proteinas_com_varias_isoformas"] = sum(
            1 for a in accs if sum(1 for i, v in self.iso.items() if v["acc"] == a and v.get("ok")) > 1)
        c["genes_com_varios_transcritos"] = sum(
            1 for h in self.recorte if sum(1 for t in usados if info_tx[t][0] == h) > 1)

    def alvo(self, prod):
        """Produto do GAF ou do Reactome -> nó (isoforma, cadeia ou transcrito) ou None."""
        base, acc, forma = prod
        if base == "RNAcentral":
            t = self.rna_tx.get(acc)
            return nn("tx", t) if t else None
        if forma.startswith("PRO_"):
            k = f"{acc}-{forma}"
            if k in self.cadeias:
                return nn("prot", k)
            if k not in self.cadeias_inteiras:
                return None
            forma = ""        # a "cadeia" é a isoforma inteira, sem corte: vai para a isoforma
        i = forma or self.representante.get(acc)
        return nn("prot", i) if i and self.iso.get(i, {}).get("ok") else None

    # ---------------- 7b. Reactome (3.8)
    def reactome(self):
        info("Reactome (vias dos produtos dos genes do recorte)...")
        R = DADOS / "reactome"
        nomes = {}
        with open(R / "ReactomePathways.txt", encoding="utf-8") as f:
            for l in f:
                pid, nome, esp = l.rstrip("\n").split("\t")
                if esp == "Homo sapiens":
                    nomes[pid] = nome
        pais = collections.defaultdict(set)
        with open(R / "ReactomePathwaysRelation.txt", encoding="utf-8") as f:
            for l in f:
                pai, filho = l.rstrip("\n").split("\t")
                if pai in nomes and filho in nomes:
                    pais[filho].add(pai)
        part = {}
        with open(R / "UniProt2Reactome.txt", encoding="utf-8") as f:
            for l in f:
                col = l.rstrip("\n").split("\t")
                if col[5] != "Homo sapiens":
                    continue
                acc = col[0].split("-")[0]
                hs = self.hgnc.por_uniprot.get(acc, set())
                if not hs & self.recorte:
                    continue
                if col[1] not in nomes:
                    self.log.descarta("Reactome", f"{acc} {col[1]}", "via ausente do ReactomePathways.txt")
                    continue
                forma = col[0] if re.fullmatch(re.escape(acc) + r"-\d+", col[0]) else ""
                prod = ("UniProt", acc, forma)
                self.produtos[prod] |= hs
                part[(prod, col[1], col[4])] = True
        usadas = {k[1] for k in part}
        vias, pilha = set(), list(usadas)
        while pilha:
            v = pilha.pop()
            if v not in vias:
                vias.add(v)
                pilha.extend(pais.get(v, ()))
        g = self.g
        for v in sorted(vias):
            no = nn("pway", v)
            g.individuo(no, "Pathway", nomes[v])
            g.add(no, lh("Pathway.reactomeId"), lit(v))
            for pai in sorted(pais.get(v, ())):
                g.add(no, lh("Pathway.subpathwayOf"), nn("pway", pai))
        self.reactome_part, self.reactome_nomes = part, nomes
        self.n["reactome_linhas"] = len(part)
        self.n["reactome_vias_usadas"] = len(usadas)
        self.n["reactome_vias"] = len(vias)
        self.n["reactome_genes"] = len({h for (prod, _, _) in part for h in self.produtos[prod] if h in self.recorte})

    def emitir_reactome(self):
        g = self.g
        fonte = nn("res", "Reactome")
        feitas = set()
        for (prod, v, ev) in sorted(self.reactome_part):
            alvo = self.alvo(prod)
            if alvo is None:
                self.log.descarta("Reactome", f"{'-'.join(x for x in prod[1:] if x)} {v}", "produto sem transcrito no Ensembl (participação fora)")
                continue
            pid = alvo.value.rsplit("/", 1)[-1]
            if (pid, v, ev) in feitas:
                continue
            feitas.add((pid, v, ev))
            grupo = "reactome_qc2" if self.produtos[prod] & self.qc2 else "reactome_resto"
            no = nn("ppart", f"{pid}_{v}_{ev}")
            g.individuo(no, "PathwayParticipation", f"{self.rotulos.get(alvo.value, pid)} in {self.reactome_nomes[v]}", grupo)
            g.add(no, lh("PathwayParticipation.evidenceCode"), lit(ev), grupo)
            g.add(no, lh("PathwayParticipation.participant"), alvo, grupo)
            g.add(no, lh("PathwayParticipation.inPathway"), nn("pway", v), grupo)
            g.add(no, lh("PathwayParticipation.recordedIn"), fonte, grupo)
        self.n["reactome_participacoes"] = len(feitas)

    # ---------------- 7c. HCOP: ortólogos (3.8)
    def hcop(self):
        info("HCOP (ortólogos em 6 organismos modelo)...")
        g = self.g
        fonte = nn("res", "HCOP")
        preds, mgenes = [], {}
        for esp, aut in HCOP_ESPECIES.items():
            org = self.organismo("HCOP", esp)
            with gzip.open(DADOS / "hcop" / f"human_{esp}_hcop_fifteen_column.txt.gz", "rt", encoding="utf-8") as f:
                next(f)
                for l in f:
                    c = l.rstrip("\n").split("\t")
                    h = c[2]
                    if h not in self.recorte:
                        continue
                    suporte = [x for x in c[14].split(",") if x]
                    if len(suporte) < HCOP_SUPORTE_MIN:
                        self.n["hcop_abaixo_suporte"] += 1
                        continue
                    alvo = next((x for x in (c[9], c[8], c[7]) if x and x != "-"), None)
                    if alvo is None:
                        self.log.descarta("HCOP", f"{h} {esp}", "ortólogo sem ID")
                        continue
                    if c[9] in ("", "-"):
                        alvo = ("Ensembl:" if alvo == c[8] else "NCBIGene:") + alvo
                    elif ":" not in alvo:
                        alvo = f"{aut}:{alvo}"
                    mg = mgenes.setdefault(alvo, {"symbol": c[11] if c[11] != "-" else alvo, "org": org, "humanos": set()})
                    mg["humanos"].add(h)
                    preds.append((h, alvo, len(suporte), esp))
        for alvo, mg in sorted(mgenes.items()):
            grupo = "hcop_qc2" if mg["humanos"] & self.qc2 else "hcop_resto"
            no = nn("mgene", slug(alvo))
            g.individuo(no, "ModelOrganismGene", mg["symbol"], grupo)
            g.add(no, lh("ModelOrganismGene.symbol"), lit(mg["symbol"]), grupo)
            g.add(no, lh("ModelOrganismGene.sourceId"), lit(alvo), grupo)
            g.add(no, lh("ModelOrganismGene.ofOrganism"), mg["org"], grupo)
        for h, alvo, sup, esp in sorted(set(preds)):
            grupo = "hcop_qc2" if h in self.qc2 else "hcop_resto"
            no = nn("ortho", f"{h.replace(':', '_')}_{slug(alvo)}")
            g.individuo(no, "OrthologyPrediction", f"{self.hgnc.simbolo[h]} ~ {mgenes[alvo]['symbol']} ({esp})", grupo)
            g.add(no, lh("OrthologyPrediction.supportCount"), dec(Decimal(sup)), grupo)
            g.add(no, lh("OrthologyPrediction.humanGene"), self.gene(h), grupo)
            g.add(no, lh("OrthologyPrediction.orthologGene"), nn("mgene", slug(alvo)), grupo)
            g.add(no, lh("OrthologyPrediction.predictedIn"), fonte, grupo)
            self.n[f"hcop_{esp}"] += 1
        self.n["hcop_predicoes"] = len(set(preds))
        self.n["hcop_genes_modelo"] = len(mgenes)
        self.n["hcop_genes_humanos"] = len({p[0] for p in preds})

    # ---------------- 7d. Open Genes: experimentos e doenças (3.8)
    def opengenes_extra(self):
        info("Open Genes (experimentos de tempo de vida e doenças)...")
        g = self.g
        fonte = nn("res", "OpenGenes")
        sel = {it["symbol"]: h for h, it in self.og_por_hgnc.items() if h in self.recorte}
        exps = fontes_externas.experimentos_opengenes(set(sel), log=info, offline=self.offline)
        dois = {e["doi"].strip() for v in exps.values() for e in v
                if not str(e.get("pmid") or "").strip() and (e.get("doi") or "").strip()}
        d2p = fontes_externas.pmids_por_doi(dois, log=info, offline=self.offline)
        # o mesmo experimento pode aparecer em mais de um gene (duplo nocaute etc.):
        # um relator só, com targetsGene para cada gene
        por_id: dict[str, dict] = {}
        alvos = collections.defaultdict(set)
        for sym in sorted(exps):
            for e in exps[sym]:
                por_id.setdefault(str(e["id"]), e)
                alvos[str(e["id"])].add(sel[sym])
        for eid in sorted(por_id, key=lambda x: int(x) if x.isdigit() else 0):
            e, hs = por_id[eid], sorted(alvos[eid])
            ident = f"OpenGenes:{eid}"
            efeito = EFEITO_OPENGENES.get((e.get("interventionResultForLifespan") or "").strip())
            if efeito is None:
                self.log.descarta("OpenGenes", ident, "resultado não é efeito no tempo de vida", e.get("interventionResultForLifespan") or "")
                continue
            pmid = str(e.get("pmid") or "").strip() or d2p.get((e.get("doi") or "").strip(), "")
            if not pmid:
                self.log.descarta("OpenGenes", ident, "experimento sem PMID (nem por DOI)", e.get("doi") or "")
                continue
            org = self.organismo("OpenGenes", (e.get("modelOrganism") or "").strip())
            if org is None:
                self.log.descarta("OpenGenes", ident, "organismo fora da tabela", e.get("modelOrganism") or "")
                continue
            if not e["metodos"]:
                self.log.descarta("OpenGenes", ident, "experimento sem método de intervenção")
                continue
            if not str(e.get("pmid") or "").strip():
                self.n["og_exp_pmid_por_doi"] += 1
            if len(hs) > 1:
                self.n["og_exp_varios_genes"] += 1
            no = nn("exp", f"OpenGenes_{eid}")
            simbolos = "+".join(self.hgnc.simbolo[h] for h in hs)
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
            for h in hs:
                g.add(no, lh("GeneIntervention.targetsGene"), self.gene(h))
            g.add(no, lh("LifespanExperiment.inOrganism"), org)
            g.add(no, lh("StudyEvidence.reportedIn"), self.estudo(pmid))
            g.add(no, lh("AgeingEvidence.recordedIn"), fonte)
            self.estudos[pmid]["fontes"].add("OpenGenes")
            self.n["og_experimentos"] += 1
            self.n[f"og_exp_{efeito}"] += 1
        self.n["og_genes_consultados"] = len(sel)
        # doenças
        doencas = {}
        for h, it in sorted(self.og_por_hgnc.items()):
            if h not in self.recorte:
                continue
            for d in it.get("doencas", []):
                if not d["icdCode"] or not d["name"]:
                    self.log.descarta("OpenGenes", f"{it['symbol']} doença {d['id']}", "doença sem nome ou código CID")
                    continue
                doencas[d["id"]] = d
                # ligação direta gene -> doença (2026-12-02; antes, relator DiseaseAssociation)
                g.add(self.gene(h), lh("Gene.associatedWithDisease"), nn("dis", f"OG_{d['id']}"))
                self.n["og_assoc_doenca"] += 1
        for did, d in sorted(doencas.items()):
            no = nn("dis", f"OG_{did}")
            g.individuo(no, "DiseaseType", d["name"])
            g.add(no, lh("DiseaseType.name"), lit(d["name"]))
            g.add(no, lh("DiseaseType.icdCode"), lit(d["icdCode"]))
        self.n["og_doencas"] = len(doencas)

    # ---------------- 7d2. Open Genes: mudanças com a idade e síndromes progeroides (3.8b)
    def opengenes_pesquisas(self):
        info("Open Genes (mudanças com a idade e síndromes progeroides)...")
        g = self.g
        fonte = nn("res", "OpenGenes")
        sel = {it["symbol"]: h for h, it in self.og_por_hgnc.items() if h in self.recorte}
        pes = fontes_externas.pesquisas_opengenes(set(sel), log=info, offline=self.offline)
        dois = {(r.get("doi") or "").strip() for v in pes.values() for lst in v.values() for r in lst
                if not str(r.get("pmid") or "").strip().isdigit() and (r.get("doi") or "").strip()}
        d2p = fontes_externas.pmids_por_doi(dois, log=info, offline=self.offline)

        def pmid_de(r):
            p = str(r.get("pmid") or "").strip()
            if p and not p.isdigit():          # ex.: "39,5" (erro de digitação na fonte)
                self.log.descarta("OpenGenes", p, "PMID malformado (usado o DOI)", r.get("doi") or "")
                p = ""
            return p or d2p.get((r.get("doi") or "").strip(), "")

        for sym in sorted(pes):
            h = sel[sym]
            for k, r in enumerate(pes[sym].get("ageRelatedChangesOfGene") or []):
                ident = f"OpenGenes:{sym}:ageRelatedChange:{k}"
                tipo = (r.get("changeType") or "").strip()
                direcao = "Increased" if tipo.startswith("increased") else ("Decreased" if tipo.startswith("decreased") else None)
                if direcao is None:
                    self.log.descarta("OpenGenes", ident, "mudança sem direção", tipo)
                    continue
                pmid = pmid_de(r)
                if not pmid:
                    self.log.descarta("OpenGenes", ident, "registro sem PMID (nem por DOI)", r.get("doi") or "")
                    continue
                org = self.organismo("OpenGenes", (r.get("modelOrganism") or "").strip())
                if org is None:
                    self.log.descarta("OpenGenes", ident, "organismo fora da tabela", r.get("modelOrganism") or "")
                    continue
                amostra = (r.get("sample") or "").strip()
                if not amostra:
                    self.log.descarta("OpenGenes", ident, "mudança sem amostra")
                    continue
                no = nn("agechg", f"OG_{slug(sym)}_{k}")
                g.individuo(no, "AgeRelatedExpressionChange", f"{self.hgnc.simbolo[h]} {tipo} with age in {amostra} ({r['modelOrganism'].strip()})")
                g.add(no, lh("AgeRelatedExpressionChange.direction"), lh(f"ChangeDirection.{direcao}"))
                g.add(no, lh("AgeRelatedExpressionChange.changeType"), lit(tipo))
                if (r.get("expressionEvaluationBy") or "").strip():
                    g.add(no, lh("AgeRelatedExpressionChange.measuredBy"), lit(r["expressionEvaluationBy"].strip()))
                g.add(no, lh("AgeRelatedExpressionChange.sample"), lit(amostra))
                g.add(no, lh("AgeRelatedExpressionChange.concernsGene"), self.gene(h))
                g.add(no, lh("AgeRelatedExpressionChange.inOrganism"), org)
                g.add(no, lh("StudyEvidence.reportedIn"), self.estudo(pmid))
                g.add(no, lh("AgeingEvidence.recordedIn"), fonte)
                self.estudos[pmid]["fontes"].add("OpenGenes")
                self.n["og_mudancas_idade"] += 1
                self.n[f"og_mudanca_{direcao}"] += 1
                self.genes_mudanca.add(h)
            for k, r in enumerate(pes[sym].get("geneAssociatedWithProgeriaSyndromes") or []):
                ident = f"OpenGenes:{sym}:progeria:{k}"
                sindrome = (r.get("progeriaSyndrome") or "").strip()
                pmid = pmid_de(r)
                if not sindrome or not pmid:
                    self.log.descarta("OpenGenes", ident, "síndrome sem nome ou sem PMID (nem por DOI)", r.get("doi") or "")
                    continue
                no = nn("progeroid", f"OG_{slug(sym)}_{k}")
                g.individuo(no, "ProgeroidSyndromeAssociation", f"{self.hgnc.simbolo[h]} ~ {sindrome}")
                g.add(no, lh("ProgeroidSyndromeAssociation.syndrome"), lit(sindrome))
                g.add(no, lh("ProgeroidSyndromeAssociation.concernsGene"), self.gene(h))
                g.add(no, lh("StudyEvidence.reportedIn"), self.estudo(pmid))
                g.add(no, lh("AgeingEvidence.recordedIn"), fonte)
                self.estudos[pmid]["fontes"].add("OpenGenes")
                self.n["og_progeroides"] += 1
                self.genes_progeroides.add(h)

    # ---------------- 7e. DrugAge (3.8)
    def drugage(self):
        info("DrugAge...")
        g = self.g
        fonte = nn("res", "DrugAge")
        compostos = {}
        with open(DADOS / "hagr" / "drugage" / "drugage.csv", encoding="utf-8", errors="replace") as f:
            linhas = list(csv.DictReader(f))
        for i, r in enumerate(linhas, start=2):        # nº da linha no CSV (a DrugAge não tem ID)
            ident = f"DrugAge:{i}"
            nome = r["compound_name"].strip()
            org = self.organismo("DrugAge", r["species"].strip())
            if org is None:
                self.log.descarta("DrugAge", ident, "organismo fora da tabela", r["species"])
                continue
            media, maxima = r["avg_lifespan_change_percent"].strip(), r["max_lifespan_change_percent"].strip()
            try:
                vm = Decimal(media) if media else None
                vx = Decimal(maxima) if maxima else None
            except InvalidOperation:
                self.log.descarta("DrugAge", ident, "variação ilegível", f"{media} / {maxima}")
                continue
            if vm is not None:
                v, sig = vm, r["avg_lifespan_significance"].strip()
            elif vx is not None:
                v, sig = vx, r["max_lifespan_significance"].strip()
            else:
                self.log.descarta("DrugAge", ident, "sem variação do tempo de vida")
                continue
            efeito = "NoEffect" if sig == "NS" or v == 0 else ("Increases" if v > 0 else "Decreases")
            pmid = r["pubmed_id"].strip()
            if not pmid.isdigit():
                self.log.descarta("DrugAge", ident, "sem PMID", pmid)
                continue
            chave = nome.lower()
            compostos.setdefault(chave, nome)
            no = nn("exp", f"DrugAge_{i}")
            g.individuo(no, "CompoundIntervention", f"{nome} in {r['species'].strip()} ({ident})")
            g.add(no, lh("LifespanExperiment.sourceId"), lit(ident))
            g.add(no, lh("LifespanExperiment.effect"), lh(f"LifespanEffect.{efeito}"))
            if vm is not None:
                g.add(no, lh("LifespanExperiment.meanChangePercent"), dec(vm))
            if vx is not None:
                g.add(no, lh("LifespanExperiment.maxChangePercent"), dec(vx))
            if r["strain"].strip():
                g.add(no, lh("LifespanExperiment.strain"), lit(r["strain"].strip()))
            if r["dosage"].strip():
                g.add(no, lh("CompoundIntervention.dosage"), lit(r["dosage"].strip()))
            g.add(no, lh("CompoundIntervention.testsCompound"), nn("comp", f"{slug(chave)}_{curto(chave)[:6]}"))
            g.add(no, lh("LifespanExperiment.inOrganism"), org)
            g.add(no, lh("StudyEvidence.reportedIn"), self.estudo(pmid))
            g.add(no, lh("AgeingEvidence.recordedIn"), fonte)
            self.estudos[pmid]["fontes"].add("DrugAge")
            self.n["drugage_experimentos"] += 1
            self.n[f"drugage_{efeito}"] += 1
        for chave, nome in sorted(compostos.items()):
            no = nn("comp", f"{slug(chave)}_{curto(chave)[:6]}")
            g.individuo(no, "Compound", nome)
            g.add(no, lh("Compound.name"), lit(nome))
        self.n["drugage_linhas"] = len(linhas)
        self.n["drugage_compostos"] = len(compostos)

    # ---------------- 7f. CellAge (3.8)
    def cellage(self):
        info("CellAge...")
        g = self.g
        fonte = nn("res", "CellAge")
        efeitos = {"Induces", "Inhibits", "Unclear"}
        with open(DADOS / "hagr" / "cellAge" / "cellage3.tsv", encoding="utf-8", errors="replace") as f:
            linhas = [r for r in csv.DictReader(f, delimiter="\t") if (r.get("Gene symbol") or "").strip()]
        for i, r in enumerate(linhas, start=2):
            ident = f"CellAge:{i}"
            h = self.normaliza("CellAge", r["Gene symbol"].strip(), r["Entrez ID"].strip())
            if not h:
                self.log.descarta("CellAge", ident, "gene sem hgncId", r["Gene symbol"])
                continue
            efeito = r["Senescence Effect"].strip()
            pmid = r["Reference"].strip()
            if efeito not in efeitos or not pmid.isdigit():
                self.log.descarta("CellAge", ident, "efeito desconhecido ou sem PMID", f"{efeito} {pmid}")
                continue
            no = nn("senes", f"CellAge_{i}")
            g.individuo(no, "SenescenceExperiment", f"{self.hgnc.simbolo[h]} {efeito.lower()} senescence ({ident})")
            g.add(no, lh("SenescenceExperiment.effect"), lh(f"SenescenceEffect.{efeito}"))
            g.add(no, lh("SenescenceExperiment.senescenceType"), lit(r["Type of senescence"].strip() or "Unclear"))
            g.add(no, lh("SenescenceExperiment.inCancerCell"),
                  ox.Literal("true" if r["Cancer Cell"].strip().lower() == "yes" else "false", datatype=BOOLEANO))
            g.add(no, lh("SenescenceExperiment.concernsGene"), self.gene(h))
            g.add(no, lh("StudyEvidence.reportedIn"), self.estudo(pmid))
            g.add(no, lh("AgeingEvidence.recordedIn"), fonte)
            self.estudos[pmid]["fontes"].add("CellAge")
            self.n["cellage_evidencias"] += 1
            self.n[f"cellage_{efeito}"] += 1
            self.genes_cellage.add(h)
        self.n["cellage_linhas"] = len(linhas)

    # ---------------- 7g. HPA tecidos (3.8)
    def hpa_tecidos(self):
        info("HPA (expressão por tecido)...")
        mapa = {r["tecido_hpa"]: r for r in ler_tsv(TABELAS / "hpa_uberon.tsv")}
        fonte = nn("res", "HPA_tissue")
        g = self.g
        sem_map = set()
        with open(DADOS / "hpa" / "rna_tissue_consensus.tsv", encoding="utf-8") as f:
            next(f)
            for l in f:
                ens, sim, tecido, ntpm = l.rstrip("\n").split("\t")
                self.n["hpat_linhas"] += 1
                h = self.hgnc.por_ensembl.get(ens)
                if h is None:
                    h, _ = self.hgnc.resolver(sim)
                if h is None or h not in self.recorte:
                    continue
                v = Decimal(ntpm)
                if v < 1:
                    continue
                m = mapa.get(tecido)
                if m is None:
                    sem_map.add(tecido)
                    continue
                u = m["uberon_id"]
                self.tecidos[u] = m["uberon_nome"]
                grupo = "hpat_qc2" if h in self.qc2 else "hpat_resto"
                e = nn("texpr", f"{h.replace(':', '_')}_{slug(tecido)}")
                g.individuo(e, "TissueExpression", f"{self.hgnc.simbolo[h]} in {tecido} (HPA)", grupo)
                g.add(e, lh("TissueExpression.nTPM"), dec(v), grupo)
                g.add(e, lh("TissueExpression.expressesGene"), self.gene(h), grupo)
                g.add(e, lh("TissueExpression.inTissue"), nn("tissue", u.replace(":", "_")), grupo)
                g.add(e, lh("TissueExpression.measuredIn"), fonte, grupo)
                self.n["hpat_expressoes"] += 1
        for t in sorted(sem_map):
            self.log.descarta("HPA_tissue", t, "tecido fora da tabela HPA->UBERON")

    def emitir_tecidos_organismos(self):
        g = self.g
        for u, nome in sorted(self.tecidos.items()):
            no = nn("tissue", u.replace(":", "_"))
            g.individuo(no, "Tissue", nome)
            g.add(no, lh("Tissue.uberonId"), lit(u))
        for t, nome in sorted(self.organismos.items()):
            no = nn("taxon", t.replace(":", "_"))
            g.individuo(no, "Organism", nome)
            g.add(no, lh("Organism.taxonId"), lit(t))
            g.add(no, lh("Organism.name"), lit(nome))

    # ---------------- 8. HPA (3.5)
    def hpa(self):
        info("HPA (expressão por tipo celular)...")
        mapa = {r["tipo_hpa"]: r for r in ler_tsv(TABELAS / "hpa_cl.tsv")}
        fonte = nn("res", "HPA")
        g = self.g
        sem_map = set()
        with open(DADOS / "hpa" / "rna_single_cell_type.tsv", encoding="utf-8") as f:
            next(f)
            for l in f:
                ens, sim, tipo, ncpm = l.rstrip("\n").split("\t")
                self.n["hpa_linhas"] += 1
                h = self.hgnc.por_ensembl.get(ens)
                if h is None:
                    h, _ = self.hgnc.resolver(sim)
                if h is None or h not in self.recorte:
                    continue
                v = Decimal(ncpm)
                if v < 1:
                    self.n["hpa_recorte_abaixo_1"] += 1
                    continue
                m = mapa.get(tipo)
                if m is None:
                    sem_map.add(tipo)
                    continue
                cl = m["cl_id"]
                self.celulas.add(cl)
                grupo = "hpa_qc2" if h in self.qc2 else "hpa_resto"
                e = nn("expr", f"{h.replace(':', '_')}_{slug(tipo)}")
                g.individuo(e, "GeneExpression", f"{self.hgnc.simbolo[h]} in {tipo} (HPA)", grupo)
                g.add(e, lh("GeneExpression.nCPM"), dec(v), grupo)
                g.add(e, lh("GeneExpression.expressesGene"), self.gene(h), grupo)
                g.add(e, lh("GeneExpression.inCell"), nn("cell", cl.replace(":", "_")), grupo)
                g.add(e, lh("GeneExpression.measuredIn"), fonte, grupo)
                self.n["hpa_expressoes"] += 1
        for t in sorted(sem_map):
            self.log.descarta("HPA", t, "tipo celular fora da tabela HPA->CL")

    # ---------------- 9. tipos celulares, genes, estudos, populações
    def emitir_celulas(self):
        g = self.g
        for cl in sorted(self.celulas):
            t = self.cl.get(cl)
            if t is None or t["obs"]:
                self.log.descarta("CL", cl, "termo CL ausente/obsoleto no cl-basic (instanciado mesmo assim)")
            c = nn("cell", cl.replace(":", "_"))
            g.individuo(c, "CellType", (t or {}).get("nome"))
            g.add(c, lh("CellType.clId"), lit(cl))

    def emitir_genes(self):
        g = self.g
        for h in sorted(self.genes):
            no = nn("gene", h.replace(":", "_"))
            s = self.hgnc.simbolo[h]
            g.individuo(no, "Gene", s)
            g.add(no, lh("Gene.symbol"), lit(s))
            g.add(no, lh("Gene.hgncId"), lit(h))

    def emitir_estudos(self):
        g = self.g
        pmids = set(self.estudos)
        info(f"PubMed ({len(pmids)} estudos)...")
        if self.offline:
            cache = fontes_externas._ler("pubmed.json")
            titulos = {p: cache.get(p, "") for p in pmids}
        else:
            titulos = fontes_externas.titulos_pubmed(pmids, log=info)
        for p in sorted(pmids, key=int):
            e = self.estudos[p]
            titulo = titulos.get(p) or e["titulo_fonte"]
            if not titulo:
                titulo = f"PMID:{p}"
                self.log.descarta("PubMed", p, "sem título no PubMed (nome = PMID)")
            no = nn("study", f"PMID_{p}")
            g.individuo(no, "Study", titulo)
            g.add(no, lh("Study.name"), lit(titulo))
            g.add(no, lh("Study.pubmedId"), lit(p))
            for pop in sorted(e["pops"]):
                g.add(self.populacao(pop), lh("Population.participatedIn"), no)
            for f in sorted(e["fontes"]):   # relata: derivado dos relatores
                g.add(nn("res", f), lh("Dataset.reports"), no)
        for nome, no in sorted(self.populacoes.items()):
            g.individuo(no, "Population", nome)
            g.add(no, lh("Population.name"), lit(nome))

    # ---------------- saída
    def cabecalho(self, iri: str, titulo: str) -> list[ox.Triple]:
        o = ox.NamedNode(iri)
        return [
            ox.Triple(o, TIPO, ox.NamedNode(OWL + "Ontology")),
            ox.Triple(o, ox.NamedNode(OWL + "imports"), ox.NamedNode(MODELO_IRI)),
            ox.Triple(o, LABEL, lit(titulo)),
            ox.Triple(o, ox.NamedNode(DCT + "created"), ox.Literal(date.today().isoformat(), datatype=ox.NamedNode(XSD + "date"))),
            ox.Triple(o, ox.NamedNode(DCT + "source"), lit("Gerado por scripts/instanciar.py; versões das fontes em VERSOES.txt")),
        ]

    def gravar(self):
        SAIDA.mkdir(exist_ok=True)
        (SAIDA / "log").mkdir(exist_ok=True)
        t = self.g.triplas
        tudo = self.cabecalho(INST_IRI, "Human Longevity: instances") + [x for v in t.values() for x in v]
        (SAIDA / "longevidadehumana-instancias.ttl").write_bytes(
            ox.serialize(tudo, format=ox.RdfFormat.TURTLE, prefixes=PREFIXOS))
        amostra = (self.cabecalho(INST_IRI + "-amostra", "Human Longevity: sample (GAF, HPA, Reactome and HCOP only for the CQ2 genes)")
                   + t["base"] + t["gaf_qc2"] + t["hpa_qc2"] + t["prod_qc2"] + t["reactome_qc2"]
                   + t["hcop_qc2"] + t["hpat_qc2"])
        (SAIDA / "longevidadehumana-amostra.ttl").write_bytes(
            ox.serialize(amostra, format=ox.RdfFormat.TURTLE, prefixes=PREFIXOS))
        self.n["triplas_total"] = len(tudo)
        self.n["triplas_amostra"] = len(amostra)
        (SAIDA / "catalog-v001.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
            '<catalog prefer="public" xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">\n'
            f'    <uri name="{MODELO_IRI}" uri="../ontologia-tonto/generated/longevidadehumana.ttl"/>\n'
            f'    <uri name="{INST_IRI}" uri="longevidadehumana-instancias.ttl"/>\n'
            '</catalog>\n')
        with open(SAIDA / "log" / "descartes.tsv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(["fonte", "id", "motivo", "detalhe"])
            w.writerows(self.log.descartes)
        with open(SAIDA / "log" / "normalizacao_genes.tsv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(["fonte", "simbolo_na_fonte", "hgnc_id", "simbolo_hgnc", "metodo"])
            for (fonte, s), (h, m) in sorted(self.log.normalizacao.items()):
                w.writerow([fonte, s, h, self.hgnc.simbolo.get(h, ""), m])
        self.relatorio()

    def relatorio(self):
        n, m = self.n, self.m4
        tipos = self.g.tipos
        desc = collections.Counter()
        for (fonte, motivo), k in self.log.contagem.items():
            desc[(fonte, motivo)] += k
        hcop_por_especie = ", ".join(f"{e}: {br(n['hcop_' + e])}" for e in HCOP_ESPECIES)
        lin = [
            "# Relatório da instanciação",
            "",
            f"Gerado por `scripts/instanciar.py` em {date.today().isoformat()}. Não editar: rodar de novo.",
            "",
            "## Indivíduos por classe",
            "",
            "| Classe | Indivíduos |",
            "|---|---|",
        ] + [f"| `{k}` | {br(v)} |" for k, v in sorted(tipos.items())] + [
            "",
            f"Triplas: {br(n['triplas_total'])} no arquivo completo, {br(n['triplas_amostra'])} na amostra.",
            "",
            "## Fontes",
            "",
            "| Fonte | Número | Valor |",
            "|---|---|---|",
            f"| LongevityMap | registros no CSV | {n['lm_registros']} |",
            f"| LongevityMap | associações instanciadas | {n['lm_associacoes']} ({n['lm_Significant']} significativas, {n['lm_NotSignificant']} não) |",
            f"| LongevityMap | gene + variante / só gene / só variante | {n['lm_gene+variante']} / {n['lm_só gene']} / {n['lm_só variante']} |",
            f"| LongevityMap | nomes de gene distintos | {n['lm_nomes_gene']} |",
            f"| LongevityMap | nomes de gene que não são símbolo atual | {n['lm_nomes_gene_nao_atuais']} (resolvidos por anterior/alias: {n['lm_nomes_gene_resolvidos_hgnc']}) |",
            f"| LongevityMap | genes (hgncId) | {len(self.genes_lm)} |",
            f"| LongevityMap | rsIDs anotados pelo VEP | {n['lm_rsids_vep']} de {len(self.lm_rsids)} |",
            f"| LongevityMap | registros com vários genes e variante sem rsID (par desconhecido) | {n['lm_registros_par_ambiguo']} |",
            f"| LongevityMap | gene candidato / genoma inteiro (PMID no GWAS Catalog) | {n['lm_CandidateGeneAssociation']} / {n['lm_GenomeWideAssociation']} |",
            f"| GenAge | avaliações de curador | {n['genage_evidencias']} (com mais de um motivo: {n['genage_varios_motivos']}; símbolo antigo: {n['genage_simbolo_antigo']}) |",
            f"| Open Genes | genes na base / avaliações de curador (genes do recorte) / com hallmark / sem hallmark | {n['og_genes']} / {n['og_avaliacoes']} / {n['og_aval_com_hallmark']} / {n['og_aval_sem_hallmark']} |",
            f"| Open Genes | avaliações com mais de um hallmark / genes da GenAge fora do Open Genes | {n['og_aval_varios_hallmarks']} / {n['genage_fora_opengenes']} |",
            f"| Hallmarks | avaliações do Open Genes por hallmark | {', '.join(f'{HALLMARKS[k][0]}: {self.n_hallmark[k]}' for k in HALLMARKS)} |",
            f"| Open Genes | mudanças com a idade (aumenta / diminui) / genes | {n['og_mudancas_idade']} ({n['og_mudanca_Increased']} / {n['og_mudanca_Decreased']}) / {len(self.genes_mudanca)} |",
            f"| Open Genes | associações com síndrome progeroide / genes | {n['og_progeroides']} / {len(self.genes_progeroides)} |",
            f"| UniProt | acessos (GAF + Reactome) / isoformas (não canônicas) / cadeias e peptídeos | {n['proteinas_acessos']} / {n['isoformas']} ({n['isoformas_nao_canonicas']}) / {n['cadeias']} |",
            f"| UniProt | acessos com mais de uma isoforma / isoformas de mais de um gene / cadeias iguais à isoforma (fora) | {n['proteinas_com_varias_isoformas']} / {n['isoformas_varios_genes']} / {n['cadeias_iguais_a_isoforma']} |",
            f"| UniProt | acessos cuja canônica não tem transcrito (anotação vai para outra isoforma) | {n['acessos_canonica_sem_transcrito']} |",
            f"| Ensembl | transcritos (codificantes / outros) / genes do recorte com mais de um | {br(n['transcritos'])} ({br(n['transcritos_codificantes'])} / {br(n['transcritos_outros'])}) / {n['genes_com_varios_transcritos']} |",
            f"| Reactome | linhas / participações / vias anotadas / vias com ancestrais / genes do recorte | {br(n['reactome_linhas'])} / {br(n['reactome_participacoes'])} / {n['reactome_vias_usadas']} / {n['reactome_vias']} / {n['reactome_genes']} |",
            f"| HCOP | predições (suporte ≥ {HCOP_SUPORTE_MIN}) / genes humanos / genes de organismo modelo | {br(n['hcop_predicoes'])} / {n['hcop_genes_humanos']} / {br(n['hcop_genes_modelo'])} |",
            f"| HCOP | predições por organismo | {hcop_por_especie} |",
            f"| HCOP | abaixo do suporte mínimo (fora) | {br(n['hcop_abaixo_suporte'])} |",
            f"| Open Genes | genes do recorte consultados / experimentos / PMID achado pelo DOI | {n['og_genes_consultados']} / {n['og_experimentos']} / {n['og_exp_pmid_por_doi']} |",
            f"| Open Genes | experimentos que aumentam / diminuem / sem efeito | {n['og_exp_Increases']} / {n['og_exp_Decreases']} / {n['og_exp_NoEffect']} |",
            f"| Open Genes | experimentos com mais de um gene-alvo | {n['og_exp_varios_genes']} |",
            f"| Open Genes | doenças / associações gene–doença (recorte) | {n['og_doencas']} / {n['og_assoc_doenca']} |",
            f"| DrugAge | linhas / experimentos / compostos | {n['drugage_linhas']} / {n['drugage_experimentos']} / {n['drugage_compostos']} |",
            f"| DrugAge | aumentam / diminuem / sem efeito | {n['drugage_Increases']} / {n['drugage_Decreases']} / {n['drugage_NoEffect']} |",
            f"| CellAge | linhas / evidências / genes | {n['cellage_linhas']} / {n['cellage_evidencias']} / {len(self.genes_cellage)} |",
            f"| CellAge | induz / inibe / incerto | {n['cellage_Induces']} / {n['cellage_Inhibits']} / {n['cellage_Unclear']} |",
            f"| HPA tecidos | linhas / expressões no recorte (nTPM ≥ 1) / tecidos | {br(n['hpat_linhas'])} / {br(n['hpat_expressoes'])} / {len(self.tecidos)} |",
            f"| Organismos | total (DrugAge, Open Genes, HCOP; inclui Homo sapiens) | {len(self.organismos)} |",
            f"| GWAS | associações | {n['gwas_associacoes']} (com parental longevity entre os traços: {n['gwas_parental']}; com mais de um traço: {n['gwas_varios_traits']}, que recebem o primeiro traço de longevidade listado) |",
            f"| GWAS | GCST / PMIDs | {n['gwas_gcst']} / {n['gwas_pmids']} |",
            f"| GWAS | estudos com população derivada (tabela `populacoes_gwas_nr.tsv`) | {n['gwas_estudos_pop_derivada']} |",
            f"| GWAS | variantes sem rsID | {n['gwas_variante_sem_rs']} |",
            f"| Variantes | total / com rsID / com gene (locatedIn) | {len(self.variantes)} / {n['variantes_rs']} / {n['variantes_com_gene']} |",
            f"| Variantes | SNV / Indel / CNV / sem tipo de alteração | {n['var_SNV']} / {n['var_Indel']} / {n['var_CNV']} / {n['var_sem_alteracao']} |",
            "| Variantes | consequência mais grave | " + " / ".join(
                f"{c} {n['var_' + c]}" for c in dict.fromkeys(c for _, c in self.CONSEQUENCIAS)) + " |",
            f"| QC2 | genes LongevityMap ∩ GenAge | {len(self.qc2)} |",
            f"| Recorte | genes LongevityMap ∪ GenAge | {len(self.recorte)} |",
            f"| GAF | linhas de processo (P) | {br(n['gaf_linhas_P'])} |",
            f"| GAF | fora: NOT / upstream / ND / ComplexPortal / outro tipo de produto / sem hgncId | {n['gaf_fora_NOT']} / {n['gaf_fora_upstream']} / {n['gaf_fora_ND']} / {n['gaf_fora_complexo']} / {n['gaf_fora_tipo_produto']} / {n['gaf_sem_hgnc']} |",
            f"| GAF | linhas no recorte / anotações (produto, termo, evidência, referência) / instanciadas | {br(n['gaf_linhas_recorte'])} / {br(n['gaf_anotacoes'])} / {br(n['gaf_anotacoes_emitidas'])} |",
            f"| GAF | anotações em cadeia / em isoforma não canônica (coluna 17) | {n['gaf_em_cadeia']} / {n['gaf_em_isoforma_nao_canonica']} |",
            f"| GAF | anotações com `basedOn` (PMID) | {br(n['gaf_baseada_em_estudo'])} |",
            f"| GO | termos anotados / processos instanciados (com ancestrais) | {br(n['go_termos_usados'])} / {br(n['go_processos'])} |",
            f"| HPA | linhas / expressões no recorte (nCPM ≥ 1) | {br(n['hpa_linhas'])} / {br(n['hpa_expressoes'])} |",
            f"| Estudos | total (LongevityMap + GWAS + GAF) | {len(self.estudos)} |",
            f"| Populações | total | {len(self.populacoes)} |",
            "",
            "## Medições para o M4 (PROBLEMAS_JUNCAO.md 3.4b)",
            "",
            "| Medida | Valor |",
            "|---|---|",
            f"| Anotações no recorte | {br(m['anotacoes_recorte'])} |",
            f"| ... com `occurs_in(CL)` | {br(m['anotacoes_com_cl'])} ({100 * m['anotacoes_com_cl'] / m['anotacoes_recorte']:.1f}%) |",
            f"| Anotações dos genes da QC2 | {br(m['anotacoes_qc2'])} |",
            f"| ... com `occurs_in(CL)` | {br(m['anotacoes_qc2_com_cl'])} ({100 * m['anotacoes_qc2_com_cl'] / m['anotacoes_qc2']:.1f}%) |",
            f"| Genes da QC2 com alguma anotação com célula | {m['genes_qc2_com_cl']} de {m['genes_qc2']} |",
            f"| Anotações em processo de organismo (GO:0032501, GO:0007568 e descendentes) | {br(m['anotacoes_processo_organismo'])} |",
            f"| ... com `occurs_in(CL)` | {br(m['anotacoes_processo_organismo_com_cl'])} |",
            f"| QC3, todas as evidências: genes da QC2 / só com anotações com célula | {m['genes_qc3_todas']} / {m['genes_qc3_so_com_cl']} |",
            f"| QC3, experimental + IBA: genes da QC2 / só com anotações com célula | {m['genes_qc3_padrao']} / {m['genes_qc3_padrao_so_com_cl']} |",
            "",
            "## Descartes e ajustes (detalhe em `log/descartes.tsv`)",
            "",
            "| Fonte | Motivo | Ocorrências |",
            "|---|---|---|",
        ] + [f"| {f} | {mo} | {k} |" for (f, mo), k in sorted(desc.items())]
        (SAIDA / "relatorio.md").write_text("\n".join(lin) + "\n", encoding="utf-8")

    def rodar(self):
        self.carregar_referencias()
        self.recursos()
        self.longevitymap()
        self.genage()
        self.hallmarks()
        self.gwas()
        self.vep_longevitymap()
        self.classificar_variantes()
        self.gaf()
        self.medir_m4()
        self.reactome()
        self.hcop()
        self.opengenes_extra()
        self.opengenes_pesquisas()
        self.drugage()
        self.cellage()
        self.hpa()
        self.hpa_tecidos()
        self.emitir_variantes()
        self.molecular()
        self.emitir_gaf()
        self.emitir_reactome()
        self.emitir_celulas()
        self.emitir_tecidos_organismos()
        self.emitir_estudos()
        self.emitir_genes()     # por último: reúne os genes citados por todos
        info("Gravando...")
        self.gravar()
        info(f"Pronto: {br(self.n['triplas_total'])} triplas. Ver instancias/relatorio.md")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="não chama as APIs; usa só dados/cache/")
    args = ap.parse_args()
    if not MODELO_TTL.exists():
        sys.exit(f"falta o modelo exportado: {MODELO_TTL} (rode node scripts/exportar_gufo.mjs)")
    Instanciador(args.offline).rodar()


if __name__ == "__main__":
    main()
