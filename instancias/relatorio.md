# Relatório da instanciação

Gerado por `scripts/instanciar.py` em 2026-12-03. Não editar: rodar de novo.

## Indivíduos por classe

| Classe | Indivíduos |
|---|---|
| `AgeRelatedExpressionChange` | 1.744 |
| `AgeingHallmark` | 12 |
| `BiologicalProcess` | 7.610 |
| `CandidateGeneAssociation` | 526 |
| `CellType` | 239 |
| `Cohort` | 374 |
| `Compound` | 1.043 |
| `CompoundIntervention` | 3.388 |
| `CuratorAssessment` | 771 |
| `Dataset` | 12 |
| `DiseaseType` | 370 |
| `FunctionalAnnotation` | 23.242 |
| `GeneExpression` | 107.744 |
| `GeneIntervention` | 1.645 |
| `GenomeWideAssociation` | 730 |
| `HumanGene` | 2.160 |
| `ModelOrganismGene` | 5.515 |
| `Ontology` | 5 |
| `Organization` | 9 |
| `OrthologyPrediction` | 6.257 |
| `Pathway` | 2.014 |
| `PathwayParticipation` | 6.990 |
| `Population` | 79 |
| `ProgeroidSyndromeAssociation` | 18 |
| `ProteinChain` | 533 |
| `ProteinIsoform` | 1.978 |
| `Publication` | 7.912 |
| `SenescenceExperiment` | 949 |
| `Study` | 2.469 |
| `Taxon` | 53 |
| `Tissue` | 51 |
| `TissueExpression` | 37.542 |
| `Transcript` | 28.469 |
| `Variant` | 3.602 |

Triplas: 1.839.010 no arquivo completo, 537.055 na amostra.

## Fontes

| Fonte | Número | Valor |
|---|---|---|
| LongevityMap | registros no CSV | 550 |
| LongevityMap | associações instanciadas | 548 (274 significativas, 274 não) |
| LongevityMap | gene + variante / só gene / só variante | 425 / 118 / 5 |
| LongevityMap | nomes de gene distintos | 879 |
| LongevityMap | nomes de gene que não são símbolo atual | 90 (resolvidos por anterior/alias: 28) |
| LongevityMap | genes (hgncId) | 817 |
| LongevityMap | rsIDs anotados pelo VEP | 2843 de 2852 |
| LongevityMap | registros com vários genes e variante sem rsID (par desconhecido) | 3 |
| LongevityMap | registros corrigidos (`tabelas/correcoes_longevitymap.tsv`) / suspeitas novas do detector (alelo ligado ao gene errado?) | 6 / 0 |
| LongevityMap | gene candidato / genoma inteiro (PMID no GWAS Catalog) | 526 / 22 |
| GenAge | avaliações de curador | 307 (com mais de um motivo: 64; símbolo antigo: 4) |
| Open Genes | genes na base / avaliações de curador (genes do recorte) / com hallmark / sem hallmark | 2405 / 464 / 353 / 111 |
| Open Genes | avaliações com mais de um hallmark / genes da GenAge fora do Open Genes | 177 / 24 |
| Hallmarks | avaliações do Open Genes por hallmark | genomic instability: 95, telomere attrition: 27, epigenetic alterations: 147, loss of proteostasis: 55, disabled macroautophagy: 10, deregulated nutrient-sensing: 56, mitochondrial dysfunction: 74, cellular senescence: 29, stem cell exhaustion: 18, altered intercellular communication: 87, chronic inflammation: 45, dysbiosis: 0 |
| Open Genes | mudanças com a idade (aumenta / diminui) / genes | 1744 (813 / 931) / 337 |
| Open Genes | associações com síndrome progeroide / genes | 18 / 14 |
| UniProt | acessos (GAF + Reactome) / isoformas (não canônicas) / cadeias e peptídeos | 916 / 1978 (1081) / 533 |
| UniProt | acessos com mais de uma isoforma / isoformas de mais de um gene / cadeias iguais à isoforma (fora) | 490 / 5 / 541 |
| UniProt | acessos cuja canônica não tem transcrito (anotação vai para outra isoforma) | 14 |
| Ensembl | transcritos (codificantes / outros) / genes do recorte com mais de um | 28.469 (17.531 / 10.938) / 946 |
| Reactome | linhas / participações / vias anotadas / vias com ancestrais / genes do recorte | 7.118 / 6.990 / 1484 / 2014 / 764 |
| HCOP | predições (suporte ≥ 2) / genes humanos / genes de organismo modelo | 6.257 / 944 / 5.515 |
| HCOP | predições por organismo | mouse: 1.131, rat: 1.027, zebrafish: 1.791, fruitfly: 1.019, c.elegans: 964, s.cerevisiae: 325 |
| HCOP | abaixo do suporte mínimo (fora) | 6.927 |
| Open Genes | genes do recorte consultados / experimentos / PMID achado pelo DOI | 464 / 1645 / 1441 |
| Open Genes | experimentos que aumentam / diminuem / sem efeito | 1021 / 541 / 83 |
| Open Genes | fundo normal: aumentam / diminuem; resgate (aumenta em vida encurtada) / epistasia (diminui em vida alongada) | 976 / 521; 45 / 20 |
| Open Genes | experimentos com mais de um gene-alvo | 120 |
| Open Genes | doenças / associações gene–doença (recorte) | 370 / 541 |
| DrugAge | linhas / experimentos / compostos | 3423 / 3388 / 1043 |
| DrugAge | aumentam / diminuem / sem efeito | 1813 / 455 / 1120 |
| CellAge | linhas / evidências / genes | 949 / 949 / 866 |
| CellAge | induz / inibe / incerto | 417 / 510 / 22 |
| HPA tecidos | linhas / expressões no recorte (nTPM ≥ 1) / tecidos | 1.026.292 / 37.542 / 51 |
| Táxons | total (DrugAge, Open Genes, HCOP; inclui Homo sapiens, táxon dos genes humanos) | 53 |
| GWAS | associações significativas (p ≤ 5E-8) / sugestivas | 180 / 528 |
| GWAS | associações | 708 (com parental longevity entre os traços: 442; com mais de um traço: 27, que recebem o primeiro traço de longevidade listado) |
| GWAS | GCST / PMIDs | 49 / 28 |
| GWAS | estudos com população derivada (tabela `populacoes_gwas_nr.tsv`) | 3 |
| GWAS | variantes sem rsID | 15 |
| Variantes | total / com rsID / com gene (locatedIn) | 3602 / 3425 / 2714 |
| Variantes | SNV / Indel / sem tipo de alteração | 3433 / 44 / 125 |
| Variantes | consequência mais grave | SpliceVariant 38 / NonsenseVariant 9 / FrameshiftVariant 3 / CodingVariant 3 / MissenseVariant 226 / SynonymousVariant 77 / NoncodingVariant 3057 |
| QC2 | genes LongevityMap ∩ GenAge | 125 |
| Recorte | genes de longevitymap ∪ genage (`--recorte`) | 999 |
| Recorte | genes da CellAge fora do recorte (sem GAF, HPA, Reactome, HCOP, Open Genes) | 695 |
| GAF | linhas de processo (P) | 204.919 |
| GAF | fora: NOT / upstream / ND / ComplexPortal / outro tipo de produto / sem hgncId | 621 / 4154 / 102 / 4503 / 0 / 15398 |
| GAF | linhas no recorte / anotações (produto, termo, evidência, referência) / instanciadas | 23.631 / 23.319 / 23.242 |
| GAF | anotações em cadeia / em isoforma não canônica (coluna 17) | 477 / 153 |
| GAF | anotações com `basedOn` (PMID) | 12.071 |
| GO | termos anotados / processos instanciados (com ancestrais) | 4.644 / 7.610 |
| HPA | linhas / expressões no recorte (nCPM ≥ 1) | 3.107.242 / 107.744 |
| Publicações | total (PMIDs das evidências, do GAF e a revisão dos hallmarks) | 7912 |
| Estudos | relatados por evidências (LongevityMap, GWAS, Open Genes, DrugAge, CellAge) | 2469 |
| Coortes | total / com tamanho (GWAS) | 374 / 54 |
| Populações | total | 79 |

## Medições para o M4 (PROBLEMAS_JUNCAO.md 3.4b)

| Medida | Valor |
|---|---|
| Anotações no recorte | 23.319 |
| ... com `occurs_in(CL)` | 941 (4.0%) |
| Anotações dos genes da QC2 | 6.199 |
| ... com `occurs_in(CL)` | 371 (6.0%) |
| Genes da QC2 com alguma anotação com célula | 45 de 125 |
| Anotações em processo de organismo (GO:0032501, GO:0007568 e descendentes) | 2.072 |
| ... com `occurs_in(CL)` | 23 |
| QC3, todas as evidências: genes da QC2 / só com anotações com célula | 124 / 45 |
| QC3, experimental + IBA: genes da QC2 / só com anotações com célula | 124 / 42 |

## Descartes e ajustes (detalhe em `log/descartes.tsv`)

| Fonte | Motivo | Ocorrências |
|---|---|---|
| DrugAge | registro repetido na fonte (mantido à parte, com sufixo) | 7 |
| DrugAge | sem variação do tempo de vida | 35 |
| Ensembl | classe da variante desconhecida (fica sem SNV/Indel) | 24 |
| Ensembl | gene sem transcritos no Ensembl ou sem hgncId | 128 |
| GAF | produto sem transcrito no Ensembl (anotação fora) | 72 |
| GAF | termo GO ausente/obsoleto no go-basic | 2 |
| GWAS | gene sobreposto sem hgncId (locatedIn) | 7 |
| GWAS | rsID fundido, usado o atual | 4 |
| LongevityMap | erro de curadoria corrigido (correcoes_longevitymap.tsv) | 6 |
| LongevityMap | gene sem hgncId | 63 |
| LongevityMap | rsID desconhecido no VEP (sem soType nem locatedIn) | 9 |
| LongevityMap | rsIDs colados, separados | 1 |
| LongevityMap | sem significância | 2 |
| LongevityMap | variante é o símbolo antigo do gene (só gene) | 2 |
| OpenGenes | PMID malformado (usado o DOI) | 1 |
| OpenGenes | doença sem nome ou código CID | 33 |
| OpenGenes | experimento sem PMID (nem por DOI) | 3 |
| OpenGenes | experimento sem método de intervenção | 82 |
| OpenGenes | mudança sem amostra | 8 |
| OpenGenes | mudança sem direção | 16 |
| OpenGenes | organismo fora da tabela | 1 |
| OpenGenes | registro repetido na fonte (mantido à parte, com sufixo) | 21 |
| OpenGenes | registro sem PMID (nem por DOI) | 11 |
| OpenGenes | resultado não é efeito no tempo de vida | 157 |
| OpenGenes | síndrome sem nome ou sem PMID (nem por DOI) | 1 |
| Reactome | produto sem transcrito no Ensembl (participação fora) | 120 |
| UniProt | cadeia com posição incerta | 10 |
| UniProt | isoforma sem transcrito no Ensembl (fora) | 23 |
| UniProt | transcrito ausente do Ensembl atual | 321 |
| variantes | rótulo sem tipo de alteração claro (fica sem SNV/Indel) | 101 |
