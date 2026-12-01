# Problemas de modelagem e implementação — `ontologia-nova.tonto`

Revisado em 2026-11-26, com os dados reais (números na seção 4).

As duas categorias de problema:
- **Modelagem**: limitações do modelo, que devem ser declaradas no texto do trabalho.
- **Implementação**: regras que o script de instanciação precisa seguir.

Documentos dos módulos:
- `modulos/biologia/src/FONTES_FORA_DA_PROPOSTA.md`: GAF, HPA e ECO;
- `modulos/pesquisa/src/PROBLEMAS.md`: estudos, populações e fontes.

---

## 1. Decisões já aplicadas no modelo

**Critério para opcionais:** `[0..1]`/`[0..*]` só quando o domínio permite a falta
(variante intergênica, anotação IEA sem estudo, haplótipo sem rsID, contexto celular).
Falta de dado de uma base é resolvida no script: normalizar, derivar ou descartar (com
log). Por isso saíram `Gene.entrezId`, `Study.sourceId` e os dois `SemInformacao`.

| Decisão | Motivo |
|---|---|
| `Gene` e `Variant` são kinds; `category GenomicElement` acima deles | Identidades diferentes. A category só serve para o relator apontar para "gene ou variante" |
| `LongevityAssociation evaluatesElement [1..*] GenomicElement` | Nem todo registro tem gene (2) ou variante (116), e a `@mediation` não aceita mínimo 0 |
| `Gene.hgncId [1]`, sem `entrezId` | Todo gene passa pela HGNC antes de entrar; o Entrez só serve para achar o HGNC (3.1) |
| Sem `SemInformacao` nos enums | Ausência não vira relator: os 2 registros sem significância saem (log); gene fora da GenAge não tem `AgeingEvidence` |
| `BiologicalProcess subprocessOf BiologicalProcess` | Hierarquia da GO. Sem ela, "DNA repair" acha 217 genes em vez de 475 |
| `FunctionalAnnotation occursIn Cell` + `GeneExpression` (HPA) | QC4 por dois caminhos: curado (GO + CL) e por expressão (HPA) |
| `FunctionalAnnotation.reference [1]` e `basedOn [0..1] Study` | O GAF tem uma referência por linha |
| `basedOn` é `@historicalDependence` (Estudo `const`, anotação `addOnly`) | A anotação veio de um estudo já feito; não pode ser `@mediation` porque é opcional |
| Identificadores e atributos de relator são `const` | Não mudam (se a base corrigir, é outro registro). No gUFO viram `owl:cardinality 1`; atributo que muda (`symbol`, `name`, `url`, `sourceLabel`) só ganha mínimo 1, porque o OWL não tem tempo |
| `category InformationResource`, kinds `Dataset` e `Ontology` | Subkind mediado por relator o Tonto lê como role; ser base de dados é rígido |
| `GeneExpression.nCPM` | A unidade do HPA é nCPM (não TPM) |
| `Variant.rsId [0..1]`: haplótipo sem rsId | `E2/E3/E4` = rs429358 + rs7412. Fica como Variante só com `sourceLabel` |
| `Cell.clId [1]`: tipo HPA → termo CL mais geral | 155 tipos no HPA, alguns sem termo exato |
| `Population` é `kind` | Sem `Pessoa`, um collective ficaria sem membros |
| GWAS entra **filtrado** para traços de longevidade | 708 associações, 49 estudos, 28 PMIDs; não precisa de `Fenotipo` |
| `observedIn [1..*] Population` | 4 estudos do GWAS são multiancestrais; rótulos compostos da LongevityMap podem ser separados |
| `Study` = artigo, `pubmedId [1]` | PMID em 550/550 registros da LongevityMap e 708/708 do GWAS. Os GCST do mesmo artigo (9 dos 28 PMIDs têm vários) viram um Estudo; o GCST vai no `sourceId` da associação |
| `LongevityAssociation.trait [1]` | 442 das 708 associações do GWAS são longevidade **dos pais** (EFO_0007796); a LongevityMap recebe OBA_VT0005372 (*life span*) |
| `LongevityAssociation.pValue [0..1]` | O GWAS traz o p-valor (todas ≤ 1e-5); a LongevityMap não |
| `AgeingHallmark` (kind, 12 instâncias) e `AgeingEvidence explainedBy [0..*] AgeingHallmark` (2026-12-01) | Hallmarks de López-Otín et al. 2023 (PMID 36599349, `describedIn`). Instâncias, como os termos GO: a lista muda entre versões (9 em 2013, 12 em 2023). `[0..*]`: o hallmark nem sempre é conhecido e um gene pode agir em vários. Relação comum, como `occursIn` (opcional não pode ser `@mediation`) |

---

## 2. Problemas de modelagem (declarar no texto)

Só o que é escolha de modelo. O resto aparece na implementação (seção 3).

| # | Problema | Onde |
|---|---|---|
| M1 | **Termos GO e CL são instâncias**, não classes. Na UFO, processo é evento e tipo celular é tipo, mas aqui viram indivíduos para os relatores apontarem para eles | `BiologicalProcess`, `Cell` |
| M2 | **"Gene participa do processo" abrevia "o produto do gene participa"**. O GAF anota proteínas e RNAs, não genes | `FunctionalAnnotation` |
| M3 | **"Longevidade" reúne traços diferentes**: longevidade própria (LongevityMap, *life span*), dos pais (*parental longevity*, 62% do GWAS), *healthspan* e idade ao morrer. O atributo `trait` (termo EFO/OBA) distingue; declarar no texto quais traços contam | `LongevityAssociation` |
| M4 | **Decidido em 2026-11-30: `occursIn` continua opcional** (relação comum). Medido no recorte: 4,0% das anotações têm célula (6,0% nos genes da QC2), e exigir célula derrubaria a QC3 de 124 para 45 genes (`instancias/relatorio.md`). Pergunta original: `occursIn` opcional ou `@mediation`? Biologicamente, o processo ocorre em alguma célula. Hoje é relação comum `[0..*]`, porque o relator é o **registro** do GAF, que existe sem célula (só cerca de 3% das linhas de processo têm `occurs_in`), e porque há processos de organismo (GO:0007568 *aging*, GO:0008340 *determination of adult lifespan*). **Decidir depois do recorte** (3.4b) | `FunctionalAnnotation occursIn Cell` |

| M5 | **A ligação evidência → hallmark não vem da GenAge** (2026-12-01). A GenAge não diz o hallmark; ele vem do Open Genes (mecanismos atribuídos ao gene via termos GO) e da nossa tabela mecanismo → hallmark (3.3b). A relação comum `explainedBy` não registra essa fonte, o que foge da regra "todo fato media a base que o afirma". Alternativa, se a fonte precisar aparecer no grafo: um relator `HallmarkAttribution` mediando `AgeingEvidence` (ou `Gene`), `AgeingHallmark` e `Dataset` (Open Genes) | `AgeingEvidence explainedBy AgeingHallmark` |

As simplificações do módulo de pesquisa (população e estudo como kind)
estão em `modulos/pesquisa/src/PROBLEMAS.md`.

---

## 3. Notas de implementação (script e consultas)

Não mudam o modelo. São regras para o script de instanciação e para as consultas, e
algumas viram uma frase de limitação no texto (marcadas com *texto*).

### 3.1 Identidade de gene (todas as fontes)

- **Normalizar todo gene para o `hgncId`** antes de cruzar. A ordem é:
  1. Entrez;
  2. símbolo atual;
  3. símbolo anterior ou alias da HGNC, só quando for único.
- Símbolos antigos encontrados:
  - na GenAge, 4 (ARNTL→BMAL1, H2AFX→H2AX, CTGF→CCN2, ATP5O→ATP5PO);
  - na LongevityMap, 90 dos 884 não são atuais, e só 28 se resolvem pela HGNC.
- Os nomes sem solução vão para um log:
  - `LOC...`;
  - `LINC...`;
  - mitocondriais sem `MT-`, como `ATP8`;
  - símbolos retirados.
- Hoje a interseção da QC2 dá 125 **por coincidência**: as duas bases usam os mesmos
  símbolos antigos. A normalização evita que ela quebre.

### 3.2 LongevityMap

- Separar os campos com vários genes (66 registros) e vários rsIDs (154 registros).
- **Variante = nome do gene** (100 registros) conta como "só gene".
- **Identidade da variante:** usar o rsID quando houver. Os 434 nomes que não são rsID
  (`E2/E3/E4`, `I/D`, `677C/T`, `HLA-B40`) ficam só com `sourceLabel`.
  - Cuidado: o mesmo nome em registros diferentes deve virar a **mesma** Variante.
  - `locatedIn` das variantes: rsID → genes sobrepostos pelo Ensembl VEP; nome sem
    rsID → o gene do registro, só quando o registro tem um gene.
- **rsIDs colados** (`rs3918188rs3918226`, 1 registro): separados.
- **Significância:** normalizar a grafia (`significant`, `non-significant`,
  `Non-significant`). Os 2 registros vazios não entram (log).
- **`trait`:** sempre OBA_VT0005372 (*life span*).
- A população do registro tem de estar entre as que o `Study` observa.
- *texto*: o CSV não diz qual variante é de qual gene (154 registros com várias
  variantes, 66 com vários genes). O par se recupera só pela posição (`locatedIn`).
- *texto*: o G481 tem 8 rsIDs, sem dizer se é um haplótipo ou se são 8 testes.
- *texto*: a significância é só sim/não, sem p-valor nem direção do efeito.

### 3.2b GWAS Catalog

- **Filtro:** `MAPPED_TRAIT_URI` contém EFO_0007796 (*parental longevity*),
  OBA_VT0005372 (*life span*), EFO_0009762 (*healthspan*) ou EFO_0005056 (*age at
  death*), e **não** contém traços de outra natureza
  (cognição EFO_0008354, menarca e menopausa EFO_0004703/4, tabagismo EFO_0006527).
  Os traços de *survival* do GWAS são sobrevida a câncer e ficam fora.
- **EFO_0022597 (*aging*) sozinho não entra** (2026-11-30). No release de 2026-11-18 ele
  cobre 391 associações de relógios epigenéticos, idade biológica e "eyeAge", que medem
  envelhecimento, não longevidade. Com isso o recorte fica em 708 / 49 / 28. Linhas com
  *aging* junto de um traço de longevidade (3, "Aging (time to death)") entram.
- **`trait` com vários termos** (27 linhas): recebe o primeiro termo de longevidade listado.
- **Estudos sem ancestralidade** (3, todos do Framingham Heart Study): população derivada
  do artigo, em `tabelas/populacoes_gwas_nr.tsv`.
- **rsID fundido** (`MERGED = 1`, 4 linhas): usa `rs` + `SNP_ID_CURRENT`.
- **Associação:** uma por linha. `evaluatesElement` = a **variante** (rsID; 693 de 708
  têm). O gene **não** entra na associação:
  - o `MAPPED_GENE` é posicional (243 linhas "A - B", variante entre dois genes);
  - o `REPORTED GENE(S)` é "NR" em 405 linhas;
  - o gene vem por `Variant locatedIn Gene`.
- **`significance`:** sempre `Significant`. **`pValue`:** coluna `P-VALUE`.
  **`trait`:** URI de `MAPPED_TRAIT_URI`.
- **`soType`:** coluna `CONTEXT` (intron_variant, missense_variant...), sem precisar
  do VEP. O VEP só é necessário para as variantes da LongevityMap.
- **Estudo:** um por `PUBMEDID` (28), com `name` = título do artigo. O `STUDY
  ACCESSION` (GCST) entra no `idNaFonte` da associação (`GCST...:rs...`).
- **População:** do `gwas-catalog-ancestry.tsv`, estágio `initial`: `BROAD ANCESTRAL
  CATEGORY` + `COUNTRY OF RECRUITMENT`. 4 estudos têm mais de uma.
- **Efeito:** `OR or BETA` está vazio em 180 linhas. Ainda não está no modelo.
- *texto*: 62% das associações do GWAS são longevidade **dos pais**, medida no genoma
  dos filhos (UK Biobank).

### 3.3 GenAge

- Uma `AgeingEvidence` por gene, com `reason` separado por vírgula (64 genes
  têm mais de um).
- Genes da LongevityMap ausentes da GenAge (cerca de 759) **não** recebem evidência.
  Na QC2, "tem evidência" é `FILTER EXISTS { ?e :aboutGene ?g }`.
- *texto*: a GenAge é curadoria seletiva (307 genes). A QC2 mede concordância entre
  curadorias; ausência na GenAge não significa que o gene não tem relação.
- QC2 filtrada: oferecer uma versão sem `Putative` (80 genes de evidência fraca).

### 3.3b Hallmarks (Open Genes)

- **Fonte:** API do Open Genes (`/api/gene/search`, todos os 2.405 genes em páginas de
  500; cache em `dados/cache/opengenes.json`). Cada gene traz `agingMechanisms`: os 20
  hallmarks "analíticos" de Lemoine, mais *disabled macroautophagy* e dois de Pun et al.,
  atribuídos ao gene por termos GO (Rafikova et al. 2024, *NAR* 52:D950).
- **Mecanismo → hallmark de 2023:** tabela manual `tabelas/opengenes_hallmarks.tsv`
  (23 mecanismos; 7 exatos, 14 agrupados, 1 aproximado, 1 sem correspondência).
  *changes in the extracellular matrix structure* não é um dos 12 e fica sem ligação
  (vai para o log). Mecanismo novo, fora da tabela, também vai para o log.
- **Gene:** `ncbiId` (Entrez) → HGNC; senão, o símbolo (3.1). A evidência da GenAge
  recebe os hallmarks do seu gene.
- **Números (2026-12-01):** 234 das 307 evidências com hallmark (129 com mais de um);
  73 sem (24 genes fora do Open Genes, os outros sem mecanismo). Na QC2, 103 dos 125.
  Nenhuma evidência em *dysbiosis* (o Open Genes não tem o mecanismo).
- `Open Genes usesVocabulary GO` é instanciado (a atribuição usa a GO).
- *texto*: a ligação é derivada (M5), por gene, e herda a cobertura da GO.
- *texto*: licença dos dados do Open Genes não declarada (o código é MPL-2.0); citar o
  artigo.

### 3.4 GAF (anotações GO)

- **Filtrar:**
  - aspecto `P`;
  - sem `NOT` (621 linhas);
  - qualificador `involved_in` (fica fora o "atua a montante de", cerca de 2%);
  - sem `ND` (102 linhas);
  - sem ComplexPortal (4.507 linhas de complexos, que não são genes).
- **Produto → gene:** pelo ID do produto (coluna 2: UniProt ou RNAcentral) quando a HGNC
  o liga a um gene só; senão, o símbolo da coluna 3 passa pela normalização (3.1).
  Isoformas se juntam no mesmo gene (44 símbolos têm mais de um UniProt).
- **`subprocessOf`:** carregar o `is_a` e o `part_of` do `go-basic.obo`, para todos os
  termos usados e seus ancestrais.
- **`occursIn`:** extrair `occurs_in(CL:...)` da coluna 16.
- **`basedOn`:** só quando a referência é `PMID:`. As referências `GO_REF`,
  `Reactome` e `DOI` ficam só no atributo.
- **Volume:** recortar para os genes da LongevityMap e da GenAge (1.066). As linhas
  repetidas do mesmo par gene–termo continuam separadas se a evidência for diferente.
- **QC3, versão padrão:** evidência experimental + IBA. A versão "tudo" inclui IEA.

### 3.4b Medir para decidir o M4

Depois de filtrar o GAF (3.4) e recortar para os genes do projeto, medir:
1. quantas anotações têm `occurs_in(CL:...)`, no total e por gene da QC2;
2. quantas são de processos de organismo ou multicelulares, sem célula possível
   (descendentes de GO:0032501 *multicellular organismal process*, GO:0007568 *aging*);
3. quantos genes a QC3 perderia se só entrassem anotações com célula.

Se quase todas tiverem célula e a perda for pequena, `occursIn` vira `@mediation [1..*]`.
Senão, continua relação comum, e o texto explica que a célula é contexto opcional do
registro.

### 3.5 HPA (expressão)

- Tabela manual **HPA → CL** para os 155 tipos. Quando não houver termo exato, usar o
  mais geral e marcar como "aproximado". Casos conhecidos:
  - `other brain neurons`;
  - `pituicytes/fscs`;
  - `pancreatic islet cells`;
  - `myonuclei`.
- **Recorte:** genes da LongevityMap e da GenAge, com nCPM ≥ 1. O HPA tem 3,1 milhões
  de linhas, 800 mil delas com zero.
- **Não instanciar** `HPA usesVocabulary CL`, porque o HPA não usa a CL; o
  mapeamento é nosso.
- O relator aceita qualquer `Dataset` como fonte. O script garante a base
  certa em cada relator.

### 3.6 Estudos (PubMed)

- `Study.name` = título do artigo, via NCBI E-utilities `esummary` (270 PMIDs da
  LongevityMap, mais os PMIDs do GAF dentro do recorte). Usar chamadas em lote e
  respeitar o limite de 3 requisições/s sem chave de API.

### 3.7 Versões

- Todo download fica registrado em `VERSOES.txt`, com data e hash. O GAF e a GO saem
  todo mês.

---

## 4. Números de referência (dados de 2026-11-26)

| Fonte | Números |
|---|---|
| LongevityMap | 550 registros: 432 gene + variante, 116 só gene, 2 só variante; 884 nomes de gene; 3.457 nomes de variante (3.023 rsIDs); 270 PMIDs; 81 rótulos de população |
| GenAge | 307 genes (Build 21, 2023); 9 motivos; interseção com a LongevityMap: 125 |
| GAF | 906.445 linhas; 204.919 de processo; 11.190 termos; cobertura: LongevityMap 716/884, GenAge 302/307, QC2 122/125 (120 com evidência experimental); 6.705 extensões `occurs_in(CL)`, 46/125 genes da QC2 |
| GWAS | 1.206.717 associações no total; 708 de longevidade (442 parental), 49 estudos, 28 PMIDs; em comum com a LongevityMap: 29 rsIDs, 61 genes, 7 PMIDs |
| GO | todos os termos usados no GAF existem no go-basic; "DNA repair": 217 genes direto, 475 com descendentes |
| HPA | 3.107.242 linhas; 20.162 genes; 155 tipos celulares; unidade nCPM |
| CL | 3.893 termos; só 342 com `capable_of` → GO (por isso a QC4 não usa isso) |
