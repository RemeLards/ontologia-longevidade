"""Configuração da instanciação: caminhos, recorte, critérios de filtro e catálogos fixos.

Tudo o que é decisão (limiar, traço, tabela de tradução) fica aqui, com o motivo, para
não se perder no meio do código de cada fonte.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

# --------------------------------------------------------------------------
# Caminhos
# --------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "dados"                      # baixados por baixar_dados.sh (+ cache das APIs)
OBO = RAIZ / "ontologias-geneticas"         # GO, CL, SO
TABELAS = RAIZ / "tabelas"                  # tabelas manuais de tradução
SAIDA = RAIZ / "instancias"
MODELO_TTL = RAIZ / "ontologia-tonto" / "generated" / "longevidadehumana.ttl"

# --------------------------------------------------------------------------
# Recorte de genes
# --------------------------------------------------------------------------
# Fontes cujos genes podem formar o recorte (--recorte); o padrão é o da proposta e do
# artigo. As fontes grandes (GAF, HPA, Reactome, HCOP, UniProt/Ensembl, fichas do Open
# Genes) só entram para os genes do recorte.
RECORTE_FONTES = ("longevitymap", "genage", "cellage", "opengenes")
RECORTE_PADRAO = ["longevitymap", "genage"]

# --------------------------------------------------------------------------
# LongevityMap e GWAS Catalog (PROBLEMAS_JUNCAO.md 3.2 e 3.2b)
# --------------------------------------------------------------------------
TRAIT_LM = "http://purl.obolibrary.org/obo/OBA_VT0005372"   # life span

# Traços de longevidade do GWAS. EFO_0022597 (aging) NÃO entra sozinho: no download de
# 2026-11-30 ele cobre relógios epigenéticos, idade biológica e "eyeAge" (391
# associações), que medem envelhecimento, não longevidade. Com ele fora, o recorte volta
# aos números documentados (708 / 49 / 28).
TRAITS_GWAS = ["EFO_0007796", "OBA_VT0005372", "EFO_0009762", "EFO_0005056"]
TRAITS_EXCLUIDOS = {"EFO_0008354", "EFO_0004703", "EFO_0004704", "EFO_0006527"}

# Limiar de significância genômica. O GWAS Catalog inclui associações até 1e-5; entre
# 5e-8 e 1e-5 a associação é Suggestive (evidencias.tonto, Significance).
GWAS_LIMIAR = Decimal("5e-8")

# --------------------------------------------------------------------------
# GenAge (3.3) e GAF (3.4)
# --------------------------------------------------------------------------
# Coluna "why" da GenAge -> valor do enum GenAgeReason
MOTIVOS_GENAGE = {
    "functional": "Functional", "putative": "Putative", "mammal": "Mammal",
    "downstream": "Downstream", "upstream": "Upstream", "model": "Model",
    "cell": "Cell", "human_link": "HumanLink", "human": "Human",
}

# Códigos de evidência experimentais do GO (usados só nas medições do M4)
EVIDENCIAS_EXPERIMENTAIS = {"EXP", "IDA", "IPI", "IMP", "IGI", "IEP", "HTP", "HDA", "HMP", "HGI", "HEP"}

# --------------------------------------------------------------------------
# Extensões (3.8)
# --------------------------------------------------------------------------
HCOP_ESPECIES = {  # arquivo -> autoridade do ID do gene (coluna 10)
    "mouse": "MGI", "rat": "RGD", "zebrafish": "ZFIN", "fruitfly": "FlyBase",
    "c.elegans": "WormBase", "s.cerevisiae": "SGD",
}
HCOP_SUPORTE_MIN = 2     # nº mínimo de recursos que concordam. Com 3 (corte usual para
                         # vertebrados) caem FOXO1/FOXO3 -> daf-16 (2 recursos no verme)

# Resultado no Open Genes -> (efeito, fundo genético). Em fundo de vida encurtada, o
# aumento é resgate; em fundo de vida alongada, a diminuição é epistasia: nenhum dos
# dois é efeito sobre o envelhecimento normal (evidencias.tonto, LifespanBackground)
EFEITO_OPENGENES = {
    "increases lifespan": ("Increases", "Normal"),
    "increases lifespan in animals with decreased lifespans": ("Increases", "ShortLived"),
    "decreases lifespan": ("Decreases", "Normal"),
    "decreases lifespan in animals with increased lifespans": ("Decreases", "LongLived"),
    "no change": ("NoEffect", "Normal"),
}

EFEITOS_CELLAGE = {"Induces", "Inhibits", "Unclear"}

TAXON_HUMANO = "NCBITaxon:9606"   # táxon de todo HumanGene

# --------------------------------------------------------------------------
# Hallmarks of aging: an expanding universe (López-Otín et al., Cell 2023; PMID 36599349).
# id: (nome no artigo, categoria). A ligação gene -> hallmark vem do Open Genes
# (PROBLEMAS_JUNCAO.md 3.3b, tabela tabelas/opengenes_hallmarks.tsv).
# --------------------------------------------------------------------------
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

# --------------------------------------------------------------------------
# Proveniência: organizações, conjuntos de dados e ontologias (PROBLEMAS.md, "Fontes")
# --------------------------------------------------------------------------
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
