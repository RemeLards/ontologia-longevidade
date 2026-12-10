#!/usr/bin/env python3
"""Desenha um grafo de instâncias da ontologia (figura do artigo) a partir do grafo real.

Escolhe à mão um punhado de indivíduos em torno do gene APOE (NOS, abaixo), lê do
arquivo de instâncias os tipos, os rótulos e TODAS as ligações entre eles, e escreve
um DOT para o Graphviz. O traço de cada aresta mostra o estereótipo que o modelo
exportado dá à propriedade (subpropriedade de gufo:mediates -> contínuo,
gufo:historicallyDependsOn -> tracejado; relação comum -> pontilhado), e o rótulo, o nome.
Cores como no Tonto Visualizer: objetos em vermelho, relatores em verde, eventos em
amarelo e tipos de alta ordem em azul.

Uso:  .venv/bin/python scripts/grafo_instancias.py
Saída: paper/figuras/instancias.dot e, se houver o Graphviz (dot), .pdf e .svg
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pyoxigraph as ox

RAIZ = Path(__file__).resolve().parent.parent
MODELO = RAIZ / "ontologia-tonto" / "generated" / "longevidadehumana.ttl"
INSTANCIAS = RAIZ / "instancias" / "longevidadehumana-instancias.ttl"
SAIDA = RAIZ / "paper" / "figuras" / "instancias"

LH = "https://remelards.github.io/ontologia-longevidade/longevidadehumana#"
I = "https://remelards.github.io/ontologia-longevidade/instancias/"
GUFO = "http://purl.org/nemo/gufo#"
MEDIACOES_PARA_TIPO = ("GeneExpression.inCell", "FunctionalAnnotation.inProcess", "FunctionalAnnotation.annotatesProduct",
                       "PathwayParticipation.participant", "TissueExpression.inTissue",
                       "PathwayParticipation.inPathway", "LifespanExperiment.inTaxon",
                       "AgeRelatedExpressionChange.inTaxon")
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
RDFS_LABEL = "http://www.w3.org/2000/01/rdf-schema#label"

ALTA_ORDEM = {"AgeingHallmark", "Taxon", "Transcript", "ProteinIsoform", "ProteinChain", "BiologicalProcess"}
EVENTOS = {"Study"}

# nome curto no desenho -> IRI do indivíduo
NOS = {
    "APOE": "gene/HGNC_613",
    "rs429358": "variant/rs429358",
    "LM_G480": "association/LM_G480",
    "GWAS_GCST009890": "association/GWAS_GCST009890_rs429358",
    "PMID_21498624": "study/PMID_21498624",
    "cohort_European": "cohort/PMID_21498624_European",
    "European": "population/European",
    "PubMed_21498624": "publication/PMID_21498624",
    "LongevityMap": "resource/LongevityMap",
    "GenAge_138": "evidence/GenAge_138",
    "OpenGenes_APOE": "evidence/OpenGenes_APOE",
    "AlteredIntercellularCommunication": "hallmark/AlteredIntercellularCommunication",
    "OpenGenes_1402": "experiment/OpenGenes_1402",
    "Mus_musculus": "taxon/NCBITaxon_10090",
    "APOE~Apoe": "orthology/HGNC_613_MGI_88057",
    "Apoe": "model-gene/MGI_88057",
    "ENST00000252486": "transcript/ENST00000252486",
    "P02649": "protein/P02649",
    "P02649-PRO_0000001987": "protein/P02649-PRO_0000001987",
    "annotation_GO_0006641": "annotation/P02649_GO_0006641_13071e5d",
    "GO_0006641": "process/GO_0006641",
}

# Níveis do desenho (de cima para baixo) e ligações desenhadas "de baixo para cima"
# (dir=back): só arrumação; a direção da seta continua a da relação.
NIVEIS = [
    ["LM_G480", "GWAS_GCST009890"],
    ["LongevityMap", "cohort_European", "OpenGenes_APOE", "GenAge_138", "rs429358"],
    ["PMID_21498624", "European", "AlteredIntercellularCommunication", "APOE"],
    ["PubMed_21498624", "APOE~Apoe", "OpenGenes_1402", "ENST00000252486"],
    ["Apoe", "Mus_musculus", "P02649"],
    ["P02649-PRO_0000001987", "annotation_GO_0006641"],
    ["GO_0006641"],
]
INVERTIDAS = {("OpenGenes_1402", "APOE"), ("APOE~Apoe", "APOE"),
              ("PubMed_21498624", "PMID_21498624"), ("ENST00000252486", "APOE"), ("P02649", "ENST00000252486"),
              ("P02649-PRO_0000001987", "P02649"), ("annotation_GO_0006641", "P02649")}


def main():
    s = ox.Store()
    for p in (MODELO, INSTANCIAS):
        s.bulk_load(path=str(p), format=ox.RdfFormat.TURTLE)
    iri = {k: ox.NamedNode(I + v) for k, v in NOS.items()}
    nome = {v: k for k, v in iri.items()}
    # estereótipo de cada propriedade, pelo que o gUFO diz dela
    estereotipo = {}
    for r in s.query(f"""SELECT ?p ?sup WHERE {{ ?p <http://www.w3.org/2000/01/rdf-schema#subPropertyOf>+ ?sup .
                         FILTER(STRSTARTS(STR(?p), "{LH}")) FILTER(STRSTARTS(STR(?sup), "{GUFO}")) }}"""):
        sup = r["sup"].value.split("#")[1]
        if sup == "mediates":
            estereotipo[r["p"].value] = "mediation"
        elif sup == "historicallyDependsOn":
            estereotipo.setdefault(r["p"].value, "historicalDependence")
    # Mediações para um `type` (alta ordem): o export não as alinha a gufo:mediates
    # (gufo-alignment-dropped), mas no modelo continuam @mediation
    for p in MEDIACOES_PARA_TIPO:
        estereotipo[LH + p] = "mediation"
    relatores = {r["c"].value for r in s.query(
        f"SELECT ?c WHERE {{ ?c <http://www.w3.org/2000/01/rdf-schema#subClassOf>* <{GUFO}Relator> }}")}
    linhas = [
        "digraph instancias {",
        '  graph [rankdir=TB, fontname="Helvetica", nodesep=0.2, ranksep=0.5, pad=0.1, newrank=true];',
        '  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=15, penwidth=1];',
        '  edge [fontname="Helvetica", fontsize=13, arrowsize=0.8, penwidth=1.2];',
    ]
    for k, n in iri.items():
        tipos = [q.object.value for q in s.quads_for_pattern(n, ox.NamedNode(RDF_TYPE), None)
                 if q.object.value.startswith(LH)]
        if not tipos:
            raise SystemExit(f"{k}: indivíduo sem tipo no grafo ({n.value})")
        tipo = tipos[0]
        classe = tipo.split("#")[1]
        cor = ("#b9f2a8" if tipo in relatores else "#d6d4ff" if classe in ALTA_ORDEM
               else "#fcfad0" if classe in EVENTOS else "#ffc0c5")
        lab = [q.object.value for q in s.quads_for_pattern(n, ox.NamedNode(RDFS_LABEL), None)]
        extra = ""
        if k in ("GO_0006641", "AlteredIntercellularCommunication") and lab:
            extra = f"\\n({lab[0]})"
        linhas.append(f'  "{k}" [label="{k} :\\n{tipo.split("#")[1]}{extra}", fillcolor="{cor}"];')
    for nivel in NIVEIS:
        linhas.append("  { rank=same; " + " ".join(f'"{k}";' for k in nivel) + " }")
    n_arestas = 0
    for k, n in iri.items():
        for q in s.quads_for_pattern(n, None, None):
            if q.object in nome and q.predicate.value.startswith(LH):
                p = q.predicate.value
                rel = p.split("#")[1].split(".")[-1]
                est = estereotipo.get(p)
                lab = rel
                estilo = {"mediation": "solid", "historicalDependence": "dashed"}.get(est, "dotted")
                alvo = nome[q.object]
                if (k, alvo) in INVERTIDAS:
                    linhas.append(f'  "{alvo}" -> "{k}" [label="{lab}", style={estilo}, dir=back];')
                else:
                    linhas.append(f'  "{k}" -> "{alvo}" [label="{lab}", style={estilo}];')
                n_arestas += 1
    linhas.append("}")
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    dot = SAIDA.with_suffix(".dot")
    dot.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"{dot.relative_to(RAIZ)}: {len(iri)} indivíduos, {n_arestas} ligações")
    if shutil.which("dot"):
        for fmt in ("pdf", "svg"):
            subprocess.run(["dot", f"-T{fmt}", str(dot), "-o", str(SAIDA.with_suffix('.' + fmt))], check=True)
        print("PDF e SVG gravados")
    else:
        print("Graphviz (dot) não encontrado: só o .dot foi gravado")


if __name__ == "__main__":
    main()
