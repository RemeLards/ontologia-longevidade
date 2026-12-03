#!/usr/bin/env python3
"""Grafos de instâncias pequenos, um por pacote, para os slides (exemplos reais do grafo).

Como scripts/grafo_instancias.py: para cada figura, um punhado de indivíduos escolhidos à
mão (GRAFOS, abaixo); do arquivo de instâncias saem o tipo, alguns atributos e TODAS as
ligações entre eles. O traço da aresta segue o estereótipo da propriedade no modelo
exportado (mediação: contínuo; dependência histórica: tracejado; relação comum:
pontilhado). Cores do Tonto Visualizer: relatores em verde, o resto em vermelho.

Uso:   .venv/bin/python slides/instancias.py [figura...]
Saída: slides/figuras/inst-<pacote>.dot e .pdf (precisa do Graphviz)
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pyoxigraph as ox

RAIZ = Path(__file__).resolve().parent.parent
MODELO = RAIZ / "ontologia-tonto" / "generated" / "longevidadehumana.ttl"
INSTANCIAS = RAIZ / "instancias" / "longevidadehumana-instancias.ttl"
SAIDA = Path(__file__).resolve().parent / "figuras"

LH = "https://remelards.github.io/ontologia-longevidade/longevidadehumana#"
I = "https://remelards.github.io/ontologia-longevidade/instancias/"
GUFO = "http://purl.org/nemo/gufo#"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
MEDIACOES_PARA_TIPO = ("GeneExpression.inCell", "FunctionalAnnotation.inProcess", "TissueExpression.inTissue",
                       "PathwayParticipation.inPathway", "LifespanExperiment.inTaxon",
                       "AgeRelatedExpressionChange.inTaxon")

# figura -> {"nos": {nome no desenho: (IRI relativo, [atributos mostrados])},
#            "niveis": linhas do desenho (de cima para baixo), "dir": TB ou LR}
GRAFOS = {
    "evidencias": {
        "nos": {
            "LongevityMap": ("resource/LongevityMap", []),
            "GWAS Catalog": ("resource/GWAS", []),
            "GenAge": ("resource/GenAge", []),
            "LM_G480": ("association/LM_G480", ["LongevityAssociation.significance"]),
            "LM_G535": ("association/LM_G535", ["LongevityAssociation.significance"]),
            "GWAS_GCST009890": ("association/GWAS_GCST009890_rs429358",
                                ["LongevityAssociation.pValue", "LongevityAssociation.trait"]),
            "GWAS_GCST011100": ("association/GWAS_GCST011100_rs429358",
                                ["LongevityAssociation.pValue", "LongevityAssociation.trait"]),
            "GenAge_138": ("evidence/GenAge_138", ["CuratorAssessment.reason"]),
            "GenAge_123": ("evidence/GenAge_123", ["CuratorAssessment.reason"]),
            "rs429358": ("variant/rs429358", []),
            "E2/E3/E4": ("variant/lm_E2_E3_E4_0f152a", []),
            "APOE": ("gene/HGNC_613", []),
            "FOXO3": ("gene/HGNC_3821", []),
        },
        "niveis": [["LongevityMap", "GWAS Catalog", "GenAge"],
                   ["LM_G480", "LM_G535", "GWAS_GCST009890", "GWAS_GCST011100", "GenAge_138", "GenAge_123"],
                   ["rs429358", "E2/E3/E4"], ["APOE", "FOXO3"]],
        "invertidas": {("LM_G480", "LongevityMap"), ("LM_G535", "LongevityMap"),
                       ("GWAS_GCST009890", "GWAS Catalog"), ("GWAS_GCST011100", "GWAS Catalog"),
                       ("GenAge_138", "GenAge"), ("GenAge_123", "GenAge")},
        "dir": "LR",
    },
    "genoma": {
        "nos": {
            "APOE": ("gene/HGNC_613", ["HumanGene.hgncId"]),
            "rs429358": ("variant/rs429358", ["Variant.soType"]),
            "rs7412": ("variant/rs7412", ["Variant.soType"]),
            "E2/E3/E4": ("variant/lm_E2_E3_E4_0f152a", ["Variant.sourceLabel"]),
        },
        "niveis": [["rs429358", "rs7412", "E2/E3/E4"], ["APOE"]],
    },
    "pesquisa": {
        "nos": {
            "HAGR": ("organization/HAGR", []),
            "LongevityMap": ("resource/LongevityMap", []),
            "artigo PMID_21498624": ("publication/PMID_21498624", ["Publication.pubmedId"]),
            "estudo PMID_21498624": ("study/PMID_21498624", []),
            "coorte": ("cohort/PMID_21498624_European", ["Cohort.name"]),
            "European": ("population/European", []),
            "NHGRI-EBI": ("organization/NHGRI_EBI", []),
            "GWAS Catalog": ("resource/GWAS", []),
            "SO": ("resource/SO", []),
        },
        "niveis": [["HAGR", "NHGRI-EBI"], ["LongevityMap", "artigo PMID_21498624", "GWAS Catalog"],
                   ["estudo PMID_21498624", "SO"], ["coorte"], ["European"]],
        "invertidas": {("LongevityMap", "HAGR"), ("GWAS Catalog", "NHGRI-EBI"),
                       ("coorte", "estudo PMID_21498624")},
    },
    "biologia": {
        "nos": {
            "GO_0006641": ("process/GO_0006641", ["label"]),
            "GO_0006639": ("process/GO_0006639", ["label"]),
            "CL_0000182": ("celltype/CL_0000182", ["label"]),
            "UBERON_0002107": ("tissue/UBERON_0002107", ["label"]),
            "R-HSA-8964058": ("pathway/R-HSA-8964058", ["label"]),
            "R-HSA-8963899": ("pathway/R-HSA-8963899", ["label"]),
        },
        "niveis": [["GO_0006639", "R-HSA-8963899"], ["GO_0006641", "R-HSA-8964058"],
                   ["CL_0000182", "UBERON_0002107"]],
        "invertidas": {("GO_0006641", "GO_0006639"), ("R-HSA-8964058", "R-HSA-8963899")},
    },
    "anotacoes": {
        "nos": {
            "anotação GO": ("annotation/P02649_GO_0006641_13071e5d",
                            ["FunctionalAnnotation.evidenceCode"]),
            "P02649": ("protein/P02649", []),
            "GO_0006641": ("process/GO_0006641", ["label"]),
            "GAF": ("resource/GAF", []),
            "expressão": ("expression/HGNC_613_hepatocytes", ["GeneExpression.nCPM"]),
            "APOE": ("gene/HGNC_613", []),
            "CL_0000182": ("celltype/CL_0000182", ["label"]),
            "HPA": ("resource/HPA", []),
        },
        "niveis": [["GAF", "HPA"], ["anotação GO", "expressão"],
                   ["P02649", "GO_0006641", "APOE", "CL_0000182"]],
        "invertidas": {("anotação GO", "GAF"), ("expressão", "HPA")},
    },
    "molecular": {
        "nos": {
            "APP": ("gene/HGNC_620", []),
            "ENST00000346798": ("transcript/ENST00000346798", []),
            "P05067-1": ("protein/P05067-1", []),
            "P05067-PRO_0000000092": ("protein/P05067-PRO_0000000092", ["ProteinChain.name"]),
        },
        "niveis": [],
        "invertidas": {("ENST00000346798", "APP"), ("P05067-1", "ENST00000346798"),
                       ("P05067-PRO_0000000092", "P05067-1")},
        "dir": "LR",
    },
    "organismos": {
        "nos": {
            "APOE ~ Apoe": ("orthology/HGNC_613_MGI_88057", ["OrthologyPrediction.supportCount"]),
            "APOE": ("gene/HGNC_613", []),
            "Apoe": ("model-gene/MGI_88057", []),
            "Mus musculus": ("taxon/NCBITaxon_10090", ["Taxon.taxonId"]),
            "HCOP": ("resource/HCOP", []),
        },
        "niveis": [["HCOP"], ["APOE ~ Apoe"], ["APOE", "Apoe"], ["Mus musculus"]],
        "invertidas": {("APOE ~ Apoe", "HCOP")},
    },
    "hallmarks": {
        "nos": {
            "OpenGenes_APOE": ("evidence/OpenGenes_APOE", []),
            "APOE": ("gene/HGNC_613", []),
            "hallmark": ("hallmark/AlteredIntercellularCommunication",
                         ["AgeingHallmark.name", "AgeingHallmark.hallmarkCategory"]),
            "PMID_36599349": ("publication/PMID_36599349", []),
        },
        "niveis": [["OpenGenes_APOE"], ["APOE", "hallmark"], ["PMID_36599349"]],
    },
    "doencas": {
        "nos": {
            "APOE": ("gene/HGNC_613", []),
            "OG_182": ("disease/OG_182", ["label"]),
            "OG_141": ("disease/OG_141", ["label"]),
        },
        "niveis": [["APOE"], ["OG_182", "OG_141"]],
    },
    "evidencias-ext": {
        "nos": {
            "OpenGenes_1402": ("experiment/OpenGenes_1402",
                               ["GeneIntervention.interventionMethod", "LifespanExperiment.effect"]),
            "APOE": ("gene/HGNC_613", []),
            "Mus musculus": ("taxon/NCBITaxon_10090", []),
            "Open Genes": ("resource/OpenGenes", []),
            "PMID_11726538": ("study/PMID_11726538", []),
        },
        "niveis": [["Open Genes"], ["OpenGenes_1402"], ["APOE", "Mus musculus", "PMID_11726538"]],
        "invertidas": {("OpenGenes_1402", "Open Genes")},
    },
}


# termos de traço (GWAS Catalog e LongevityMap) -> nome legível no desenho
TRACOS = {"EFO_0007796": "parental longevity", "EFO_0009762": "healthspan",
          "OBA_VT0005372": "life span", "EFO_0005056": "age at death"}


def valor(q: ox.Quad) -> str:
    o = q.object
    if isinstance(o, ox.Literal):
        v = o.value
        if o.datatype.value.endswith("#decimal") and 0 < abs(float(v)) < 1e-3:
            return f"{float(v):.0e}"                        # p-valor: 3e-83
        if v.startswith("http"):
            termo = v.rstrip("/").split("/")[-1]            # termo EFO: EFO_0007796
            return f"{termo} ({TRACOS[termo]})" if termo in TRACOS else termo
        return v if len(v) <= 40 else v[:38] + "…"
    return o.value.split("#")[-1].split(".")[-1]   # valor de enum: GenAgeReason.HumanLink


def main(pedidas: list[str]):
    s = ox.Store()
    for p in (MODELO, INSTANCIAS):
        s.bulk_load(path=str(p), format=ox.RdfFormat.TURTLE)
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
    SAIDA.mkdir(parents=True, exist_ok=True)

    for figura, cfg in GRAFOS.items():
        if pedidas and figura not in pedidas:
            continue
        iri = {k: ox.NamedNode(I + v[0]) for k, v in cfg["nos"].items()}
        nome = {v: k for k, v in iri.items()}
        inv = cfg.get("invertidas", set())
        linhas = [
            f"digraph {figura.replace('-', '_')} {{",
            f'  graph [rankdir={cfg.get("dir", "TB")}, fontname="Helvetica", nodesep=0.3, ranksep=0.45, pad=0.05, newrank=true];',
            '  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=14, penwidth=1, margin="0.12,0.06"];',
            '  edge [fontname="Helvetica", fontsize=12, arrowsize=0.8, penwidth=1.2];',
        ]
        for k, n in iri.items():
            tipos = [q.object.value for q in s.quads_for_pattern(n, ox.NamedNode(RDF_TYPE), None)
                     if q.object.value.startswith(LH)]
            if not tipos:
                raise SystemExit(f"{figura}: {k} não existe no grafo ({n.value})")
            tipo = tipos[0]
            cor = "#b9f2a8" if tipo in relatores else "#ffc0c5"
            rotulo = [f"<b>{k}</b> : {tipo.split('#')[1]}"]
            for atr in cfg["nos"][k][1]:
                pred = ("http://www.w3.org/2000/01/rdf-schema#label" if atr == "label" else LH + atr)
                vals = sorted(valor(q) for q in s.quads_for_pattern(n, ox.NamedNode(pred), None))
                if not vals:
                    raise SystemExit(f"{figura}: {k} sem {atr}")
                curto = atr.split(".")[-1]
                rotulo.append(f'<font point-size="12">{vals[0]}</font>' if atr == "label"
                              else f'<font point-size="12">{curto} = {", ".join(vals)}</font>')
            html = "<br/>".join(r.replace("&", "&amp;") for r in rotulo)
            linhas.append(f'  "{k}" [label=<{html}>, fillcolor="{cor}"];')
        for nivel in cfg["niveis"]:
            linhas.append("  { rank=same; " + " ".join(f'"{k}";' for k in nivel) + " }")
        arestas = 0
        for k, n in iri.items():
            for q in s.quads_for_pattern(n, None, None):
                if q.object in nome and q.predicate.value.startswith(LH):
                    p = q.predicate.value
                    est = estereotipo.get(p)
                    estilo = {"mediation": "solid", "historicalDependence": "dashed"}.get(est, "dotted")
                    rel = p.split("#")[1].split(".")[-1]
                    alvo = nome[q.object]
                    extra = cfg.get("arestas", {}).get((k, alvo))
                    if extra:
                        linhas.append(f'  "{k}" -> "{alvo}" [label=" {rel}", style={estilo}, {extra}];')
                    elif (k, alvo) in inv:
                        linhas.append(f'  "{alvo}" -> "{k}" [label=" {rel}", style={estilo}, dir=back];')
                    else:
                        linhas.append(f'  "{k}" -> "{alvo}" [label=" {rel}", style={estilo}];')
                    arestas += 1
        linhas.append("}")
        dot = SAIDA / f"inst-{figura}.dot"
        dot.write_text("\n".join(linhas) + "\n", encoding="utf-8")
        if shutil.which("dot"):
            subprocess.run(["dot", "-Tpdf", str(dot), "-o", str(dot.with_suffix(".pdf"))], check=True)
        print(f"{dot.relative_to(RAIZ)}: {len(iri)} indivíduos, {arestas} ligações")


if __name__ == "__main__":
    main(sys.argv[1:])
