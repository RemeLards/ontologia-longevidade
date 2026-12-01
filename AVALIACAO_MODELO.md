# Avaliação do modelo

Modelo avaliado: `ontologia-tonto/src/ontologia-nova.tonto` (ontologia
`longevidadehumana`), em 2026-11-26.

Documentos relacionados:

| Documento | Conteúdo |
|---|---|
| `Longevidade___Ontologia.pdf` | Proposta: escopo, fontes e QCs |
| `FONTES.md` | Fontes, downloads e **referências do trabalho** |
| `ontologia-tonto/src/PROBLEMAS_JUNCAO.md` | Problemas de modelagem (M1–M3) e notas de implementação |
| `modulos/pesquisa/src/PROBLEMAS.md` | Populações, estudos e vocabulários |
| `modulos/biologia/src/FONTES_FORA_DA_PROPOSTA.md` | GAF, HPA e ECO |
| `REFERENCIA_ONTOUML.md` | Regras do OntoUML |

A avaliação anterior, do `ontologia.tonto` antigo e da `proposta-ontouml/`, está no
histórico do git (commit `f8469b4`).

---

## 1. Resumo

O modelo cobre tudo o que a proposta promete: genes, variantes, associações com
longevidade, processos biológicos, tipos celulares e a **fonte de cada registro**.
Todas as QCs têm caminho no modelo, e as decisões foram conferidas contra os dados
reais.

**Estado (2026-11-30):** o modelo valida no Tonto e exporta para gUFO (seção 6); a
instanciação, as consultas SPARQL e o artigo estão feitos (seção 7). Falta a revisão dos
autores (tabelas manuais, texto) e abrir no Protégé.

## 2. Estrutura

| Parte | Elementos |
|---|---|
| Biologia | `category GenomicElement` → kinds `Gene`, `Variant`; kinds `BiologicalProcess`, `Cell` |
| Proveniência | `Organization`; `category InformationResource` → kinds `Dataset`, `Ontology`; `Study`; `Population` |
| Fatos (relatores) | `LongevityAssociation` (LongevityMap + GWAS), `AgeingEvidence` (GenAge), `FunctionalAnnotation` (GAF), `GeneExpression` (HPA) |
| Hallmarks | kind `AgeingHallmark` (12 instâncias, López-Otín et al. 2023) |
| Enums | `Significance`, `GenAgeReason`, `HallmarkCategory` |
| Relações comuns | `locatedIn`, `subprocessOf`, `occursIn`, `explainedBy`, `describedIn`, `maintainedBy`, `usesVocabulary`, `observes`, `reports` |
| Dependência histórica | `basedOn` (anotação → estudo) |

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
| QC2 LongevityMap ∩ GenAge | Gene com `LongevityAssociation` **e** `AgeingEvidence` (gene fora da GenAge não tem evidência) | LongevityMap, GenAge, HGNC | ✔ 125 genes |
| QC3 processos GO | `Gene ← FunctionalAnnotation → BiologicalProcess`, subindo por `subprocessOf*` | GO, GAF | ✔ 122/125 genes anotados |
| QC4 tipos celulares | (a) `FunctionalAnnotation —occursIn→ Cell`; (b) `Gene ← GeneExpression → Cell` | CL + GAF; HPA | ✔ (a) parcial: 46/125; (b) amplo |
| QC5 resultados compartilhados | Mesmo gene, variante ou estudo em relatores de bases diferentes (`recordedIn`, `curatedBy`, `annotatedIn`, `measuredIn`) | todas | ✔ LongevityMap × GWAS: 29 rsIDs, 61 genes, 7 PMIDs |
| QC6 hallmarks (nova, fora da proposta) | `AgeingEvidence —explainedBy→ AgeingHallmark` (opcional) | GenAge, Open Genes, López-Otín et al. 2023 | ✔ 103/125 genes da QC2 com hallmark (seção 7b) |

## 5. O que falta, em ordem

| # | Tarefa | Situação |
|---|---|---|
| 1 | **Validar na extensão** (painel *Problems*) até zerar os erros | **feito**: 0 erros, 0 warnings, 1 hint aceito (seção 6) |
| 2 | **GWAS**: entra filtrado para longevidade, com `trait`, `pValue` e `observedIn [1..*]`; `Study` = artigo (PMID) | **feito**; `aging` (EFO_0022597) sozinho saiu do filtro (`PROBLEMAS_JUNCAO.md` 3.2b) |
| 3 | Rodar `bash baixar_dados.sh -f` para registrar as versões | **feito** (2026-11-26, 1,2 GB) |
| 4 | Tabelas manuais: HPA → CL (155 tipos) e normalização de populações (81 rótulos) | **rascunho feito**, falta revisão: `tabelas/hpa_cl.tsv` (122 exatos, 33 aproximados), `tabelas/populacoes_longevitymap.tsv` (81 → 62), `tabelas/populacoes_gwas_nr.tsv` (3 estudos) |
| 5 | Exportar gUFO (`Tonto: Export to gUFO...` ou `node scripts/exportar_gufo.mjs`) e abrir no Protégé | export **feito**; HermiT (via ROBOT) sem inconsistência nem classe insatisfatível no modelo + gUFO; falta abrir no Protégé (usar `instancias/longevidadehumana-amostra.ttl`) |
| 6 | Script de instanciação, seguindo as regras de `PROBLEMAS_JUNCAO.md` seção 3 | **feito**: `scripts/instanciar.py` → `instancias/` (seção 7) |
| 6b | Decidir o M4 (`occursIn` como mediation?) com os números do recorte (`PROBLEMAS_JUNCAO.md` 3.4b) | **decidido**: continua relação comum (só 4% das anotações têm célula; seção 7) |
| 7 | Uma consulta SPARQL por QC (`consultas/qc1.rq` … `qc5.rq`) | **feito**, com variações (`qc2_sem_putative`, `qc3_hierarquia`, `qc4_hpa`, `qc5_variantes`...); `scripts/consultar.py` |
| 7b | Hallmarks do envelhecimento ligados à `AgeingEvidence` (QC6) | **feito** (2026-12-01): modelo, instâncias, `qc6.rq`; falta revisar `tabelas/opengenes_hallmarks.tsv` e levar ao artigo e ao diagrama |
| 8 | Texto: classes, relações, limitações (M1–M3, P1–P2 e as notas *texto*) e exemplos de instanciação | **rascunho feito**: `paper/longevidade.tex` (CEUR-WS, inglês); falta revisão e os `TODO(autores)` |

## 6. Validação no Tonto (2026-11-27)

Validado com o servidor do Tonto 0.9.4 (o mesmo do painel *Problems*): **nenhum erro,
nenhum warning**. O export para gUFO funciona (642 linhas de Turtle). Fica 1 *hint*,
aceito:

| Hint | Onde | Por que fica |
|---|---|---|
| `implied-relation-stereotype` | `FunctionalAnnotation occursIn Cell` | Não é `@mediation` (mínimo 0, e mediation exige 1) nem dependência histórica: é só o contexto em que o processo ocorre. Uma relação comum é válida |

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
  `ontologia.tonto` antigo continuam com os nomes em português.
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
| QC1 | 1.192 variantes e 711 genes (333 diretos, 636 via variante) com associação significativa |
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
| Evidências da GenAge | 234 de 307 com hallmark (129 com mais de um); 73 sem |
| QC6 (`qc6.rq`) | 103 dos 125 genes da QC2 com hallmark; mais frequentes: alterações epigenéticas (48), instabilidade genômica (40), sensoriamento de nutrientes (28) (`qc6_hallmarks.rq`) |

