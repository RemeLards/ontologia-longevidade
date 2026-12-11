# Avaliação do modelo

> **Numeração das QCs.** Este documento usa a numeração anterior a 2026-12-10. Para achar a
> consulta atual em `consultas/`: 1 a 5 iguais; 7 → 6; 13 → 7; 14 → 8; 6 e 12 → 9; 11 → 10;
> 10 → 11; 9 → 12; 8 → 13. A QC14 atual é nova (compostos que prolongam a vida em mais de um táxon).

Modelo avaliado: `ontologia-tonto/src/longevidade-humana.tonto` (ontologia
`longevidadehumana`), em 2026-11-26. Desde 2026-12-02 esse arquivo só tem o cabeçalho e a
lista de pacotes; as declarações estão em `ontologia-tonto/src/pacotes/` (um arquivo por assunto).

Documentos relacionados:

| Documento | Conteúdo |
|---|---|
| `proposta.pdf` | Proposta: escopo, fontes e QCs |
| `FONTES.md` | Fontes, downloads e **referências do trabalho** |
| `ontologia-tonto/src/PROBLEMAS_JUNCAO.md` | Problemas de modelagem (M1–M3) e notas de implementação |
| `REFERENCIA_ONTOUML.md` | Regras do OntoUML |
| `REVISAO_2026-12-03.md` | Revisão do modelo e do pipeline (2026-12-03) e as correções feitas |

A avaliação anterior, do `ontologia.tonto` antigo e da `proposta-ontouml/`, está no
histórico do git (commit `f8469b4`). Os rascunhos dos módulos `modulos/biologia` e
`modulos/pesquisa` (com `FONTES_FORA_DA_PROPOSTA.md` e `PROBLEMAS.md`), já incorporados
ao modelo e a `PROBLEMAS_JUNCAO.md`, foram removidos no commit `530ddec`.

---

## 1. Resumo

O modelo cobre tudo o que a proposta promete: genes, variantes, associações com
longevidade, processos biológicos, tipos celulares e a **fonte de cada registro**.
Todas as QCs têm caminho no modelo, e as decisões foram conferidas contra os dados
reais.

**Estado (2026-12-03):** revisão crítica do modelo e do pipeline, com as correções
(táxon, gene de qualquer espécie, publicação, coorte, significância do GWAS) em
`REVISAO_2026-12-03.md`. **Estado (2026-12-02):** hierarquia de evidências e parte molecular (seção 7d), a
partir da revisão do modelo. **Estado (2026-12-01):** extensões fora da proposta (hallmarks, QC6; fontes novas,
QC7–QC12; seções 7b e 7c). **Estado (2026-11-30):** o modelo valida no Tonto e exporta para gUFO (seção 6); a
instanciação, as consultas SPARQL e o artigo estão feitos (seção 7). Falta a revisão dos
autores (tabelas manuais, texto) e abrir no Protégé.

## 2. Estrutura

| Parte | Elementos |
|---|---|
| Biologia | `category GenomicElement` → kinds `Gene` (subkinds `HumanGene`, `ModelOrganismGene`; `ofTaxon`, 2026-12-03), `Variant`; kinds `BiologicalProcess`, `Pathway`, `Tissue`, `Compound`, `Disease`, `Organism` (sem instâncias); `type Taxon` instanciado por `kind Organism` (2026-12-03); `type CellType` instanciado por `kind Cell` (`@instantiation`) |
| Parte molecular (2026-12-02) | `category GeneProduct` → kinds `Transcript`, `Protein` (subkinds `ProteinIsoform`, `ProteinChain`); kind `PrimaryTranscript`; eventos `Transcription`, `RNAProcessing` (parte `@structural` [0..1]: evento `Splicing`), `Translation`, `ProteinProcessing` (não instanciados, M8) |
| Proveniência | `Organization`; `category InformationResource` → kinds `Dataset`, `Ontology`; `event Study`; `collective Population` com membros `kind Person` (`@membership`), que participa do estudo (`@participation`) |
| Evidências (relatores, 2026-12-02) | `AgeingEvidence` → `StudyEvidence` (desenho do estudo: `LongevityAssociation` → `CandidateGeneAssociation`/`GenomeWideAssociation`; `LifespanExperiment` → `GeneIntervention`/`CompoundIntervention`; `SenescenceExperiment`; `AgeRelatedExpressionChange`; `ProgeroidSyndromeAssociation`) e `CuratorAssessment` (GenAge, Open Genes) |
| Outros fatos (relatores) | `FunctionalAnnotation` (GAF), `GeneExpression` (HPA), `PathwayParticipation` (Reactome), `OrthologyPrediction` (HCOP), `TissueExpression` (HPA tecidos) |
| Hallmarks | kind `AgeingHallmark` (12 instâncias, López-Otín et al. 2023) |
| Enums | `Significance` (com `Suggestive`, 2026-12-03), `GenAgeReason`, `HallmarkCategory`, `LifespanEffect`, `LifespanBackground` (2026-12-03), `SenescenceEffect`, `ChangeDirection` |
| Relações comuns | `locatedIn`, `subprocessOf`, `occursIn`, `explainedBy`, `describedIn`, `subpathwayOf`, `ofTaxon`, `maintainedBy`, `usesVocabulary`, `reports` |
| Dependência histórica | `basedOn` (anotação → estudo); `reportedIn` (evidência de estudo → estudo); `transcribedFrom`, `translatedFrom`, `cleavedFrom` (cadeia molecular) |
| Participação e criação (eventos) | `templateIn`, `processedIn`, `translatedIn`, `cleavedIn`; `createdInTranscription`, `createdInProcessing`, `createdInTranslation`, `createdInCleavage` |

**Regras seguidas em todo o modelo:**
- todo relator media a base que afirma o fato;
- não há `@material`;
- termos GO e CL entram como instância ou atributo, não como classe.

## 3. O que está bom

| Ponto | Por quê |
|---|---|
| Fonte de cada registro | Todo relator tem `@mediation [1]` para o `Dataset`. Cumpre o escopo da proposta e dá a base da QC5 |
| `Gene` e `Variant` como kinds + category | Identidades diferentes, e o relator aponta para "gene ou variante" sem subkinds artificiais |
| Relatores justificados | Cada um tem atributos próprios (significância, motivo, evidência, nCPM) e pode se repetir para o mesmo par de entidades |
| Hierarquia da GO (`subprocessOf`) | Sem ela a QC3 perde metade dos genes (217 contra 475 em "DNA repair") |
| Opcional só quando o domínio permite | Falta de dado de uma base é tratada no script (normaliza, deriva ou descarta), não no modelo. Sobram como opcionais só `rsId`, `soType`, `pValue`, `locatedIn`, `occursIn` e `basedOn` |
| QC4 com dois caminhos | O curado (GO + CL, dentro da proposta) e o por expressão (HPA) |
| Cardinalidades | Conferidas contra os dados: `reference [1]`, `basedOn [0..1]`, `evaluatesElement [1..*]`... |

## 4. Cobertura das questões de competência

| QC | Caminho no modelo | Fontes | Situação |
|---|---|---|---|
| QC1 genes e variantes associados | `LongevityAssociation —evaluatesElement→ Gene/Variant`, filtrando `significance = Significant` (e `trait`; `pValue` no GWAS) | LongevityMap, GWAS, SO (CONTEXT do GWAS; VEP na LongevityMap) | ✔ |
| QC2 LongevityMap ∩ GenAge | Gene com `LongevityAssociation` **e** `CuratorAssessment` da GenAge (gene fora da GenAge não tem avaliação) | LongevityMap, GenAge, HGNC | ✔ 125 genes |
| QC3 processos GO | `Gene ← transcribedFrom ← Transcript (← translatedFrom ← ProteinIsoform (← cleavedFrom ← ProteinChain)) ← FunctionalAnnotation → BiologicalProcess`, subindo por `subprocessOf*` | GO, GAF | ✔ 122/125 genes anotados |
| QC4 tipos celulares | (a) `FunctionalAnnotation —occursIn→ CellType`; (b) `Gene ← GeneExpression → CellType` | CL + GAF; HPA | ✔ (a) parcial: 46/125; (b) amplo |
| QC5 resultados compartilhados | Mesmo gene, variante ou estudo em relatores de bases diferentes (`recordedIn`, `annotatedIn`, `measuredIn`) | todas | ✔ LongevityMap × GWAS: 29 rsIDs, 61 genes, 7 PMIDs |
| QC6 hallmarks (nova, fora da proposta) | `AgeingEvidence —explainedBy→ AgeingHallmark` (opcional); instanciado nas avaliações do Open Genes | Open Genes, López-Otín et al. 2023 | ✔ 103/125 genes da QC2 com hallmark (seções 7b, 7d) |
| QC7 experimentos em organismo modelo (nova) | `Gene ← targetsGene ← GeneIntervention → inTaxon → Taxon`; ortólogo por `OrthologyPrediction` | Open Genes, HCOP | ✔ 84/125 genes da QC2 (seção 7c) |
| QC8 compostos que prolongam a vida (nova) | `Compound ← testsCompound ← CompoundIntervention → inTaxon` | DrugAge | ✔ 704 compostos com algum aumento |
| QC9 doenças (nova) | `Gene → associatedWithDisease → DiseaseType` (relação comum, desde 2026-12-02) | Open Genes | ✔ 77/125 genes |
| QC10 tecidos (nova) | `Gene ← expressesGene ← TissueExpression → inTissue → Tissue` | HPA tecidos, UBERON | ✔ 122/125 genes |
| QC11 vias (nova) | `Gene ← (cadeia molecular) ← GeneProduct ← participant ← PathwayParticipation → Pathway`, subindo por `subpathwayOf*` | Reactome | ✔ 27 vias de topo |
| QC12 senescência (nova) | `Gene ← concernsGene ← SenescenceExperiment` (+ hallmark da QC6) | CellAge | ✔ 48/125 genes |
| QC13 tipos de evidência (nova, 2026-12-02) | todos os subtipos de `AgeingEvidence` que envolvem o gene | LongevityMap, GWAS, Open Genes, CellAge, GenAge | ✔ 119/125 genes com evidência além de associação e curadoria |
| QC14 do gene à proteína (nova, 2026-12-02) | `Gene ← transcribedFrom ← Transcript ← translatedFrom ← ProteinIsoform ← cleavedFrom ← ProteinChain`, com as anotações de cada nível | Ensembl, UniProt, GAF | ✔ 125 genes; 60 com cadeias, 67 com mais de uma isoforma |

## 5. O que falta, em ordem

| # | Tarefa | Situação |
|---|---|---|
| 1 | **Validar na extensão** (painel *Problems*) até zerar os erros | **feito**: 0 erros, 0 warnings; 3 hints aceitos e justificados (seção 7e) |
| 2 | **GWAS**: entra filtrado para longevidade, com `trait`, `pValue` e `observedIn [1..*]`; `Study` = artigo (PMID) | **feito**; `aging` (EFO_0022597) sozinho saiu do filtro (`PROBLEMAS_JUNCAO.md` 3.2b) |
| 3 | Rodar `bash baixar_dados.sh -f` para registrar as versões | **feito** (2026-11-26, 1,2 GB) |
| 4 | Tabelas manuais: HPA → CL (155 tipos) e normalização de populações (81 rótulos) | **rascunho feito**, falta revisão: `tabelas/hpa_cl.tsv` (122 exatos, 33 aproximados), `tabelas/populacoes_longevitymap.tsv` (81 → 62), `tabelas/populacoes_gwas_nr.tsv` (3 estudos) |
| 5 | Exportar gUFO (`Tonto: Export to gUFO...` ou `node scripts/exportar_gufo.mjs`) e abrir no Protégé | export **feito**; HermiT (via ROBOT) sem inconsistência nem classe insatisfatível no modelo + gUFO; falta abrir no Protégé (usar `instancias/longevidadehumana-amostra.ttl`) |
| 6 | Script de instanciação, seguindo as regras de `PROBLEMAS_JUNCAO.md` seção 3 | **feito**: `scripts/instanciar.py` → `instancias/` (seção 7) |
| 6b | Decidir o M4 (`occursIn` como mediation?) com os números do recorte (`PROBLEMAS_JUNCAO.md` 3.4b) | **decidido**: continua relação comum (só 4% das anotações têm célula; seção 7) |
| 7 | Uma consulta SPARQL por QC (`consultas/qc1.rq` … `qc5.rq`) | **feito**, com variações (`qc2_sem_putative`, `qc3_hierarquia`, `qc4_hpa`, `qc5_variantes`...); `scripts/consultar.py` |
| 7b | Hallmarks do envelhecimento ligados à `AgeingEvidence` (QC6) | **feito** (2026-12-01): modelo, instâncias, `qc6.rq`; falta revisar `tabelas/opengenes_hallmarks.tsv` e levar ao artigo e ao diagrama |
| 7c | Extensões com fontes novas (QC7–QC12) e M2 resolvido (`GeneProduct`) | **feito** (2026-12-01): modelo, instâncias, consultas; falta revisar `tabelas/organismos.tsv` e `tabelas/hpa_uberon.tsv` e levar ao artigo e ao diagrama |
| 7d | Hierarquia de evidências e parte molecular (revisão do modelo) | **feito** (2026-12-02): modelo, instâncias, QC13 e QC14, 4 figuras, artigo (seção 7d); HermiT rodado (consistente); falta revisar as 17 linhas novas de `tabelas/organismos.tsv` |
| 7e | Merge do `main` (Study evento, Population collective, CellType, correções APOE/ADA) na `extensoes-ontologia`; splicing como parte estrutural | **feito** (2026-12-02, seção 7e); HermiT rodado de novo no modelo final (2026-12-03, seção 7f): consistente |
| 8 | Texto: classes, relações, limitações (M1–M3, P1–P2 e as notas *texto*) e exemplos de instanciação | **rascunho feito**: `paper/longevidade.tex` (CEUR-WS, inglês); falta revisão e os `TODO(autores)` |

## 6. Validação no Tonto (2026-11-27)

Validado com o servidor do Tonto 0.9.4 (o mesmo do painel *Problems*): **nenhum erro,
nenhum warning**. O export para gUFO funciona (642 linhas de Turtle). Fica 1 *hint*,
aceito:

| Hint | Onde | Por que fica |
|---|---|---|
| `implied-relation-stereotype` | `FunctionalAnnotation occursIn CellType` | Não é `@mediation` (mínimo 0, e mediation exige 1) nem dependência histórica: é só o contexto em que o processo ocorre. Uma relação comum é válida |

Resolvidos:
- `subkind-founded-on-relator` (`Dataset`): `InformationResource` virou
  `category`, e `Dataset`/`Ontology` viraram kinds.
- `implied-relation-stereotype` (`basedOn`): virou `@historicalDependence`, com
  `(const)` no Estudo e `(addOnly)` na anotação.

Para o Protégé: namespace provisório (`example.org`), `pValue` como `xsd:decimal`
(sem notação científica), `owl:imports` do gUFO pela internet.

## 6b. Nomes em inglês e rótulos bilíngues (2026-11-30)

Os identificadores do modelo estão em **inglês** (`LongevityAssociation`,
`evaluatesElement`...), e por isso os IRIs também (`lh:LongevityAssociation.recordedIn`).
Cada declaração tem `/// @label:pt-br` (o nome antigo, em português) e `/// @label:en`,
na sintaxe do guia do Tonto (`tonto_guide`); o export gera os dois `rdfs:label` com
etiqueta de idioma. Os comentários e a documentação continuam em português.

- Os caminhos dos indivíduos também mudaram para inglês (`instancias/association/`,
  `.../variant/`, `.../study/`...), e os prefixos nas consultas são `res:`, `study:`,
  `cell:`, `annot:`.
- A rodada de 2026-11-30 depois da troca deu exatamente os mesmos resultados nas 11
  consultas e as mesmas 1.088.594 triplas.
- Os gensets ficaram sem rótulo: o gUFO não tem recurso para anotá-los
  (`gufo-no-counterpart`).
- `modulos/biologia` e `modulos/pesquisa` (rascunhos avaliados antes da junção) e o
  `ontologia.tonto` antigo ficaram com os nomes em português; foram removidos depois e
  estão só no histórico do git.
- No Protégé, para ver os rótulos em português: *View → Render by label* e o idioma em
  *Preferences → Renderer*.

Correspondência dos nomes que mudaram de forma (os outros são tradução direta):
`descricao` → `sourceLabel`, `tipoCelular_idCL` → `clId`, `idNaFonte` → `sourceId`,
`tipoSO` → `soType`, `MotivoGenAge` → `GenAgeReason`, `EvidenciaEnvelhecimento` →
`AgeingEvidence`, `ConjuntoDeDados` → `Dataset`, `RecursoInformacional` →
`InformationResource`.

## 7. Instanciação e consultas (2026-11-30)

Números completos em `instancias/relatorio.md`; resultados em `consultas/resultados/`.

| Item | Resultado |
|---|---|
| Triplas | 1.088.594 (completo), 293.971 (amostra: GAF e HPA só dos genes da QC2) |
| Indivíduos | 151.881; ex.: 1.256 associações, 307 evidências, 23.152 anotações, 108.352 expressões, 1.476 genes, 3.607 variantes |
| Raciocinador (HermiT via ROBOT) | modelo + gUFO: consistente, sem classe insatisfatível; recorte de 25.427 triplas (APOE, FOXO3, TP53, SIRT1, IGF1R e tudo o que os relatores deles mediam): consistente; amostra de 294 mil triplas: não terminou em 25 min |
| Validação de mundo fechado (`consultar.py`) | as 37 restrições de cardinalidade, domínio/imagem das 44 propriedades e disjunções: **sem erros** |
| QC1 | 706 variantes e 453 genes (329 diretos, 379 via variante) com associação significativa (2026-12-03: GWAS significativo só com p ≤ 5e-8; antes 1.192 / 711, contando as 528 sugestivas) |
| QC2 | **125** genes (108 sem os só-`Putative`) |
| QC3 | 124 dos 125 com processo (experimental + IBA); "DNA repair" no recorte: 62 genes direto, 95 com subprocessos |
| QC4 | (a) GO + CL: 72 tipos CL, 45 genes; (b) HPA: todos os 150 termos CL mapeados |
| QC5 | LongevityMap × GWAS: 29 variantes, 52 genes, 7 estudos; LongevityMap × GenAge: 125 genes |

Diferenças em relação aos números da seção 4 e do `PROBLEMAS_JUNCAO.md` seção 4:

- **GWAS:** o download de 2026-11-30 mapeia mais 391 associações só para EFO_0022597
  (*aging*: relógios epigenéticos, idade biológica). Elas ficaram fora; com isso o recorte
  volta a 708 / 49 / 28.
- **QC5, genes LongevityMap × GWAS:** 52 (antes, 61, medido com outro critério). Aqui o
  gene do GWAS é o gene Ensembl sobreposto à variante (`SNP_GENE_IDS`, normalizado na
  HGNC), seguindo a regra de 3.2b.
- **Recorte de genes:** 1.003 genes normalizados (não 1.066 nomes).
- **GO:0007568 *aging*** está obsoleto no go-basic de 2026-07-26: nenhuma anotação aponta
  para ele.

**M4 decidido** (medições em `instancias/relatorio.md`): só 4,0% das anotações do recorte
(6,0% nas dos genes da QC2) têm `occurs_in(CL)`; 2.052 são de processos de organismo; exigir
célula derrubaria a QC3 de 124 para 45 genes. `occursIn` continua relação comum `[0..*]`.

## 7b. Hallmarks do envelhecimento (2026-12-01)

Novo no modelo: `enum HallmarkCategory` (primário, antagonista, integrativo), `kind
AgeingHallmark` (12 instâncias, `describedIn` o artigo de López-Otín et al. 2023, PMID
36599349) e `AgeingEvidence explainedBy [0..*] AgeingHallmark`. Regras e limitações em
`PROBLEMAS_JUNCAO.md` (decisões, M5 e 3.3b).

| Item | Resultado |
|---|---|
| Validação no Tonto | sem erros; mais um hint `implied-relation-stereotype` (em `explainedBy`), aceito pelo mesmo motivo do `occursIn` |
| Triplas | 1.089.140 (completo) |
| Validação de mundo fechado | 40 restrições, 48 propriedades: sem erros |
| QC1–QC5 | resultados idênticos aos da seção 7 |
| Evidências da GenAge | 236 de 307 com hallmark (129 com mais de um); 71 sem. Números depois da correção da matriz extracelular (ver `PROBLEMAS_JUNCAO.md` 3.3b) |
| QC6 (`qc6.rq`) | 103 dos 125 genes da QC2 com hallmark; mais frequentes: alterações epigenéticas (48), instabilidade genômica (40), sensoriamento de nutrientes (28) (`qc6_hallmarks.rq`) |

## 7c. Extensões com fontes novas (2026-12-01)

Modelo: pacotes `molecular`, `organismos`, `doencas`, `anotacoes` (tecidos e vias) e `evidencias` (experimentos), em `ontologia-tonto/src/pacotes/`. Decisões, M2 (resolvido), M6 e M7 em
`PROBLEMAS_JUNCAO.md`; regras de implementação em 3.8; fontes e referências [13]–[20] em
`FONTES.md`.

| Item | Resultado |
|---|---|
| Validação no Tonto | sem erros nem warnings; os mesmos 2 hints aceitos (`occursIn`, `explainedBy`) |
| Triplas | 1.587.615 (completo), 461.970 (amostra) |
| Validação de mundo fechado | 86 restrições, 95 propriedades, disjunções: **sem erros** |
| QC1–QC6 | iguais, exceto: QC3 com contagens maiores no ERCC6, cujos dois produtos anotados (ERCC6 e a fusão com PGBD3) agora têm anotações separadas (M2); QC5 com a CellAge (até 171 genes em comum com o GAF, 113 com a GenAge, 109 com a LongevityMap) e 11 estudos CellAge × GAF e 12 Open Genes × DrugAge |
| Produtos | 920 proteínas, 2 RNAs não codificantes |
| Reactome | 6.945 participações, 1.495 vias anotadas (2.027 com ancestrais), 767 genes do recorte |
| HCOP | 6.283 predições (suporte ≥ 2), 948 genes humanos, 5.541 genes de 6 organismos |
| Open Genes | 1.645 experimentos (1.021 aumentam, 541 diminuem, 83 sem efeito; 120 com mais de um gene; 1.441 com PMID achado pelo DOI); 371 doenças, 542 associações |
| DrugAge | 3.388 experimentos, 1.043 compostos, 1.813 com aumento |
| CellAge | 949 evidências, 866 genes (417 induzem, 510 inibem) |
| HPA tecidos | 37.746 expressões (nTPM ≥ 1), 51 tecidos UBERON |
| Organismos | 38 táxons |
| QC7 | 84 genes da QC2 com experimento; 14 combinações gene × organismo sem ortólogo no HCOP |
| QC8 | 704 compostos com algum aumento; resveratrol (28 estudos), rapamicina (16), quercetina e metformina (11) |
| QC9 | 77 genes da QC2 com doença; LMNA e TP53 com 12 cada |
| QC10 | 122 genes da QC2; tecido de maior expressão mais comum: fígado e medula óssea (13 genes cada) |
| QC11 | 27 vias de topo; *Signal Transduction* e *Disease* com 60 genes da QC2 cada |
| QC12 | 48 genes da QC2 na CellAge (28 inibem, 18 induzem senescência); 14 deles têm o hallmark *cellular senescence* (QC6). Dos 16 genes da QC2 com esse hallmark, 14 estão na CellAge: a CellAge é mais ampla, não contraditória |

## 7d. Hierarquia de evidências e parte molecular (2026-12-02)

Revisão pedida depois de ver a ontologia: (1) uma proteína nem sempre é codificada
direto por um gene; (2) incluir splicing, transcrição e tradução; (3) evidência de
envelhecimento não é sempre sobre um gene, e o modelo estava preso ao formato do GWAS.
Modelo: pacotes `evidencias` e `molecular` (`ontologia-tonto/src/pacotes/`). Decisões, M2 refinado, M5
revisto, M8 e M9 em `PROBLEMAS_JUNCAO.md`; regras em 3.4c e 3.8b; fontes e referências
[21]–[23] em `FONTES.md`.

| Item | Resultado |
|---|---|
| Validação no Tonto | sem erros; 1 warning aceito (`relator-mediates-one` em `AgeingEvidence`: os subtipos completam a 2ª mediação) e os 2 hints de antes |
| Export gUFO | 988 linhas de Tonto → 1.814 linhas de Turtle; 53 classes (26 kinds, 13 subkinds, 3 categories, 5 eventos, 6 enums), 113 propriedades, 107 restrições, 189 elementos bilíngues |
| Triplas | 1.828.752 (completo), 519.356 (amostra) |
| Validação de mundo fechado | 95 restrições (12 sobre eventos puladas, M8), 113 propriedades, disjunções: **sem erros** |
| Raciocinador (HermiT via ROBOT, 2026-12-02) | modelo + gUFO: consistente, sem classe insatisfatível; recortes fechados de APOE, FOXO3, TP53, SIRT1, IGF1R e APP (gene, transcritos, isoformas, cadeias, quem aponta para eles e o que esses apontam; 11.925 a 22.953 triplas, 3 a 5 min cada): consistentes; recorte da APOE com o gene tipado também como variante: inconsistente, como esperado. O grafo inteiro não foi raciocinado |
| Evidências | 526 associações de gene candidato e 730 de genoma inteiro (22 delas da LongevityMap, regra M9); 772 avaliações de curador (307 GenAge, 465 Open Genes; 354 do Open Genes com hallmark); 1.745 mudanças com a idade (338 genes; 617 em humanos); 18 associações com síndrome progeroide (14 genes) |
| Parte molecular | 28.590 transcritos (17.606 codificantes), 1.986 isoformas (1.085 não canônicas), 536 cadeias e peptídeos; 23.280 anotações GO (477 em cadeia, 153 em isoforma não canônica pela coluna 17); 72 anotações e 120 participações do Reactome saem por falta de transcrito no Ensembl (sobretudo HLA em haplótipos alternativos) |
| QC1, QC2, QC7–QC12 | idênticas às de 2026-12-01 |
| QC3–QC6 | QC3: 124 genes, 2.243 pares (antes 2.242); "DNA repair" 63/96 genes (antes 62/95). QC4: 44 genes no caminho GO + CL (antes 45: o CDKN2A perde as anotações da isoforma do ARF sem transcrito). QC5: LongevityMap × GAF 727 genes (antes 731); Open Genes × DrugAge 13 estudos (antes 12). QC6: 103 genes, mesmos números por hallmark |
| QC13 (`qc13.rq`, `qc13_tipos.rq`) | 119 dos 125 genes têm evidência além de associação e curadoria; mudanças com a idade em 94, experimentos de tempo de vida em 84, senescência em 48, GWAS em 15, síndrome progeroide em 10; 10 genes com 6 dos 7 tipos (FOXO3, TP53, LMNA, WRN, SOD2...) |
| QC14 (`qc14.rq`, `qc14_cadeias.rq`) | mediana de 28 transcritos por gene da QC2; 67 com mais de uma isoforma; 60 com cadeias; 9 com anotação em cadeia (INS, TNF, IL6...); fora da QC2, a β-amiloide 42 da APP tem 74 anotações próprias |


## 7e. Merge do `main` e diagnósticos do Tonto (2026-12-02)

O `main` (Study evento, Population collective com Person, CellType instanciado por Cell,
correções de curadoria APOE/ADA) foi mesclado na `extensoes-ontologia`. Ajustes que o
merge pediu: `StudyEvidence.reportedIn` virou `@historicalDependence` (mediation só
aponta para endurant, e Study é evento); `AgeingHallmark describedIn Study` ganhou
`(const)` na ponta do hallmark. Depois, a pedido: `Splicing` virou `event` próprio,
parte `@structural` [0..1] do `RNAProcessing` (UFO-B: a etapa pertence à definição do
todo; Guizzardi et al. 2013, doi:10.1007/978-3-642-41924-9_27), e `AlternativeSplicing`
(GO:0000380) era subkind do `Splicing` (especialização, não parte: pode não ocorrer).
No gUFO a parte vira `gufo:isEventProperPartOf` (inverso); o critério "estrutural" fica
só no modelo conceitual.

**Revisão do splicing (2026-12-02).** Três problemas no trecho pré-mRNA → processamento →
splicing:
- `AlternativeSplicing` saiu. "Alternativo" é a comparação entre os padrões de splicing
  de um gene, não uma propriedade do evento (o splicing que pula o éxon 7 é o mesmo
  evento, haja ou não outra isoforma conhecida), então não serve de tipo rígido. Estava
  solto: nenhuma relação, nenhuma instância (M8), nenhuma base o preenche. O estereótipo
  também não cabia (`subkind` é sortal de endurant; o export já o tratava como
  `gufo:EventType`, e o Tonto não aceita `event X specializes Y`). Nos dados, o splicing
  alternativo aparece como gene com mais de um `Transcript` (`transcribedFrom`) e
  transcritos com `isCanonical = false`: fica nas consultas.
- `processedIn` e `splicedIn` passaram de `[0..*]` para `[0..1]` do lado do evento. Os
  eventos são lidos no nível da molécula (como `createdInTranscription [1]–[1]`): um
  pré-mRNA é processado no máximo uma vez; o splicing alternativo é de moléculas
  diferentes de mesma sequência, não do mesmo pré-mRNA processado várias vezes.
- `splicedIn` fica (o pré-mRNA participa mesmo do splicing, e resolve o hint
  `event-without-participation`), mas documentada como a restrição de `processedIn` à
  parte: na UFO-B, participar da parte implica participar do todo. A restrição de que o
  pré-mRNA do splicing é o mesmo do processamento que o inclui não é expressável em
  Tonto e fica em comentário no `molecular.tonto`.

**Diagnósticos atuais: 0 erros, 0 warnings, 3 hints.** Nenhum impede o export ou as consultas.

**Warning `relator-mediates-one` resolvido (2026-12-02).** O Tonto soma o mínimo das
`@mediation` do próprio relator (precisa dar ≥ 2); `AgeingEvidence` só tinha `recordedIn [1]`.
Nos dados, além da base, toda evidência é sobre algo: 9.771 de 9.771 têm ao menos um gene,
variante ou composto (máx. 681 numa associação da LongevityMap). Criada a `category
EvidenceSubject` (junta a category `GenomicElement` e o kind `Compound`) e a mediação
`AgeingEvidence concerns [1..*] EvidenceSubject`. As mediações dos subtipos (`aboutGene`,
`evaluatesElement`, `targetsGene`, `testsCompound`, 3× `concernsGene`) ficam e fazem
`specializes concerns`: no OWL viram `rdfs:subPropertyOf AgeingEvidence.concerns`, então os
dados têm uma só ligação (não é circular nem duplicado) e o script não mudou. O validador de
mundo fechado (`consultar.py`) passou a contar os valores das subpropriedades. Testado antes:
subir `inOrganism` (forçado para avaliação de curador) e `Study` (as 771 avaliações não têm;
é evento) não servem. Todas as consultas deram resultado idêntico.

Histórico (antes de 2026-12-02): 1 warning `relator-mediates-one` em `AgeingEvidence`.

| Nível | Código | Onde | Por que fica |
|---|---|---|---|
| ~~warning~~ resolvido | `relator-mediates-one` | `AgeingEvidence` | (Resolvido com `EvidenceSubject`, acima.) Antes: o topo da hierarquia só media o `Dataset`; cada subtipo acrescenta o alvo (gene, variante, composto, organismo). Como o genset `AgeingEvidenceKinds` é completo, todo registro tem a 2ª mediação. É o único que um revisor pode questionar: citado como limitação no artigo |
| hint | `implied-relation-stereotype` | `FunctionalAnnotation occursIn CellType` | Decisão M4: a anotação existe sem tipo celular (mínimo 0), e `@mediation` exige mínimo 1. Relação comum é válida |
| hint | `implied-relation-stereotype` | `Gene associatedWithDisease DiseaseType` | O Open Genes não diz o tipo da ligação; não há nada no meio (critério do relator), então relação comum |
| hint | `implied-relation-stereotype` | `AgeingEvidence explainedBy AgeingHallmark` | O hallmark costuma ser desconhecido (mínimo 0): não pode ser mediação |
| ~~hint~~ resolvido | `event-without-participation` | `Splicing` | Resolvido em 2026-12-02: voltou `@participation PrimaryTranscript (const) [1] -- splicedIn -- [0..1] (const) Splicing` (cardinalidade revista no mesmo dia: era `[0..*]`) |

**Mantido o desenho do Breno (relator + subkinds).** Pelo critério do relator (algo no meio,
com propriedades próprias), as evidências são relators: ligam gene, população, organismo,
estudo e base, e têm significância, efeito, % de mudança etc. Testado e revertido em
2026-12-02: `category` + `kind`s (0 warnings, mas as evidências deixam de ser relators e o
fato que o registro afirma some do modelo).

**Alternativas testadas:**

| Topo da hierarquia | Erros | Warnings | Custo |
|---|---|---|---|
| relator (desenho do Breno) | 0 | 1 | nenhum |
| **relator + `concerns` → `EvidenceSubject`, subtipos com `specializes` (atual)** | 0 | 0 | 1 category, 1 propriedade; validador segue `subPropertyOf`; script e consultas iguais |
| category de relators, `recordedIn` nas folhas | 0 | 1 (a category "não media nada") | 6 propriedades `recordedIn`, script e 21 consultas |
| category, sem `recordedIn` | 0 | 2 | perde a base de cada evidência (QC1–QC14) |
| kind, com ou sem `recordedIn` | 10–11 | — | mediações dos subtipos viram erro |
| category + kinds, mediações → relações comuns | 0 | 0 | as evidências deixam de ser relators (testado e revertido) |
| kind + `LongevityAssociation` relator que media a evidência | 0 | 0 (1 hint) | cada registro vira 2 indivíduos; script, 21 consultas e artigo (testado e revertido) |

| Item | Resultado |
|---|---|
| Export gUFO | 1.078 linhas de Tonto → 1.866 de Turtle com 56 classes (25 kinds e relators, 13 subkinds, 4 categories, 6 tipos de evento, 2 types: CellType e DiseaseType, 6 enums), 115 propriedades, 111 restrições (sem `AlternativeSplicing`, com `processedIn` e `splicedIn` [0..1]; antes: 1.859 linhas, 57 classes, 109 restrições; antes do EvidenceSubject: 1.058 linhas, 56 classes, 113, 107) |
| Triplas | 1.818.356 (completo), 516.401 (amostra) |
| Validação de mundo fechado | 94 restrições (15 sobre eventos sem instância puladas; `Study` conferido; subpropriedades contam), 115 propriedades: **sem erros** |
| Views | renomeadas para `<ontologia>.<nome>.tontoview` (o *Open Diagram View* do Visualizer só lista esse padrão; hoje `longevidade-humana.<nome>.tontoview`, depois do renome do arquivo); nova `.completo.tontoview` com as 55 classes |
| Doenças | relator `DiseaseAssociation` trocado por `Gene associatedWithDisease DiseaseType` (relação comum): 541 ligações, 370 tipos de doença; `type DiseaseType` instanciado por `kind Disease` (sem instâncias), como CellType/Cell; QC9 igual (77 genes). Hint aceito: `implied-relation-stereotype` em `associatedWithDisease` (mesmo motivo do `occursIn`) |
| Teste das consultas (2026-12-02) | 27 consultas rodam no completo e na amostra; sem linhas duplicadas ou malformadas. Vazios conferidos e esperados (p-valor só no GWAS, tipo SO só em variante, 10 variantes compartilhadas sem gene: intergênicas ou em lncRNA sem HGNC, ex. rs9616906). Recalculadas dos arquivos brutos e iguais: QC2 (125 genes), QC9 (77 genes, mesmas contagens), `qc3_dna_repair` (62/95). **Corrigido:** `qc3_dna_repair` contava 63/96 porque, subindo proteína → transcrito → gene, um transcrito de *readthrough* (ENST00000400206, TPTEP2-CSNK1E) traz um gene fora do recorte; agora filtra o recorte, como o comentário dizia. Há 4 genes assim no grafo (3 readthrough e C4A_2, cópia válida da HGNC), nenhum em outra fonte: as demais consultas filtram a QC2 ou não são afetadas. Números do resumo do artigo conferidos (103, 84, 119, 77, 124, 122) |
| Pendente | HermiT no modelo mesclado (ROBOT ou Protégé) |

### 7f. Subtipos de variante (2026-12-02)

Depois do pull (modelo dividido em pacotes por Breno: `longevidade-humana.tonto` + `pacotes/`),
`Variant` ganhou dois gensets disjuntos e incompletos, um por ramo da Sequence Ontology:

- **Tipo de alteração** (`VariantAlterationTypes`): `SNV`, `Indel` (CNV testado e retirado: sem instâncias, complicava o modelo). Dados: Ensembl
  variation REST (`var_class` de 3.425 rsIDs: 3.373 SNP, 37 indel, 2 deletion, 1 insertion,
  24 retirados) + rótulos sem rsID (padrões `A1267G`, `-110A>C`, `ins`, `del`, `4G/5G`).
  Resultado: 3.433 SNV, 44 Indel, 127 sem tipo (log).
- **Consequência mais grave** (`VariantConsequences`): `CodingVariant` (genset
  `CodingConsequences`: `NonsenseVariant`, `FrameshiftVariant`, `MissenseVariant`,
  `SynonymousVariant`; stop/start_lost ficam só como codificante), `SpliceVariant` e
  `NoncodingVariant` (junta UTR, RNA não codificante, íntron, promotor/enhancer/sítio de fator
  de transcrição e intergênica, a pedido, para simplificar: não muda a proteína. Primeiro se
  chamou `RegulatoryVariant`; renomeado porque a maioria das intrônicas e intergênicas não
  tem efeito regulatório conhecido). Depende do transcrito e da anotação, por isso vale a mais grave na ordem do VEP;
  o termo SO continua no `soType`. Resultado (3.413 com consequência): 3.057 não codificantes
  (2.022 intrônicas, 552 intergênicas, 309 UTR, 148 RNA não codificante, 26 promotor/enhancer),
  318 codificantes (226 missense, 77 silenciosas, 9 nonsense, 3 frameshift, 3 outras), 38 splice. Coerência: os 3 frameshift são Indel; stop/start_lost são SNV.

Testado e retirado a pedido: nuclear/mitocondrial (11 explícitas). Nova vista
`longevidade-humana.variantes.tontoview` e figura `modelo-variantes` no artigo; os subtipos
ficam escondidos nas outras vistas.

| Item | Resultado |
|---|---|
| Tonto | 0 erros, 0 warnings, 3 hints |
| Export gUFO | 1.231 linhas de Tonto (9 pacotes) → 1.927 de Turtle; 67 classes (23 subkinds), 115 propriedades, 109 restrições |
| Triplas | 1.825.246 (completo), 523.291 (amostra) |
| Validação de mundo fechado | 94 restrições, 115 propriedades, disjunções: **sem erros**; consultas idênticas |

**HermiT no modelo final (2026-12-03, ROBOT 1.9.6).** Modelo + gUFO (`robot merge
--collapse-import-closure`, 680 referências ao gUFO): consistente, nenhuma classe
insatisfatível (12 s). Recortes fechados em torno de 6 genes (o gene, transcritos,
isoformas e cadeias, tudo o que aponta para eles e o que esses apontam), todos consistentes:

| Gene | Triplas de instância | Tempo |
|---|---|---|
| APOE | 12.180 | 177 s |
| FOXO3 | 17.161 | 204 s |
| TP53 | 25.052 | 317 s |
| SIRT1 | 14.707 | 253 s |
| IGF1R | 15.519 | 179 s |
| APP | 12.890 | 233 s |

Teste negativo: recorte do APOE + "o gene também é Variant" → inconsistente em 2 s (disjunção
Gene/Variant). O grafo inteiro não foi raciocinado (não se afirma a consistência dele).

**Testes de quebra (2026-12-03).** Erros injetados um por vez no grafo inteiro (em memória,
`consultar.validar`); o controle sem erro dá 0 problemas.

| Erro injetado | Pego? | Por |
|---|---|---|
| gene também é `Variant` | sim | disjunção Gene/Variant (+ falta `sourceLabel`) |
| variante SNV e Indel | sim | disjunção `VariantAlterationTypes` |
| Missense e Nonsense | sim | disjunção `CodingConsequences` |
| Missense e Splice; Nonsense e Noncoding | sim, **depois da correção** | disjunção herdada (`CodingVariant` × `SpliceVariant`) |
| avaliação de curador também `StudyEvidence` | sim | disjunção + falta `reportedIn` |
| associação também `LifespanExperiment` | sim | disjunção `StudyDesigns` + atributos obrigatórios |
| evidência sem base / sem assunto / sem significância | sim | cardinalidade mínima (`recordedIn`, `aboutGene` e `concerns`, `significance`) |
| gene com 2 `hgncId`; evidência em 2 estudos | sim | cardinalidade máxima |
| `rsId` num gene | sim | domínio |
| `aboutGene` → composto; `testsCompound` → gene; `evaluatesElement` → base | sim | imagem (+ cardinalidade) |
| `pValue` como texto | sim | tipo de dado |
| SNV marcada como Frameshift | sim, **com o genset `CombinationNotPossible`** | disjunção SNV × Frameshift (só indel desloca a leitura). Frameshift não especializa Indel (é consequência, não tipo de indel); em OntoUML, regras assim iriam em OCL (Guerson et al. 2014), que o Tonto não tem |
| Frameshift e Nonsense juntos | sim | `CodingConsequences` disjunto (vale a consequência mais grave); Frameshift com Indel é permitido |
| evidência só `AgeingEvidence`, sem subtipo | sim, **depois da correção** | genset completo (o HermiT não acusa: mundo aberto) |
| indivíduo só `GenomicElement`, sem kind | sim, **depois da correção** | UFO: category não se instancia direto |
| gene que também é `Compound` | sim | o export declara todos os kinds disjuntos (um `AllDisjointClasses`) |
| dois genes com o mesmo `hgncId` | sim, **depois da correção** | regra de domínio no validador (identificadores externos únicos; o modelo não expressa) |
| processo `subprocessOf` de si mesmo | sim, **depois da correção** | regra de domínio no validador (hierarquia sem ciclo) |
| evento `Translation` instanciado sozinho | sim | o evento deixa de ser pulado e suas restrições valem (e as das isoformas) |
| valor fora do enum; IRI sem tipo como alvo | sim | imagem |
| nCPM negativo | **não** | erro de conteúdo |
| avaliação trocada para outro gene | **não** | erro de conteúdo; nenhum esquema pega |

Lacunas achadas e corrigidas em `consultar.py` (2026-12-03): gensets completos, indivíduo só com
category, identificadores repetidos e ciclo em `subprocessOf`; nos dados reais, 0 casos de cada.
Antes, a disjunção só comparava os tipos declarados;
agora usa as instâncias de cada classe com as subclasses (`a/rdfs:subClassOf*`), cruzadas em
Python (a consulta única não terminava em 25 min; assim leva ~20 s).


### 7g. Merge da revisão de 2026-12-03 com os subtipos de variante (2026-12-03)

Os commits `1a618af` e `242f87e` (subtipos de variante, validador mais rigoroso, HermiT)
partiram de `db7f60b`, antes da divisão do ETL em `scripts/etl/` e da revisão do modelo
(`REVISAO_2026-12-03.md`). No merge:

- `classificar_variantes` foi para `scripts/etl/fontes/variacao.py` (roda depois do VEP,
  em `pipeline.py`); os subkinds são emitidos em `entidades.variantes`; `classes_variantes`
  foi para `etl/apis.py`, com o modo `--offline`.
- `consultar.py`: base da versão com as disjunções herdadas, os gensets completos, o
  indivíduo só com category, os identificadores únicos e o ciclo em `subprocessOf`; da
  revisão ficaram o erro para restrição não reconhecida e a lista explícita
  `SEM_INSTANCIAS` (no lugar de pular toda restrição com alvo vazio: uma classe esvaziada
  por erro no ETL continua acusada). Identificadores ajustados ao modelo revisado
  (`HumanGene.hgncId`, `ModelOrganismGene.sourceId`, `Taxon.taxonId`, `Publication.pubmedId`).
- Vistas: as classes novas da revisão (`AnatomicalStructure`, `Cohort`, `ProcessOccurrence`,
  `Publication`) e as que não são de variante ficam escondidas onde não cabem; no núcleo,
  `ProcessOccurrence`, `Publication` e `Cohort` foram posicionadas.

| Item | Resultado |
|---|---|
| Tonto | 0 erros, 0 warnings, 7 hints |
| Export gUFO | 1.431 linhas de Tonto → 2.050 de Turtle; 72 classes (24 subkinds), 120 propriedades, 117 restrições |
| Triplas | 1.835.408 (completo), 533.453 (amostra); 256.055 indivíduos |
| Variantes | 3.433 SNV, 44 Indel, 125 sem tipo (eram 127: correções da revisão); consequências iguais |
| Validação de mundo fechado | 98 restrições (19 puladas por desenho), 120 propriedades, disjunções, gensets completos, identificadores: **sem erros**; consultas idênticas |
| HermiT | **pendente**: o de 7f é do modelo de antes do merge; ROBOT não está instalado nesta máquina |

**Rodada de 2026-12-03 (tarde), modelo mesclado (parte molecular em dois níveis).**
Reinstanciação do zero: arquivos idênticos ao commit; validação 98 restrições sem erros;
27 consultas idênticas. Testes de quebra (26 casos): 21 pegos; brecha corrigida no modelo:
`Variant locatedIn` passou de `Gene` para `HumanGene` (variante humana "num gene de
peixe-zebra" passava). Aceitas e documentadas: ortologia mediando `Gene` (decisão do
relator, regra no script), molécula solta (instanciação vira `rdf:type` no gUFO, sem
restrição), gene sem subtipo (genset `GeneOrigins` incompleto). Todas as 3.602 variantes
são humanas (LongevityMap e GWAS Catalog; 3.413 mapeadas no GRCh38, 24 retiradas).

| HermiT (ROBOT 1.9.6) | Resultado |
|---|---|
| modelo + gUFO | consistente, nenhuma classe insatisfatível |
| recorte APOE (6.559 triplas; refeito em 2026-12-10 no grafo final) | consistente, 79 s |
| recorte APP (7.441; 63 transcritos, 8 isoformas, 15 cadeias; idem) | consistente, 97 s |
| recorte TP53 (20.588; idem) | consistente, 227 s |
| negativo: variante do APOE em gene de peixe-zebra | inconsistente, 1 s |
| negativo: rs429358 (SNV) também Frameshift | inconsistente, 1 s |

Consultas: nenhuma com linhas duplicadas; campos vazios conferidos (opcionais legítimos:
genes sem hallmark, ortólogo ausente no HCOP, variação média não publicada); qc6 × qc6_hallmarks
consistentes (22 genes da QC2 sem hallmark = 17 avaliados pelo Open Genes + 5 fora dele).

**HumanVariant (2026-12-03).** `Variant locatedIn` voltou a apontar para `Gene` (geral, [0..*]
nas duas pontas: 888 das 3.602 variantes não estão em gene nenhum). Novo `subkind HumanVariant`
(genset `VariantOrigins`, disjunto e incompleto, como `GeneOrigins`) redefine a ponta:
`[0..*] -- locatedInHumanGene -- [0..*] (humanGenes redefines genes) HumanGene`. No OWL vira
`HumanVariant ⊑ ∀ Variant.locatedIn.HumanGene`; os dados continuam em `Variant.locatedIn`, então
as consultas não mudam. Cuidado: sem `[0..*]` explícito do lado da variante, o Tonto assume
`[1..*]` e o OWL passa a exigir que todo gene humano tenha variante. O script marca as 3.602
como `HumanVariant`; o validador ganhou a regra "só com" (`allValuesFrom`). Resultados: Tonto
0 erros, 0 warnings, 9 hints; 1.839.010 triplas; validação sem erros (98 restrições, 121
propriedades); 27 consultas idênticas; teste de quebra (variante em gene de peixe-zebra) pego
pelo validador e pelo HermiT; HermiT modelo + gUFO e recorte do APOE consistentes.
