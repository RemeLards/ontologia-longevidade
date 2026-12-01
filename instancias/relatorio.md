# Relatório da instanciação

Gerado por `scripts/instanciar.py` em 2026-12-01. Não editar: rodar de novo.

## Indivíduos por classe

| Classe | Indivíduos |
|---|---|
| `AgeingEvidence` | 307 |
| `BiologicalProcess` | 7.610 |
| `CellType` | 239 |
| `Dataset` | 6 |
| `FunctionalAnnotation` | 23.114 |
| `Gene` | 1.472 |
| `GeneExpression` | 107.744 |
| `LongevityAssociation` | 1.256 |
| `Ontology` | 4 |
| `Organization` | 7 |
| `Population` | 79 |
| `Study` | 5.768 |
| `Variant` | 3.604 |

Triplas: 1.083.863 no arquivo completo, 293.816 na amostra.

## Fontes

| Fonte | Número | Valor |
|---|---|---|
| LongevityMap | registros no CSV | 550 |
| LongevityMap | associações instanciadas | 548 (274 significativas, 274 não) |
| LongevityMap | gene + variante / só gene / só variante | 427 / 116 / 5 |
| LongevityMap | nomes de gene distintos | 879 |
| LongevityMap | nomes de gene que não são símbolo atual | 90 (resolvidos por anterior/alias: 28) |
| LongevityMap | genes (hgncId) | 817 |
| LongevityMap | rsIDs anotados pelo VEP | 2843 de 2852 |
| LongevityMap | registros com vários genes e variante sem rsID (par desconhecido) | 4 |
| GenAge | evidências | 307 (com mais de um motivo: 64; símbolo antigo: 4) |
| GWAS | associações | 708 (com parental longevity entre os traços: 442; com mais de um traço: 27, que recebem o primeiro traço de longevidade listado) |
| GWAS | GCST / PMIDs | 49 / 28 |
| GWAS | estudos com população derivada (tabela `populacoes_gwas_nr.tsv`) | 3 |
| GWAS | variantes sem rsID | 15 |
| Variantes | total / com rsID / com gene (locatedIn) | 3604 / 3425 / 2715 |
| QC2 | genes LongevityMap ∩ GenAge | 125 |
| Recorte | genes LongevityMap ∪ GenAge | 999 |
| GAF | linhas de processo (P) | 204.919 |
| GAF | fora: NOT / upstream / ND / ComplexPortal / sem hgncId | 621 / 4154 / 102 / 4503 / 15404 |
| GAF | linhas no recorte / anotações (gene, termo, evidência, referência) | 23.631 / 23.114 |
| GAF | anotações com `basedOn` (PMID) | 11.948 |
| GO | termos anotados / processos instanciados (com ancestrais) | 4.644 / 7.610 |
| HPA | linhas / expressões no recorte (nCPM ≥ 1) | 3.107.242 / 107.744 |
| Estudos | total (LongevityMap + GWAS + GAF) | 5768 |
| Populações | total | 79 |

## Medições para o M4 (PROBLEMAS_JUNCAO.md 3.4b)

| Medida | Valor |
|---|---|
| Anotações no recorte | 23.114 |
| ... com `occurs_in(CL)` | 936 (4.0%) |
| Anotações dos genes da QC2 | 6.163 |
| ... com `occurs_in(CL)` | 369 (6.0%) |
| Genes da QC2 com alguma anotação com célula | 45 de 125 |
| Anotações em processo de organismo (GO:0032501, GO:0007568 e descendentes) | 2.052 |
| ... com `occurs_in(CL)` | 23 |
| QC3, todas as evidências: genes da QC2 / só com anotações com célula | 124 / 45 |
| QC3, experimental + IBA: genes da QC2 / só com anotações com célula | 124 / 42 |

## Descartes e ajustes (detalhe em `log/descartes.tsv`)

| Fonte | Motivo | Ocorrências |
|---|---|---|
| GAF | termo GO ausente/obsoleto no go-basic | 2 |
| GWAS | gene sobreposto sem hgncId (locatedIn) | 7 |
| GWAS | rsID fundido, usado o atual | 4 |
| LongevityMap | alelo ADA*2 ligado ao gene ADA2, corrigido para ADA | 1 |
| LongevityMap | alelo do APOE ligado a gene errado, corrigido para APOE | 5 |
| LongevityMap | gene sem hgncId | 63 |
| LongevityMap | rsID desconhecido no VEP (sem soType nem locatedIn) | 9 |
| LongevityMap | rsIDs colados, separados | 1 |
| LongevityMap | sem significância | 2 |
