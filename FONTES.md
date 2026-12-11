# Fontes de dados — Ontologia de Longevidade

Revisado em 2026-11-26. Links conferidos (HTTP 200).

Para baixar, use `bash baixar_dados.sh` (tudo o que o modelo usa: cerca de 390 MB
baixados e 1,3 GB descompactados), com estas opções:
- `--opcionais`: inclui ECO e HANCESTRO;
- `-f`: baixa de novo.

As versões baixadas ficam registradas em `VERSOES.txt`. O modelo é
`ontologia-tonto/src/longevidade-humana.tonto`.

## Usadas pelo modelo (download padrão)

| Fonte | Página | Arquivo | Tamanho | Na proposta? | Elemento do modelo | QC |
|---|---|---|---|---|---|---|
| LongevityMap (HAGR) | https://genomics.senescence.info/longevity/ | `longevity_genes.zip` | 25 KB | sim | `LongevityAssociation`, `Publication`, `Study`, `Cohort`, `Population` | QC1, QC2, QC5 |
| GenAge-Human (HAGR) | https://genomics.senescence.info/genes/ | `human_genes.zip` | 9 KB | sim | `CuratorAssessment` (era `AgeingEvidence`) | QC2 |
| GO Annotations (GAF) | https://current.geneontology.org/products/pages/downloads.html | `goa_human.gaf.gz` | 15 MB | como parte da GO | `FunctionalAnnotation`, `occursIn` | QC3, QC4 |
| HGNC | https://www.genenames.org/download/ | `hgnc_complete_set.txt` | 17 MB | sim | `Gene.symbol/hgncId` (normalização) | todas |
| Human Protein Atlas (single cell) | https://www.proteinatlas.org/about/download | `rna_single_cell_type.tsv.zip` | 16 MB (150 MB descompactado) | **não** | `GeneExpression` | QC4 |
| Gene Ontology | https://geneontology.org/docs/download-ontology/ | `go-basic.obo` | 32 MB | sim | `BiologicalProcess`, `subprocessOf` | QC3, QC4 |
| Cell Ontology | https://obofoundry.org/ontology/cl.html | `cl-basic.obo` | 4 MB | sim | `CellType.clId` | QC4 |
| Sequence Ontology | https://obofoundry.org/ontology/so.html | `so.obo` | 1 MB | sim | `Variant.soType` | QC1 |

## Extensões de 2026-12-01 (fora da proposta; download padrão)

Ver `PROBLEMAS_JUNCAO.md` 3.8. As fontes grandes entram recortadas nos genes da
LongevityMap e da GenAge (999 genes; número atual em `instancias/relatorio.md`), como o GAF e o HPA.

| Fonte | Página | Arquivo | Tamanho | Elemento do modelo | QC |
|---|---|---|---|---|---|
| Reactome | https://reactome.org/download-data | `UniProt2Reactome.txt`, `ReactomePathways.txt`, `ReactomePathwaysRelation.txt` | 45 MB | `Pathway`, `subpathwayOf`, `PathwayParticipation` | QC10 |
| HCOP (HGNC) | https://www.genenames.org/tools/hcop/ | `human_{mouse,rat,zebrafish,fruitfly,c.elegans,s.cerevisiae}_hcop_fifteen_column.txt.gz` (bucket `public-download-files/hcop`) | 14 MB | `ModelOrganismGene` (subkind de `Gene`), `OrthologyPrediction` | QC6 |
| DrugAge (HAGR) | https://genomics.senescence.info/drugs/ | `drugage.zip` | 45 KB | `Compound`, `CompoundIntervention` | QC13, QC14 |
| CellAge (HAGR) | https://genomics.senescence.info/cells/ | `cellAge.zip` (`cellage3.tsv`) | 22 KB | `SenescenceExperiment` | QC9 |
| HPA tissue consensus | https://www.proteinatlas.org/about/download | `rna_tissue_consensus.tsv.zip` | 5 MB (39 MB descompactado) | `Tissue`, `TissueExpression` | QC11 |
| Uberon | https://obofoundry.org/ontology/uberon.html | `uberon-basic.obo` | 12 MB | `Tissue.uberonId` (tabela `hpa_uberon.tsv`) | QC11 |

## Parte molecular, 2026-12-02 (fora da proposta; `PROBLEMAS_JUNCAO.md` 3.4c)

| Fonte | Página | Arquivo / acesso | Tamanho | Elemento do modelo | QC |
|---|---|---|---|---|---|
| Ensembl (BioMart) | https://www.ensembl.org/biomart | `dados/ensembl/transcritos.tsv` (consulta: gene, transcrito, biotipo, canônico; baixada por `baixar_dados.sh`) | 32 MB | `Transcript`, `transcribedFrom` | QC8 |
| UniProt (REST) | https://rest.uniprot.org | API (abaixo) | — | `ProteinIsoform`, `ProteinChain`, `translatedFrom`, `cleavedFrom` | QC3, QC10, QC8 |

## GWAS Catalog (proposta [3]; filtrado para traços de longevidade)

| Arquivo | Tamanho | Uso |
|---|---|---|
| `gwas-catalog-associations_ontology-annotated-full.zip` | 73 MB (750 MB descompactado) | associações (QC1, QC5). Filtro por `MAPPED_TRAIT_URI`: EFO_0007796 *parental longevity*, OBA_VT0005372 *life span*, EFO_0009762 *healthspan*, EFO_0005056 *age at death* (EFO_0022597 *aging* sozinho não entra: ver `PROBLEMAS_JUNCAO.md` 3.2b) → **708 associações, 49 estudos, 28 PMIDs** |
| `gwas-catalog-studies.tsv` | 82 MB | dados do estudo (`Study`) |
| `gwas-catalog-ancestry.tsv` | 54 MB | ancestralidade e país de cada estudo (`Cohort` recrutada de uma `Population`) |
| `gwas-efo-trait-mappings.tsv` | 19 MB | traço → EFO (conferir o filtro) |

Na página https://www.ebi.ac.uk/gwas/docs/file-downloads o servidor costuma ser lento
(~100 KB/s).

## Opcionais, fora da proposta (`--opcionais`)

| Fonte | Página | Arquivo | Tamanho | Para quê |
|---|---|---|---|---|
| ECO | https://obofoundry.org/ontology/eco.html | `eco.obo` | 1,4 MB | agrupar códigos de evidência da GO |
| Mapeamento GAF → ECO | https://github.com/evidenceontology/evidenceontology | `gaf-eco-mapping.txt` | 2 KB | código GO (IDA...) → termo ECO |
| HANCESTRO | https://github.com/EBISPOT/hancestro | `hancestro.obo` | 1 MB | padronizar rótulos de população |

## Consultadas pelo script de instanciação (APIs, sem download)

| Serviço | Endpoint | Para quê | Limite |
|---|---|---|---|
| NCBI E-utilities | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id=...` | título do artigo → `Publication.title` | 3 requisições/s sem chave |
| Ensembl VEP REST | `https://rest.ensembl.org/vep/human/id/{rsID}` | tipo SO da variante → `Variant.soType` | 15 requisições/s; existe POST em lote |
| Open Genes API | `https://open-genes.com/api/gene/search?lang=en&page=N&pageSize=500` | avaliação do gene → `CuratorAssessment`; mecanismos de envelhecimento → `explainedBy AgeingHallmark` (via `tabelas/opengenes_hallmarks.tsv`); doenças → `Gene associatedWithDisease DiseaseType` | 5 páginas; cache em `dados/cache/opengenes.json` |
| Open Genes API | `https://open-genes.com/api/gene/{símbolo}?lang=en` | experimentos de tempo de vida → `GeneIntervention` | um gene por vez, só os do recorte (465); ~6 s por gene na 1ª vez; cache em `dados/cache/opengenes_experimentos.json` |
| Open Genes API | idem | mudanças com a idade → `AgeRelatedExpressionChange`; síndromes progeroides → `ProgeroidSyndromeAssociation` (2026-12-02) | mesmos genes; cache em `dados/cache/opengenes_pesquisas.json` |
| UniProt REST | `https://rest.uniprot.org/uniprotkb/stream?query=accession:...&format=json` | isoformas, referências ao Ensembl e cadeias (`Chain`, `Peptide`) das proteínas do GAF e do Reactome | lotes de 100; cache em `dados/cache/uniprot.json` |
| NCBI E-utilities (esearch) | `.../esearch.fcgi?db=pubmed&term={DOI}[doi]` | PMID dos experimentos do Open Genes que só têm DOI | cache em `dados/cache/doi_pmid.json` |
| NCBI Taxonomy (esearch) | `.../esearch.fcgi?db=taxonomy&term={nome}[Scientific Name]` | `Taxon.taxonId` | consultado uma vez, à mão: o resultado está em `tabelas/organismos.tsv` |

## Removidas

- **`cl.owl`** (CL completa, 75 MB): só servia para o `capable_of` CL → GO, que saiu do
  modelo (cobre 342 de 3.893 tipos). A QC4 usa o GAF e o HPA.
- **CellAge** chegou a ser retirada (versão "sem cellage", por estar fora da proposta) e
  voltou em 2026-12-01 com as extensões (acima).

## Licenças

| Fonte | Licença |
|---|---|
| HAGR, GO/GAF, CL, SO, ECO, HANCESTRO | CC-BY 4.0 |
| HPA | CC-BY-SA 4.0 |
| HGNC | livre, com citação |
| GWAS Catalog | EMBL-EBI terms of use |
| Open Genes | não declarada para os dados (código MPL-2.0; artigo CC-BY 4.0): citar o artigo |
| DrugAge, CellAge (HAGR) | CC-BY 4.0 (como as outras bases da HAGR) |
| Reactome | CC-BY 4.0 |
| HCOP | livre, com citação (como a HGNC) |
| Uberon | CC-BY 3.0 |
| NCBI Taxonomy | domínio público |
| Ensembl | sem restrição (dados abertos, citar o artigo) |
| UniProt | CC-BY 4.0 |

Citar as versões e datas registradas em `VERSOES.txt`.

## Referências para o trabalho

A proposta está em `proposta.pdf`. As referências [1] a [7] são as dela.
As referências [8] a [11] entraram depois e foram aceitas.

| # | Referência | Status | Usada em |
|---|---|---|---|
| [1] | HAGR. *LongevityMap*. Artigo: Budovsky et al. 2013, *Aging Cell* 12(2):320 | proposta | QC1, QC2, QC5 |
| [2] | HAGR. *GenAge–Human*. Artigo: Tacutu et al. 2018, *NAR* 46(D1):D1083 | proposta | QC2 |
| [3] | NHGRI–EBI. *GWAS Catalog* | proposta; filtrado para longevidade | QC1, QC5 |
| [4] | Gene Ontology Consortium. *Gene Ontology (GO)* | proposta | QC3, QC4 |
| [5] | OBO Foundry. *Cell Ontology (CL)* | proposta | QC4 |
| [6] | Sequence Ontology. *Sequence Ontology (SO)* | proposta | QC1 (`soType`) |
| [7] | HUGO Gene Nomenclature Committee. *HGNC Database* | proposta | todas (normalização de genes) |
| [8] | GO Consortium / UniProt-GOA. *GO Annotations (goa_human.gaf)* | **nova**, aceita; produto da [4] | QC3, QC4 |
| [9] | *Human Protein Atlas*, single cell type. Artigo: Karlsson et al. 2021, *Science Advances* 7(31):eabh2169 | **nova**, aceita | QC4 (por expressão) |
| [10] | Ensembl. *Variant Effect Predictor (VEP)*. Artigo: McLaren et al. 2016, *Genome Biology* 17:122 | **nova**, necessária para a [6]: a LongevityMap não traz o tipo SO | QC1 (`soType`) |
| [11] | NCBI. *PubMed / E-utilities* | **nova**, só para o título do artigo | `Publication.title` |
| [12] | López-Otín C, Blasco MA, Partridge L, Serrano M, Kroemer G. Hallmarks of aging: an expanding universe. *Cell* 2023;186(2):243–278. PMID 36599349 | **nova** (2026-12-01) | `AgeingHallmark`, QC9 |
| [13] | *Open Genes*. Artigo: Rafikova et al. 2024, *NAR* 52(D1):D950 | **nova** (2026-12-01) | `CuratorAssessment`, `explainedBy`, QC9; `GeneIntervention` (QC6), `Gene associatedWithDisease DiseaseType` (QC12), `AgeRelatedExpressionChange`, `ProgeroidSyndromeAssociation` (QC7) |
| [14] | HAGR. *DrugAge*. Artigo: Barardo et al. 2017, *Aging Cell* 16(3):594 | **nova** (2026-12-01) | QC13 |
| [15] | HAGR. *CellAge*. Artigo: Avelar et al. 2020, *Genome Biology* 21:91 | **nova** (2026-12-01) | QC9 |
| [16] | *Reactome*. Artigo: Milacic et al. 2024, *NAR* 52(D1):D672 | **nova** (2026-12-01) | QC10 |
| [17] | HGNC. *HCOP*. Artigo: Eyre et al. 2007, *Briefings in Bioinformatics* 8(1):2 | **nova** (2026-12-01) | QC6 (ortólogos) |
| [18] | *Human Protein Atlas*, tissue. Artigo: Uhlén et al. 2015, *Science* 347:1260419 | **nova** (2026-12-01) | QC11 |
| [19] | *Uberon*. Artigo: Mungall et al. 2012, *Genome Biology* 13:R5 | **nova** (2026-12-01) | QC11 (`Tissue.uberonId`) |
| [20] | NCBI. *Taxonomy*. Artigo: Schoch et al. 2020, *Database* baaa062 | **nova** (2026-12-01) | `Taxon.taxonId` |
| [21] | UniProt Consortium. UniProt: the Universal Protein Knowledgebase in 2025. *NAR* 2025;53(D1):D609–D617. PMID 39552041 | **nova** (2026-12-02) | isoformas e cadeias (QC8) |
| [22] | Dyer SC et al. Ensembl 2025. *NAR* 2025;53(D1):D948–D957. PMID 39656687 | **nova** (2026-12-02) | transcritos (QC8) |
| [23] | Nadendla S et al. ECO: the Evidence and Conclusion Ontology, an update for 2022. *NAR* 2022;50(D1):D1515–D1521. PMID 34986598 | **nova** (2026-12-02), só como referência de modelagem (não baixada) | `StudyEvidence` × `CuratorAssessment` (ECO:0000006 *experimental evidence*, ECO:0000305 *curator inference used in manual assertion*) |

As opcionais (ECO, HANCESTRO) **não entram** nas referências enquanto não forem usadas.
