#!/usr/bin/env python3
"""Instancia a ontologia longevidadehumana com os dados das fontes.

Segue as regras de ontologia-tonto/src/PROBLEMAS_JUNCAO.md (seção 3) e
modulos/pesquisa/src/PROBLEMAS.md. Lê os arquivos baixados por baixar_dados.sh,
as tabelas manuais de tabelas/ e três APIs (PubMed, Ensembl VEP e Open Genes, com
cache em dados/cache/).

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
    "cell": INST + "cell/", "study": INST + "study/", "pop": INST + "population/",
    "assoc": INST + "association/", "evid": INST + "evidence/", "annot": INST + "annotation/",
    "expr": INST + "expression/", "res": INST + "resource/", "org": INST + "organization/",
    "hallmark": INST + "hallmark/",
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
}
CONJUNTOS = {  # id: (nome, url, mantenedor)
    "LongevityMap": ("LongevityMap", "https://genomics.senescence.info/longevity/", "HAGR"),
    "GenAge": ("GenAge-Human", "https://genomics.senescence.info/genes/", "HAGR"),
    "GWAS": ("GWAS Catalog", "https://www.ebi.ac.uk/gwas/", "NHGRI_EBI"),
    "HGNC": ("HGNC", "https://www.genenames.org/", "HGNC"),
    "GAF": ("GO Annotations (GAF)", "https://current.geneontology.org/products/pages/downloads.html", "GOC"),
    "HPA": ("Human Protein Atlas (single cell type)", "https://www.proteinatlas.org/", "HPA"),
    "OpenGenes": ("Open Genes", "https://open-genes.com/", "OpenLongevity"),
}
ONTOLOGIAS = {
    "GO": ("Gene Ontology", "https://geneontology.org/", "GOC"),
    "CL": ("Cell Ontology", "https://obofoundry.org/ontology/cl.html", "OBO"),
    "SO": ("Sequence Ontology", "https://obofoundry.org/ontology/so.html", "OBO"),
    "EFO": ("Experimental Factor Ontology", "https://www.ebi.ac.uk/efo/", "EMBL_EBI"),
}
# Usos reais de vocabulário. HPA -> CL não entra: o mapeamento é nosso.
USA_VOCABULARIO = [("GAF", "GO"), ("GAF", "CL"), ("GWAS", "EFO"), ("GWAS", "SO"), ("OpenGenes", "GO")]

# Hallmarks of aging: an expanding universe (López-Otín et al., Cell 2023; PMID 36599349).
# id: (nome no artigo, categoria). A ligação gene -> hallmark vem do Open Genes
# (PROBLEMAS_JUNCAO.md 3.3b, tabela tabelas/opengenes_hallmarks.tsv).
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
        self.evid_por_gene: dict[str, list[ox.NamedNode]] = collections.defaultdict(list)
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
        v = self.variantes.setdefault(chave, {"rs": rs, "descricoes": set(), "so": set(), "genes": set()})
        v["descricoes"].add(descricao)
        return self._no_variante(chave)

    @staticmethod
    def _no_variante(chave: str) -> ox.NamedNode:
        if re.fullmatch(r"rs\d+", chave):
            return nn("var", chave)
        fonte, _, nome = chave.partition(":")
        return nn("var", f"{fonte}_{slug(nome)}_{curto(chave)[:6]}")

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
            g.individuo(a, "LongevityAssociation", f"LongevityMap {rid}")
            g.add(a, lh("LongevityAssociation.sourceId"), lit(rid))
            g.add(a, lh("LongevityAssociation.significance"), lh(f"Significance.{significancia}"))
            g.add(a, lh("LongevityAssociation.trait"), lit(TRAIT_LM))
            for h in hgncs:
                g.add(a, lh("LongevityAssociation.evaluatesElement"), self.gene(h))
                self.genes_lm.add(h)
            for c in chaves:
                g.add(a, lh("LongevityAssociation.evaluatesElement"), self._no_variante(c))
            g.add(a, lh("LongevityAssociation.obtainedIn"), self.estudo(pmid))
            for p in pops[rotulo]:
                g.add(a, lh("LongevityAssociation.observedIn"), self.populacao(p))
                self.estudos[pmid]["pops"].add(p)
            g.add(a, lh("LongevityAssociation.recordedIn"), fonte)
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
            g.individuo(e, "AgeingEvidence", f"GenAge {gid} ({r['symbol'].strip()})")
            g.add(e, lh("AgeingEvidence.sourceId"), lit(gid))
            for m in motivos:
                g.add(e, lh("AgeingEvidence.reason"), lh(f"GenAgeReason.{m}"))
            g.add(e, lh("AgeingEvidence.aboutGene"), self.gene(h))
            g.add(e, lh("AgeingEvidence.curatedBy"), fonte)
            self.genes_genage.add(h)
            self.evid_por_gene[h].append(e)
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
                elif h in self.genes_genage:
                    self.log.descarta("OpenGenes", it["symbol"], "mecanismo sem hallmark correspondente", m)
        og_hgnc = {self.hgnc.resolver(it["symbol"], it["ncbiId"] or None)[0] for it in og}
        self.n_hallmark = collections.Counter()
        for h, evids in self.evid_por_gene.items():
            hs = por_gene.get(h, set())
            if h not in og_hgnc:
                self.n["genage_fora_opengenes"] += 1
            for e in evids:
                for hid in sorted(hs):
                    g.add(e, lh("AgeingEvidence.explainedBy"), nn("hallmark", hid))
                    self.n_hallmark[hid] += 1
                self.n["genage_com_hallmark" if hs else "genage_sem_hallmark"] += 1
            if len(hs) > 1:
                self.n["genage_varios_hallmarks"] += 1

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
            g.individuo(a, "LongevityAssociation", f"GWAS {idf}")
            g.add(a, lh("LongevityAssociation.sourceId"), lit(idf))
            g.add(a, lh("LongevityAssociation.significance"), lh("Significance.Significant"))
            g.add(a, lh("LongevityAssociation.trait"), lit(trait))
            if pval is not None:
                g.add(a, lh("LongevityAssociation.pValue"), dec(pval))
            for c in chaves:
                g.add(a, lh("LongevityAssociation.evaluatesElement"), self._no_variante(c))
            g.add(a, lh("LongevityAssociation.obtainedIn"), self.estudo(pmid))
            for p in anc[gc]:
                g.add(a, lh("LongevityAssociation.observedIn"), self.populacao(p))
                self.estudos[pmid]["pops"].add(p)
            g.add(a, lh("LongevityAssociation.recordedIn"), fonte)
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

    def emitir_variantes(self):
        g = self.g
        for chave, v in self.variantes.items():
            no = self._no_variante(chave)
            desc = sorted(v["descricoes"])
            g.individuo(no, "Variant", v["rs"] or desc[0])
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
                # produto -> gene: pelo ID do produto (UniProt, RNAcentral) quando a HGNC
                # o liga a um gene só; senão, pelo símbolo da coluna 3 (3.1)
                h = None
                if col[0] == "UniProtKB":
                    hs = self.hgnc.por_uniprot.get(col[1].split("-")[0], set())
                elif col[0] == "RNAcentral":
                    hs = self.hgnc.por_rnacentral.get(col[1].split("_")[0], set())
                else:
                    hs = set()
                if len(hs) == 1:
                    h = next(iter(hs))
                if h is None:
                    h, _ = self.hgnc.resolver(col[2])
                if h is None:
                    c["gaf_sem_hgnc"] += 1
                    continue
                c["gaf_linhas_filtradas"] += 1
                if h not in recorte:
                    continue
                c["gaf_linhas_recorte"] += 1
                go = self.go_alt.get(col[4], col[4])
                t = self.go.get(go)
                if t is None or t["obs"] or t.get("ns") != "biological_process":
                    self.log.descarta("GAF", f"{col[1]} {col[4]}", "termo GO ausente/obsoleto no go-basic")
                    continue
                chave = (h, go, col[6], col[5])
                a = anot.setdefault(chave, {"cl": set()})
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
        for (h, go, ev, ref), a in sorted(self.anotacoes.items()):
            grupo = "gaf_qc2" if h in self.qc2 else "gaf_resto"
            no = nn("annot", f"{h.replace(':', '_')}_{go.replace(':', '_')}_{curto(h, go, ev, ref)[:8]}")
            g.individuo(no, "FunctionalAnnotation", f"{self.hgnc.simbolo[h]} {go} {ev}", grupo)
            g.add(no, lh("FunctionalAnnotation.evidenceCode"), lit(ev), grupo)
            g.add(no, lh("FunctionalAnnotation.reference"), lit(ref), grupo)
            g.add(no, lh("FunctionalAnnotation.annotatesGene"), self.gene(h), grupo)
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
        genes_qc3 = {k[0] for k in anot if k[0] in self.qc2}
        genes_qc3_cl = {k[0] for k in com_cl if k[0] in self.qc2}
        genes_qc3p = {k[0] for k in anot if k[0] in self.qc2 and padrao(k)}
        genes_qc3p_cl = {k[0] for k in com_cl if k[0] in self.qc2 and padrao(k)}
        qc2_anot = [k for k in anot if k[0] in self.qc2]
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

    # ---------------- 9. células, genes, estudos, populações
    def emitir_celulas(self):
        g = self.g
        for cl in sorted(self.celulas):
            t = self.cl.get(cl)
            if t is None or t["obs"]:
                self.log.descarta("CL", cl, "termo CL ausente/obsoleto no cl-basic (instanciado mesmo assim)")
            c = nn("cell", cl.replace(":", "_"))
            g.individuo(c, "Cell", (t or {}).get("nome"))
            g.add(c, lh("Cell.clId"), lit(cl))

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
                g.add(no, lh("Study.observes"), self.populacao(pop))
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
        amostra = (self.cabecalho(INST_IRI + "-amostra", "Human Longevity: sample (GAF and HPA only for the CQ2 genes)")
                   + t["base"] + t["gaf_qc2"] + t["hpa_qc2"])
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
            f"| GenAge | evidências | {n['genage_evidencias']} (com mais de um motivo: {n['genage_varios_motivos']}; símbolo antigo: {n['genage_simbolo_antigo']}) |",
            f"| Open Genes | genes / evidências GenAge com hallmark / sem hallmark / gene fora do Open Genes | {n['og_genes']} / {n['genage_com_hallmark']} / {n['genage_sem_hallmark']} / {n['genage_fora_opengenes']} |",
            f"| Open Genes | evidências com mais de um hallmark | {n['genage_varios_hallmarks']} |",
            f"| Hallmarks | evidências por hallmark | {', '.join(f'{HALLMARKS[k][0]}: {self.n_hallmark[k]}' for k in HALLMARKS)} |",
            f"| GWAS | associações | {n['gwas_associacoes']} (com parental longevity entre os traços: {n['gwas_parental']}; com mais de um traço: {n['gwas_varios_traits']}, que recebem o primeiro traço de longevidade listado) |",
            f"| GWAS | GCST / PMIDs | {n['gwas_gcst']} / {n['gwas_pmids']} |",
            f"| GWAS | estudos com população derivada (tabela `populacoes_gwas_nr.tsv`) | {n['gwas_estudos_pop_derivada']} |",
            f"| GWAS | variantes sem rsID | {n['gwas_variante_sem_rs']} |",
            f"| Variantes | total / com rsID / com gene (locatedIn) | {len(self.variantes)} / {n['variantes_rs']} / {n['variantes_com_gene']} |",
            f"| QC2 | genes LongevityMap ∩ GenAge | {len(self.qc2)} |",
            f"| Recorte | genes LongevityMap ∪ GenAge | {len(self.recorte)} |",
            f"| GAF | linhas de processo (P) | {br(n['gaf_linhas_P'])} |",
            f"| GAF | fora: NOT / upstream / ND / ComplexPortal / sem hgncId | {n['gaf_fora_NOT']} / {n['gaf_fora_upstream']} / {n['gaf_fora_ND']} / {n['gaf_fora_complexo']} / {n['gaf_sem_hgnc']} |",
            f"| GAF | linhas no recorte / anotações (gene, termo, evidência, referência) | {br(n['gaf_linhas_recorte'])} / {br(n['gaf_anotacoes'])} |",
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
        self.gaf()
        self.medir_m4()
        self.hpa()
        self.emitir_variantes()
        self.emitir_gaf()
        self.emitir_celulas()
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
