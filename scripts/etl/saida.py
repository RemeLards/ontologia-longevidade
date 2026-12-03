"""Gravação: Turtle completo e amostra, catálogo do Protégé, logs e relatório."""
from __future__ import annotations

import csv
import os
from datetime import date

import pyoxigraph as ox

from .config import MODELO_TTL
from .contexto import Contexto
from .rdf import DCT, INST_IRI, LABEL, MODELO_IRI, OWL, PREFIXOS, TIPO, XSD, lit
from .relatorio import escrever_relatorio

# Grupos de triplas da amostra (além de "base"): os dados volumosos só dos genes da QC2
GRUPOS_AMOSTRA = ["gaf_qc2", "hpa_qc2", "prod_qc2", "reactome_qc2", "hcop_qc2", "hpat_qc2"]


def cabecalho(iri: str, titulo: str) -> list[ox.Triple]:
    """owl:Ontology que importa o modelo."""
    o = ox.NamedNode(iri)
    return [
        ox.Triple(o, TIPO, ox.NamedNode(OWL + "Ontology")),
        ox.Triple(o, ox.NamedNode(OWL + "imports"), ox.NamedNode(MODELO_IRI)),
        ox.Triple(o, LABEL, lit(titulo)),
        ox.Triple(o, ox.NamedNode(DCT + "created"), ox.Literal(date.today().isoformat(), datatype=ox.NamedNode(XSD + "date"))),
        ox.Triple(o, ox.NamedNode(DCT + "source"), lit("Gerado por scripts/instanciar.py; versões das fontes em VERSOES.txt")),
    ]


def gravar(ctx: Contexto, m4: dict[str, int]):
    saida = ctx.saida
    (saida / "log").mkdir(parents=True, exist_ok=True)
    t = ctx.g.triplas

    tudo = cabecalho(INST_IRI, "Human Longevity: instances") + [x for v in t.values() for x in v]
    _turtle(saida / "longevidadehumana-instancias.ttl", tudo)

    amostra = cabecalho(INST_IRI + "-amostra", "Human Longevity: sample (GAF, HPA, Reactome and HCOP only for the CQ2 genes)")
    for grupo in ["base"] + GRUPOS_AMOSTRA:
        amostra += t[grupo]
    _turtle(saida / "longevidadehumana-amostra.ttl", amostra)

    ctx.n["triplas_total"] = len(tudo)
    ctx.n["triplas_amostra"] = len(amostra)
    _catalogo(ctx)
    _logs(ctx)
    escrever_relatorio(ctx, m4)


def _turtle(caminho, triplas: list[ox.Triple]):
    caminho.write_bytes(ox.serialize(triplas, format=ox.RdfFormat.TURTLE, prefixes=PREFIXOS))


def _catalogo(ctx: Contexto):
    """catalog-v001.xml: faz o Protégé achar o modelo no disco em vez de buscá-lo pelo IRI."""
    (ctx.saida / "catalog-v001.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
        '<catalog prefer="public" xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">\n'
        f'    <uri name="{MODELO_IRI}" uri="{os.path.relpath(MODELO_TTL, ctx.saida)}"/>\n'
        f'    <uri name="{INST_IRI}" uri="longevidadehumana-instancias.ttl"/>\n'
        '</catalog>\n')


def _logs(ctx: Contexto):
    with open(ctx.saida / "log" / "descartes.tsv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["fonte", "id", "motivo", "detalhe"])
        w.writerows(ctx.log.descartes)
    with open(ctx.saida / "log" / "normalizacao_genes.tsv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["fonte", "simbolo_na_fonte", "hgnc_id", "simbolo_hgnc", "metodo"])
        for (fonte, s), (h, m) in sorted(ctx.log.normalizacao.items()):
            w.writerow([fonte, s, h, ctx.hgnc.simbolo.get(h, ""), m])
