"""Vocabulário RDF, construção de IRIs e o grafo em memória.

IRIs dos indivíduos: {INST}<tipo>/<id>, com um prefixo por tipo (gene:, var:, assoc:...).
Classes e propriedades do modelo: lh:Classe e lh:Classe.propriedade (convenção do export
do Tonto para gUFO).
"""
from __future__ import annotations

import collections
import hashlib
import re
from decimal import Decimal

import pyoxigraph as ox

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
    "ppart": INST + "pathway-participation/", "taxon": INST + "taxon/",
    "mgene": INST + "model-gene/", "ortho": INST + "orthology/", "exp": INST + "experiment/",
    "comp": INST + "compound/", "dis": INST + "disease/", "dassoc": INST + "disease-association/",
    "tissue": INST + "tissue/", "texpr": INST + "tissue-expression/", "senes": INST + "senescence/",
    "agechg": INST + "age-change/", "progeroid": INST + "progeroid/",
    "cohort": INST + "cohort/", "pub": INST + "publication/",
}

TIPO = ox.NamedNode(RDF + "type")
LABEL = ox.NamedNode(RDFS + "label")
NAMED = ox.NamedNode(OWL + "NamedIndividual")
DECIMAL = ox.NamedNode(XSD + "decimal")
BOOLEANO = ox.NamedNode(XSD + "boolean")


# --------------------------------------------------------------------------
# Nós e literais
# --------------------------------------------------------------------------
def nn(prefixo: str, local: str) -> ox.NamedNode:
    """Indivíduo: nn("gene", "HGNC_1234") -> <.../instancias/gene/HGNC_1234>."""
    return ox.NamedNode(PREFIXOS[prefixo] + local)


def lh(nome: str) -> ox.NamedNode:
    """Termo do modelo: lh("Gene.symbol") -> <...longevidadehumana#Gene.symbol>."""
    return ox.NamedNode(LH + nome)


def lit(v: str) -> ox.Literal:
    return ox.Literal(v)


def dec(v: Decimal) -> ox.Literal:
    """xsd:decimal sem zeros à direita (1.50 -> "1.5", 2.0 -> "2")."""
    s = format(v, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".") or "0"
    return ox.Literal(s, datatype=DECIMAL)


def booleano(v: bool) -> ox.Literal:
    return ox.Literal("true" if v else "false", datatype=BOOLEANO)


def sem_dois_pontos(ident: str) -> str:
    """HGNC:1234 -> HGNC_1234 (para usar um CURIE como nome local)."""
    return ident.replace(":", "_")


def slug(texto: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", texto).strip("_")
    return s or "x"


def curto(*partes: str) -> str:
    """Hash curto e estável (10 hex) de uma ou mais partes."""
    return hashlib.sha1("\x1f".join(partes).encode()).hexdigest()[:10]


# --------------------------------------------------------------------------
# Grafo
# --------------------------------------------------------------------------
class Grafo:
    """Triplas agrupadas por "grupo" para gerar o arquivo completo e a amostra.

    O grupo "base" vai para os dois arquivos. Os dados volumosos são separados em
    "<fonte>_qc2" (genes da QC2, entram na amostra) e "<fonte>_resto" (só no completo).
    A ordem de inserção é preservada: ela define a ordem no Turtle gerado.
    """

    def __init__(self):
        self.triplas: dict[str, list[ox.Triple]] = collections.defaultdict(list)
        self.tipos = collections.Counter()      # classe -> nº de indivíduos

    def add(self, s, p, o, grupo="base"):
        self.triplas[grupo].append(ox.Triple(s, p, o))

    def individuo(self, s, classe: str, rotulo: str | None = None, grupo="base"):
        """Declara s como owl:NamedIndividual da classe lh:classe, com rdfs:label."""
        self.add(s, TIPO, NAMED, grupo)
        self.add(s, TIPO, lh(classe), grupo)
        if rotulo:
            self.add(s, LABEL, lit(rotulo), grupo)
        self.tipos[classe] += 1


def grupo_qc2(fonte: str, eh_qc2) -> str:
    """Grupo de uma tripla volumosa: "<fonte>_qc2" se toca um gene da QC2."""
    return f"{fonte}_qc2" if eh_qc2 else f"{fonte}_resto"
