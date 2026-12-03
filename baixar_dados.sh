#!/usr/bin/env bash
# Baixa as fontes da Ontologia de Longevidade (ontologia-tonto/src/longevidade-humana.tonto).
#   ./dados/                 bases com instâncias (HAGR: LongevityMap, GenAge, DrugAge, CellAge;
#                            GO annotations, HGNC, HPA, GWAS, Reactome, HCOP, Ensembl)
#   ./ontologias-geneticas/  ontologias reutilizadas (GO, CL, SO, UBERON; ECO e HANCESTRO opcionais)
#
# Uso:
#   bash baixar_dados.sh               # tudo o que o modelo usa (proposta + fontes aceitas): ~390 MB baixados, ~1,3 GB descompactado
#   bash baixar_dados.sh --opcionais   # + ECO, mapeamento GAF->ECO, HANCESTRO (~3 MB; não usados ainda)
#   -f                                 # baixa de novo mesmo se o arquivo já existir
#
# Reexecutar é seguro: arquivos já baixados são pulados. Cada download é registrado em
# VERSOES.txt (data, URL, tamanho, sha256) para citar as versões no trabalho.
#
# Não são downloads (consultados pelo script de instanciação, sob demanda):
#   NCBI E-utilities (títulos dos artigos PubMed -> Estudo.nome)
#   Ensembl VEP REST (tipo SO das variantes -> Variante.tipoSO)
#   Open Genes API (hallmarks, experimentos, mudanças com a idade, síndromes progeroides)
#   UniProt REST (isoformas, referências ao Ensembl e cadeias das proteínas do GAF/Reactome)
set -euo pipefail

cd "$(dirname "$0")"
OPCIONAIS=0; FORCAR=0
for a in "$@"; do
  case "$a" in
    --opcionais) OPCIONAIS=1 ;;
    -f) FORCAR=1 ;;
    *) echo "opção desconhecida: $a" >&2; exit 1 ;;
  esac
done

D=dados
O=ontologias-geneticas
mkdir -p "$D"/{hagr,gwas,go,hgnc,hpa,reactome,hcop,ensembl} "$O"
LOG="VERSOES.txt"
echo "# Download em $(date -u +%Y-%m-%dT%H:%MZ)" >> "$LOG"

baixar() {  # baixar <pasta> <url> [nome do arquivo]
  local pasta=$1 url=$2
  local nome=${3:-$(basename "$url")}
  local arq="$pasta/$nome"
  if [[ -s $arq && $FORCAR == 0 ]]; then echo "-- já existe: $arq"; return; fi
  echo ">> $url"
  curl -fL --retry 3 --progress-bar -o "$arq.part" "$url" && mv "$arq.part" "$arq"
  echo "$arq  $url  $(stat -c %s "$arq") bytes  sha256=$(sha256sum "$arq" | cut -c1-16)" >> "$LOG"
}

# --- Bases de dados usadas pelo modelo --------------------------------------
baixar $D/hagr https://genomics.senescence.info/longevity/longevity_genes.zip   # LongevityMap  (QC1, QC2, QC5)
baixar $D/hagr https://genomics.senescence.info/genes/human_genes.zip           # GenAge-Human  (QC2)
baixar $D/go   https://current.geneontology.org/annotations/goa_human.gaf.gz    # GAF           (QC3, QC4)
baixar $D/hgnc https://storage.googleapis.com/public-download-files/hgnc/tsv/tsv/hgnc_complete_set.txt  # HGNC (normalização de genes)
baixar $D/hpa  https://www.proteinatlas.org/download/tsv/rna_single_cell_type.tsv.zip   # HPA (QC4, por expressão)

# --- Extensões de 2026-12-01 (fora da proposta; PROBLEMAS_JUNCAO.md 3.8) -----
baixar $D/hagr https://genomics.senescence.info/drugs/dataset.zip drugage.zip      # DrugAge (CompoundIntervention)
baixar $D/hagr https://genomics.senescence.info/cells/cellAge.zip                  # CellAge (SenescenceExperiment)
baixar $D/hpa  https://www.proteinatlas.org/download/tsv/rna_tissue_consensus.tsv.zip   # HPA tecidos (TissueExpression)
baixar $D/reactome https://reactome.org/download/current/UniProt2Reactome.txt       # proteína -> via (PathwayParticipation)
baixar $D/reactome https://reactome.org/download/current/ReactomePathways.txt       # nomes das vias
baixar $D/reactome https://reactome.org/download/current/ReactomePathwaysRelation.txt  # hierarquia (subpathwayOf)
HC=https://storage.googleapis.com/public-download-files/hcop
for sp in mouse rat zebrafish fruitfly c.elegans s.cerevisiae; do                 # HCOP (OrthologyPrediction)
  baixar $D/hcop $HC/human_${sp}_hcop_fifteen_column.txt.gz
done

# --- Parte molecular, 2026-12-02 (PROBLEMAS_JUNCAO.md 3.4c) -----------------
# Ensembl BioMart: todos os transcritos humanos (gene, transcrito, biotipo, canônico).
# É uma consulta (o BioMart redireciona para o arquivo da versão atual), ~32 MB.
BM_Q='<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE Query><Query virtualSchemaName="default" formatter="TSV" header="1" uniqueRows="1" datasetConfigVersion="0.6"><Dataset name="hsapiens_gene_ensembl" interface="default"><Attribute name="ensembl_gene_id"/><Attribute name="ensembl_transcript_id"/><Attribute name="transcript_biotype"/><Attribute name="transcript_is_canonical"/></Dataset></Query>'
if [[ ! -s $D/ensembl/transcritos.tsv || $FORCAR == 1 ]]; then
  echo ">> Ensembl BioMart (transcritos humanos)"
  url=$(curl -fsSL -G --data-urlencode "query=$BM_Q" -o "$D/ensembl/transcritos.tsv.part" -w '%{url_effective}' https://www.ensembl.org/biomart/martservice)
  head -1 "$D/ensembl/transcritos.tsv.part" | grep -q '^Gene stable ID' && mv "$D/ensembl/transcritos.tsv.part" "$D/ensembl/transcritos.tsv"
  echo "$D/ensembl/transcritos.tsv  ${url%%/biomart*}/biomart (consulta: gene, transcrito, biotipo, canônico)  $(stat -c %s "$D/ensembl/transcritos.tsv") bytes  sha256=$(sha256sum "$D/ensembl/transcritos.tsv" | cut -c1-16)" >> "$LOG"
else
  echo "-- já existe: $D/ensembl/transcritos.tsv"
fi

# --- Ontologias usadas pelo modelo ------------------------------------------
baixar $O https://purl.obolibrary.org/obo/go/go-basic.obo    # GO  (processos + hierarquia subprocessoDe)
baixar $O https://purl.obolibrary.org/obo/cl/cl-basic.obo    # CL  (IDs e nomes dos tipos celulares)
baixar $O https://purl.obolibrary.org/obo/so.obo             # SO  (Variante.tipoSO)
baixar $O https://purl.obolibrary.org/obo/uberon/basic.obo uberon-basic.obo   # UBERON (Tissue.uberonId)

# --- GWAS Catalog (proposta [3]; filtrado para traços de longevidade) ------
GW=https://ftp.ebi.ac.uk/pub/databases/gwas/releases/latest
baixar $D/gwas $GW/gwas-catalog-associations_ontology-annotated-full.zip   # associações (QC1, QC5)
baixar $D/gwas $GW/gwas-catalog-studies.tsv                                # estudos (Estudo)
baixar $D/gwas $GW/gwas-catalog-ancestry.tsv                               # população de cada estudo (Populacao)
baixar $D/gwas $GW/gwas-efo-trait-mappings.tsv                             # traço -> EFO (escolher o filtro)

# --- Opcionais (fora da proposta; ver documentação dos módulos) -------------
if [[ $OPCIONAIS == 1 ]]; then
  baixar $O https://purl.obolibrary.org/obo/eco.obo                     # ECO (agrupar códigos de evidência)
  baixar $O https://purl.obolibrary.org/obo/eco/gaf-eco-mapping.txt     # código GO -> termo ECO
  baixar $O https://raw.githubusercontent.com/EBISPOT/hancestro/main/hancestro.obo  # HANCESTRO (populações)
fi

# --- Descompacta --------------------------------------------------------------
for z in "$D"/hagr/*.zip; do
  [[ -f $z ]] && unzip -oq "$z" -d "${z%.zip}"
done
[[ -f $D/gwas/gwas-catalog-associations_ontology-annotated-full.zip ]] && unzip -oq "$D/gwas/gwas-catalog-associations_ontology-annotated-full.zip" -d "$D/gwas"
[[ -f $D/hpa/rna_single_cell_type.tsv.zip ]] && unzip -oq "$D/hpa/rna_single_cell_type.tsv.zip" -d "$D/hpa"
[[ -f $D/hpa/rna_tissue_consensus.tsv.zip ]] && unzip -oq "$D/hpa/rna_tissue_consensus.tsv.zip" -d "$D/hpa"

echo; echo "Pronto. Versões registradas em $LOG"; du -sh "$D"/* "$O"
