# Problemas de modelagem e implementação — `longevidade-humana.tonto`

> **Numeração das QCs.** Este documento usa a numeração anterior a 2026-12-10. Para achar a
> consulta atual em `consultas/`: 1 a 5 iguais; 7 → 6; 13 → 7; 14 → 8; 6 e 12 → 9; 11 → 10;
> 10 → 11; 9 → 12; 8 → 13. A QC14 atual é nova (compostos que prolongam a vida em mais de um táxon).

Revisado em 2026-11-26, com os dados reais (números na seção 4).

As duas categorias de problema:
- **Modelagem**: limitações do modelo, que devem ser declaradas no texto do trabalho.
- **Implementação**: regras que o script de instanciação precisa seguir.

Os documentos dos rascunhos dos módulos (`modulos/biologia/src/FONTES_FORA_DA_PROPOSTA.md`:
GAF, HPA e ECO; `modulos/pesquisa/src/PROBLEMAS.md`: estudos, populações e fontes) foram
incorporados a este arquivo e removidos no commit `530ddec` (estão no histórico do git).

---

## 1. Decisões já aplicadas no modelo

**Princípio (2026-12-01):** a ontologia descreve o domínio, não a lacuna dos dados.

**Critério para opcionais:** `[0..1]`/`[0..*]` só quando o domínio permite a falta
(variante intergênica, anotação IEA sem estudo, haplótipo sem rsID, contexto celular).
Falta de dado de uma base é resolvida no script: normalizar, derivar ou descartar (com
log). Por isso saíram `Gene.entrezId`, `Study.sourceId` e os dois `SemInformacao`.

| Decisão | Motivo |
|---|---|
| `Gene` e `Variant` são kinds; `category GenomicElement` acima deles | Identidades diferentes. A category só serve para o relator apontar para "gene ou variante" |
| `LongevityAssociation evaluatesElement [1..*] GenomicElement` | Nem todo registro tem gene (2) ou variante (116), e a `@mediation` não aceita mínimo 0 |
| `HumanGene.hgncId [1]` (era `Gene.hgncId` até 2026-12-03), sem `entrezId` | Todo gene passa pela HGNC antes de entrar; o Entrez só serve para achar o HGNC (3.1) |
| Sem `SemInformacao` nos enums | Ausência não vira relator: os 2 registros sem significância saem (log); gene fora da GenAge não tem `AgeingEvidence` |
| `BiologicalProcess subprocessOf BiologicalProcess` | Hierarquia da GO. Sem ela, "DNA repair" acha 217 genes em vez de 475 |
| `FunctionalAnnotation occursIn CellType` + `GeneExpression` (HPA) | QC4 por dois caminhos: curado (GO + CL) e por expressão (HPA) |
| `FunctionalAnnotation.reference [1]` e `basedOn [0..1] Study` | O GAF tem uma referência por linha |
| `basedOn` é `@historicalDependence` (Estudo `const`, anotação `addOnly`) | A anotação veio de um estudo já feito; não pode ser `@mediation` porque é opcional |
| Identificadores e atributos de relator são `const` | Não mudam (se a base corrigir, é outro registro). No gUFO viram `owl:cardinality 1`; atributo que muda (`symbol`, `name`, `url`, `sourceLabel`) só ganha mínimo 1, porque o OWL não tem tempo |
| `category InformationResource`, kinds `Dataset` e `Ontology` | Subkind mediado por relator o Tonto lê como role; ser base de dados é rígido |
| `GeneExpression.nCPM` | A unidade do HPA é nCPM (não TPM) |
| `Variant.rsId [0..1]`: haplótipo sem rsId | `E2/E3/E4` = rs429358 + rs7412. Fica como Variante só com `sourceLabel` |
| `CellType.clId [1]`: tipo HPA → termo CL mais geral | 155 tipos no HPA, alguns sem termo exato |
| `Population` é `collective`, com `@membership hasMember [2..*] Person` | A ontologia descreve o domínio, não os dados (2026-12-01): as pessoas existem, só não são listadas (mundo aberto). `Person` e `Cell` não têm instâncias |
| `Study` é `event`; `Population participatedIn Study` (`@participation`); `StudyEvidence.reportedIn` (antes `obtainedIn`) é `@historicalDependence` | O estudo acontece e termina (tudo nele é `const`). `@mediation` só aponta para endurant, por isso a ligação com o estudo deixou de ser mediação. Pelo mesmo motivo `AgeingHallmark describedIn Study` tem a ponta do hallmark `const` (merge de 2026-12-02) |
| `type CellType` (termos CL) instanciado por `kind Cell` (`@instantiation instanceOf`) | O termo CL é um tipo de célula, não uma célula. No gUFO a instanciação é o próprio `rdf:type` (não vira propriedade); `inCell` perde o alinhamento com `gufo:mediates` |
| GWAS entra **filtrado** para traços de longevidade | 708 associações, 49 estudos, 28 PMIDs; não precisa de `Fenotipo` |
| `observedIn [1..*] Population` | 4 estudos do GWAS são multiancestrais; rótulos compostos da LongevityMap podem ser separados |
| `Study` = artigo, `pubmedId [1]` | PMID em 550/550 registros da LongevityMap e 708/708 do GWAS. Os GCST do mesmo artigo (9 dos 28 PMIDs têm vários) viram um Estudo; o GCST vai no `sourceId` da associação |
| `LongevityAssociation.trait [1]` | 442 das 708 associações do GWAS são longevidade **dos pais** (EFO_0007796); a LongevityMap recebe OBA_VT0005372 (*life span*) |
| `LongevityAssociation.pValue [0..1]` | O GWAS traz o p-valor (todas ≤ 1e-5); a LongevityMap não |
| ~~`category GeneProduct` → kinds `Protein`, `NoncodingRNA`; `GeneProduct encodedBy [1..*] Gene`~~ (2026-12-01; substituído em 2026-12-02, linha seguinte) | Resolvia o M2 com um atalho: a proteína "codificada" direto pelo gene |
| **Parte molecular** (2026-12-02): `category GeneProduct` → kinds `Transcript` (Ensembl) e `Protein` (UniProt), com subkinds `ProteinIsoform` e `ProteinChain`; eventos `Transcription`, `RNAProcessing` (com o evento `Splicing` como parte `@structural` [0..1]; o pré-mRNA participa do processamento e do splicing, `processedIn` e `splicedIn`, no máximo uma vez cada; o splicing alternativo, GO:0000380, não é tipo de evento: é a comparação entre transcritos de um gene, e fica nas consultas), `Translation`, `ProteinProcessing`, com `@participation` e `@creation`; `PrimaryTranscript`; atalhos `@historicalDependence` `Transcript transcribedFrom [1] Gene`, `ProteinIsoform translatedFrom [1..*] Transcript`, `ProteinChain cleavedFrom [1..*] ProteinIsoform` (era `[1]` até 2026-12-03) | Uma proteína nem sempre sai direto do gene: splicing alternativo (isoformas), corte em cadeias (β-amiloide da APP, cadeias A e B da insulina), proteína quimérica (ERCC6–PGBD3) e a mesma proteína vinda de vários genes (HSP70-1A, de HSPA1A e HSPA1B). Dependência histórica, não existencial: a proteína continua depois que o mRNA é degradado. O lncRNA é o próprio transcrito maduro, por isso `NoncodingRNA` saiu (2 RNAs no recorte, agora em `Transcript.rnacentralId`). Os eventos não têm instâncias (M8) |
| **Dois níveis na parte molecular** (2026-12-03, REVISAO M-4): `Transcript` e `Protein` → `type`; `ProteinIsoform`, `ProteinChain` → subkinds de alta ordem; `GeneProduct` → `category ... of types`; moléculas `kind PrimaryTranscript`, `RNAMolecule`, `ProteinMolecule` (genset completo `TranslatedProtein`/`CleavedProtein`), ligadas aos tipos por `@instantiation`; eventos entre moléculas; `transcribedFrom`/`translatedFrom`/`cleavedFrom` entre tipos, relações comuns | "P05067-1" é um tipo de molécula, como "hepatocyte" é um tipo de célula. As cardinalidades dos eventos só valem para uma molécula (`createdInTranslation [1]`: uma tradução cria uma molécula) e as das derivações só para o tipo (`translatedFrom [1..*]`: HSPA1A e HSPA1B); antes os dois níveis estavam misturados numa classe só. Dependência histórica é entre indivíduos de primeira ordem, por isso as derivações viraram relações comuns (o `const` na ponta de destino mantém o teto `[1]` no gUFO). O Tonto trata `type` como sortal último: subtipo de `type` é `subkind`, e o supertipo comum de dois tipos últimos é `category of types`. Dados, IRIs e consultas não mudam |
| **Hierarquia de evidências** (2026-12-02): relator `AgeingEvidence` (media `Dataset`, `explainedBy` hallmark) com genset disjunto e completo `StudyEvidence` (media `Study`) / `CuratorAssessment` (media `Gene`); `StudyEvidence` dividida pelo desenho do estudo: `LongevityAssociation` (subkinds `CandidateGeneAssociation`, `GenomeWideAssociation`), `LifespanExperiment`, `SenescenceExperiment`, `AgeRelatedExpressionChange`, `ProgeroidSyndromeAssociation` | Antes `AgeingEvidence` era só a curadoria da GenAge (sempre sobre um gene) e as evidências de verdade ficavam em relatores soltos. Agora o alvo depende do tipo (variante, gene, composto) e o hallmark vale para qualquer tipo. A divisão segue o desenho do estudo, não a base. Estudo × curador segue o ECO (evidência de estudo × *curator inference*). O topo media também o assunto: `concerns [1..*]` → `category EvidenceSubject` (`GenomicElement` + `Compound`); as mediações dos subtipos especializam `concerns` (2026-12-02, resolve o warning `relator-mediates-one`). Alternativas testadas (category, kind) em `AVALIACAO_MODELO.md` 7e |
| **Subtipos de variante** (2026-12-02): dois gensets disjuntos e incompletos de `Variant` (pacote genoma, vista `variantes`): alteração (`SNV` SO:0001483, `Indel` SO:1000032, sem CNV, retirado por não ter instâncias) e consequência mais grave (`CodingVariant` → `Nonsense`/`Frameshift`/`Missense`/`SynonymousVariant`; `SpliceVariant`; `NoncodingVariant`, que junta UTR, RNA não codificante, íntron, região regulatória e intergênica) | Alteração é o que mudou no DNA; consequência é onde caiu, e depende do transcrito e da versão da anotação: o subkind registra a mais grave na anotação usada, na ordem do VEP (`scripts/etl/fontes/variacao.py`, `CONSEQUENCIAS`), e o termo fica no `soType`. Consequências: 3.057 não codificantes (2.022 intrônicas, 552 intergênicas com upstream/downstream, 309 UTR, 148 RNA não codificante, 26 promotor/enhancer/sítio de fator de transcrição), 318 codificantes (226 missense, 77 silenciosas, 9 nonsense, 3 frameshift, 3 stop/start_lost), 38 splice. Os 3 frameshift são Indel (um é o CCR5-Δ32, rs333); stop/start_lost são SNV. Classe do Ensembl variation (`var_class`, cache `dados/cache/ensembl_variacao.json`); sem rsID, padrões claros do rótulo. 3.433 SNV, 44 Indel, 127 sem tipo (24 rsIDs retirados, haplótipos, mudanças em proteína, sítios de restrição), no log. Nuclear/mitocondrial testado e retirado a pedido (11 mitocondriais explícitas; a LongevityMap registra algumas variantes de mtDNA no TP53) |
| `Pathway` (instâncias do Reactome), `subpathwayOf` e relator `PathwayParticipation` (produto × via) | Como a GO: termos como instâncias e a hierarquia como relação comum. O Reactome anota proteínas (UniProt), por isso o relator media `GeneProduct` |
| ~~`Organism` (táxon NCBI como instância), `ModelOrganismGene specializes GenomicElement`~~ (2026-12-01; substituído em 2026-12-03, linha seguinte); relator `OrthologyPrediction` (HCOP, com `supportCount`) | Ortologia é predição de uma fonte, com grau de apoio: relator, não relação comum |
| Relator `LifespanExperiment` com subkinds `GeneIntervention` (Open Genes) e `CompoundIntervention` (DrugAge), genset disjunto e completo | Atributos e mediações comuns (organismo, estudo, base, efeito, variação %) no relator geral; o alvo (gene ou composto) no subkind. O Tonto aceita `@mediation` em subkind de relator |
| `Compound` identificado pelo nome | A DrugAge não traz ChEBI nem PubChem |
| `type DiseaseType` (instâncias do Open Genes, com `icdCode`; instanciado por `kind Disease`, sem instâncias, via `@instantiation`, como CellType/Cell) ligado ao gene por `Gene associatedWithDisease DiseaseType` (relação comum; até 2026-12-02 era o relator `DiseaseAssociation`) | O código CID às vezes é uma faixa (F30-F39), por isso não é a identidade. A ligação é direta porque o Open Genes não diz o tipo dela (causa, risco, marcador); é a única exceção à regra "todo fato media a base" (a única fonte de doenças é o Open Genes) |
| `Tissue` (UBERON) e relator `TissueExpression` (nTPM), separado de `GeneExpression` | Outra medida (nTPM, não nCPM) e outro tipo de lugar (tecido, não célula) |
| `SenescenceExperiment` (CellAge; era `SenescenceEvidence`) com `effect`, `senescenceType`, `inCancerCell` | Cada linha da CellAge cita um PMID: é `StudyEvidence` (2026-12-02) |
| `AgeingHallmark` (kind, 12 instâncias) e `AgeingEvidence explainedBy [0..*] AgeingHallmark` (2026-12-01; desde 2026-12-02 na evidência geral e instanciado nas avaliações do Open Genes, M5) | Hallmarks de López-Otín et al. 2023 (PMID 36599349, `describedIn`). Instâncias, como os termos GO: a lista muda entre versões (9 em 2013, 12 em 2023). `[0..*]`: o hallmark nem sempre é conhecido e um gene pode agir em vários. Relação comum, como `occursIn` (opcional não pode ser `@mediation`) |
| `Significance.Suggestive` e `enum LifespanBackground` (`GeneIntervention.background`), 2026-12-03 (`REVISAO_2026-12-03.md`, S-1 e S-2) | O GWAS Catalog vai até p ≤ 1e-5, e o limiar genômico é 5e-8: chamar tudo de significativo era o script afirmando o que a fonte não diz. Resgate (vida mais longa em animal de vida encurtada) e epistasia (vida mais curta em animal de vida alongada) não são efeito sobre o envelhecimento normal |
| Cardinalidades da parte molecular, 2026-12-03 (`REVISAO_2026-12-03.md`, M-1 a M-3): `ProteinChain [1..*] -- createdInCleavage`, `Transcript [1..*] -- createdInProcessing`, `cleavedFrom [1..*] ProteinIsoform` | Um corte gera várias cadeias (insulina A e B; Aβ, AICD e sAPPβ da APP); o processamento do transcrito mitocondrial policistrônico gera vários RNAs maduros; a mesma cadeia sai de várias isoformas (Aβ42 da APP695, 751 e 770). O `[1]` de `cleavedFrom` vinha da convenção do UniProt, não do domínio |
| `type Taxon` (termo da NCBI Taxonomy, instanciado por `kind Organism`, sem instâncias) e `kind Gene` com `ofTaxon [1]` e subkinds `HumanGene` (`hgncId`) e `ModelOrganismGene` (`sourceId`), 2026-12-03 (`REVISAO_2026-12-03.md`, M-5 e M-6). `inOrganism` → `inTaxon`; `ofOrganism` → `Gene.ofTaxon`. As mediações de `OrthologyPrediction` apontam para `Gene`: mediar o subkind daria o hint `subkind-founded-on-relator` (testado) | *Mus musculus* é uma espécie, não um camundongo: o mesmo erro corrigido em `CellType`/`Cell` e `DiseaseType`/`Disease`. E o gene de camundongo é um gene: o genset disjunto `Gene` × `ModelOrganismGene` dizia o contrário. A identidade do gene é a do locus no genoma do táxon; HGNC, MGI etc. só dão o identificador |
| Alta ordem completa, 2026-12-03 (`REVISAO_2026-12-03.md`, M-8): `BiologicalProcess` (GO), `Pathway` (Reactome), `Tissue` (UBERON) e `AgeingHallmark` são `type`; instanciados por `event ProcessOccurrence` (GO, vias e hallmarks: `instanceOf`, `instanceOfPathway`, `instanceOfHallmark`) e `kind AnatomicalStructure` (tecidos), sem instâncias | "DNA repair" é um tipo de processo, como "hepatocyte" é um tipo de célula: o critério de `CellType`, `DiseaseType` e `Taxon` vale para todos os termos de referência. Os dados não mudam |
| Publicação × estudo, 2026-12-03 (M-11): `kind Publication` (`pubmedId`, `title`) `describes` (`@historicalDependence`, `[1..*]` por estudo) `event Study` (sem atributos); `FunctionalAnnotation basedOn` e `AgeingHallmark describedIn` apontam para `Publication` | O artigo é um objeto de informação, não um evento; a revisão dos hallmarks não relata estudo; o GAF cita o artigo, não diz qual estudo dele sustenta a anotação. Estudos: só os que alguma evidência relata (2.469); publicações: 7.912 |
| Coorte, 2026-12-03 (M-10): `collective Cohort` (`name`, `size [0..1]`), `@membership hasMember Person`, `recruitedFrom [1] Population`, `@participation participatedIn [1] Study`; `LongevityAssociation observedIn [1..*] Cohort` (antes `Population`); `Population participatedIn Study` saiu | Quem participa do estudo é a amostra, não a população inteira: "Italian" participava de 41 estudos como um só coletivo. Identidade da coorte: o estudo (LongevityMap: PMID; GWAS: a análise GCST) e a população; tamanho = soma do `NUMBER OF INDIVIDUALS` do estágio initial (só GWAS). `@subCollection` não serve: na UFO um coletivo tem uma só subcoleção de cada tipo (o Tonto exige `[1]`). 374 coortes, 54 com tamanho |

---

## 2. Problemas de modelagem (declarar no texto)

Só o que é escolha de modelo. O resto aparece na implementação (seção 3).

| # | Problema | Onde |
|---|---|---|
| M1 | **Termos GO e CL são instâncias**, não classes. Na UFO, processo é evento mas aqui vira indivíduo para os relatores apontarem para ele. **Tipo celular resolvido (2026-12-01):** `type CellType` (alta ordem), instanciado por `kind Cell` | `BiologicalProcess`, `CellType` |
| M2 | ~~"Gene participa do processo" abrevia "o produto do gene participa"~~. **Resolvido em 2026-12-01** (a anotação media `GeneProduct`) e **refinado em 2026-12-02**: o produto é a isoforma ou a cadeia, ligada ao gene pela cadeia molecular (pacote `molecular` do modelo). As consultas sobem por `annotatesProduct/(cleavedFrom?)/(translatedFrom?)/transcribedFrom`. A coluna 17 do GAF diz a forma anotada (isoforma ou cadeia); sem ela, a anotação vai para a isoforma canônica do UniProt, o que é uma convenção nossa (a anotação sem forma vale para os produtos do gene em geral) | `FunctionalAnnotation`, `GeneProduct` |
| M3 | **"Longevidade" reúne traços diferentes**: longevidade própria (LongevityMap, *life span*), dos pais (*parental longevity*, 62% do GWAS), *healthspan* e idade ao morrer. O atributo `trait` (termo EFO/OBA) distingue; declarar no texto quais traços contam | `LongevityAssociation` |
| M4 | **Decidido em 2026-11-30: `occursIn` continua opcional** (relação comum). Medido no recorte: 4,0% das anotações têm célula (6,0% nos genes da QC2), e exigir célula derrubaria a QC3 de 124 para 45 genes (`instancias/relatorio.md`). Pergunta original: `occursIn` opcional ou `@mediation`? Biologicamente, o processo ocorre em alguma célula. Hoje é relação comum `[0..*]`, porque o relator é o **registro** do GAF, que existe sem célula (só cerca de 3% das linhas de processo têm `occurs_in`), e porque há processos de organismo (GO:0007568 *aging*, GO:0008340 *determination of adult lifespan*). **Decidir depois do recorte** (3.4b) | `FunctionalAnnotation occursIn CellType` |

| M5 | **De onde vem o hallmark.** Até 2026-12-01 a evidência da GenAge recebia os hallmarks que o Open Genes atribui ao gene, o que juntava duas fontes num fato só. **Desde 2026-12-02** o hallmark fica na avaliação de curador do próprio Open Genes (`CuratorAssessment` registrada no Open Genes), que é quem atribui os mecanismos; a fonte aparece pelo `recordedIn` da avaliação. Continua derivado: o Open Genes atribui o mecanismo por termos GO e a nossa tabela liga mecanismo a hallmark (3.3b). Nenhuma fonte atual diz o hallmark de um estudo ou experimento, então `explainedBy` nas `StudyEvidence` fica sem instâncias (o modelo permite) | `AgeingEvidence explainedBy AgeingHallmark` |

| M6 | ~~Gene humano e gene de outra espécie são kinds diferentes~~ (até 2026-12-03). Hoje `Gene` é o gene de qualquer espécie (`ofTaxon`), com os subkinds `HumanGene` (HGNC) e `ModelOrganismGene` (MGI, RGD, ZFIN, FlyBase, WormBase, SGD): a autoridade só dá o identificador. Continua: o **Open Genes registra o experimento no gene humano**, embora o manipulado seja o ortólogo no organismo modelo. `GeneIntervention targetsGene Gene` já aceita o ortólogo; é a fonte que não o informa. O ortólogo sai de `OrthologyPrediction` no mesmo táxon (QC7) | `Gene`, `GeneIntervention` |
| M8 | **Os processos moleculares não são instanciados** (2026-12-02). Transcrição, processamento de RNA (splicing), tradução e corte de proteína são eventos (UFO-B) no modelo, mas nenhuma base registra um evento: registram o resultado ("o transcrito ENST… é do gene", "a isoforma P05067-4 é traduzida do ENST…"). Ficam no modelo para dar sentido às derivações instanciadas entre os tipos (`transcribedFrom`, `translatedFrom`, `cleavedFrom`), que resumem a cadeia de eventos; as moléculas que participam deles (`PrimaryTranscript`, `RNAMolecule`, `ProteinMolecule`) também não são instanciadas. A validação de mundo fechado pula as restrições sobre eventos e moléculas (`SEM_INSTANCIAS`). Desde 2026-12-03 transcritos, isoformas e cadeias são tipos de alta ordem, instanciados pelas moléculas (linha "Dois níveis" acima) | `Transcription`, `RNAProcessing`, `Translation`, `ProteinProcessing`, `PrimaryTranscript`, `RNAMolecule`, `ProteinMolecule` |
| M9 | **Desenho do estudo na LongevityMap** (2026-12-02). A LongevityMap mistura estudos de gene candidato e GWAS sem dizer qual. Regra: o registro é `GenomeWideAssociation` quando o artigo (PMID) está no GWAS Catalog, que só cataloga GWAS; senão, `CandidateGeneAssociation`. Um artigo de GWAS pode ter também uma análise de gene candidato, que a regra classifica como GWAS | `CandidateGeneAssociation`, `GenomeWideAssociation` |
| M7 | **"Longevidade" nos experimentos é tempo de vida do organismo modelo**, em geral médio ou mediano (`meanChangePercent`) ou máximo (`maxChangePercent`); não é a mesma coisa que os traços humanos do M3 | `LifespanExperiment` |

As simplificações do antigo módulo de pesquisa (população e estudo como kind) foram
superadas em 2026-12-03: `Study` é evento, descrito por uma `Publication`, e quem
participa dele é uma `Cohort` recrutada de uma `Population` (`REVISAO_2026-12-03.md`,
M-10 e M-11).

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
- A população do registro tem de estar entre as que participaram do `Study`
  (`Population participatedIn Study`).
- **Erros de curadoria corrigidos (2026-12-01, log `descartes.tsv`):** alelos ligados ao
  gene errado porque o nome do alelo é apelido/nome de outro gene na HGNC. Desde
  2026-12-03 as correções ficam na tabela `tabelas/correcoes_longevitymap.tsv` (não no
  código), aplicadas só se o registro ainda tem os valores da tabela (senão, log "NÃO
  aplicada"); e um **detector** marca no log todo registro novo com rótulo de variante que
  é apelido, parte do nome ou prefixo de alelo (`X*n`) de outro gene listado, para
  revisão (o dado não muda; com o recorte atual, 0 suspeitas).
  - APOE `E2`/`E3`/`E4` → DBT (nome "...transacylase E2"), DLD (apelido `E3`), UBE4B
    (apelido `E4`): 5 registros (389, G535, G536, G537, 555; PMIDs 24534555, 24746514).
    Corrigido para APOE, variante `E2/E3/E4`.
  - `ADA*2` (G22A, rs73598374, do gene ADA) → ADA2 (antigo CECR1): registro 242, PMID
    20174870. Corrigido para ADA (o mesmo grupo registra rs73598374 no ADA, PMID 21865054).
  - "Variante" que é o símbolo atual ou **anterior** de um gene do registro vira "só gene"
    (2026-12-03): `IL8` no CXCL8 (registro 115) e `C12orf44` no ATG101 (G461) eram
    variantes falsas. Apelido não entra nessa regra (é o caso do APOE): vai para o detector.
  - Procurados em toda a base: rótulo de variante que é apelido do gene listado (só os 5
    do APOE); os 28 nomes resolvidos por símbolo antigo/apelido (renomeações sem
    ambiguidade); gene do registro × gene do título do artigo (14 artigos, só o ADA suspeito).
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
- **`significance`:** derivada do `P-VALUE` (2026-12-03): `Significant` se p ≤ 5e-8
  (limiar genômico), senão `Suggestive`. O catálogo inclui tudo até 1e-5, então 528 das
  708 são sugestivas. Até 2026-12-02 era sempre `Significant`, o que punha na QC1 as
  sugestivas. Sem p-valor legível, a associação sai (log). **`pValue`:** coluna `P-VALUE`.
  **`trait`:** URI de `MAPPED_TRAIT_URI`.
- **`soType`:** coluna `CONTEXT` (intron_variant, missense_variant...), sem precisar
  do VEP. O VEP só é necessário para as variantes da LongevityMap.
- **Estudo:** um por `PUBMEDID` (28), com `name` = título do artigo. O `STUDY
  ACCESSION` (GCST) entra no `sourceId` da associação (`GCST...:rs...`).
- **População:** do `gwas-catalog-ancestry.tsv`, estágio `initial`: `BROAD ANCESTRAL
  CATEGORY` + `COUNTRY OF RECRUITMENT`. 4 estudos têm mais de uma.
- **Efeito:** `OR or BETA` está vazio em 180 linhas. Ainda não está no modelo.
- *texto*: 62% das associações do GWAS são longevidade **dos pais**, medida no genoma
  dos filhos (UK Biobank).

### 3.3 GenAge

- Uma `CuratorAssessment` por gene (era `AgeingEvidence` até 2026-12-01), com
  `reason` separado por vírgula (64 genes têm mais de um).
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
  (23 mecanismos; 7 exatos, 16 agrupados). Conferido no artigo de 2023 (2026-12-01):
  mtDNA e lâmina nuclear estão em instabilidade genômica, retrotransposons em alterações
  epigenéticas e o dano à matriz extracelular em alterações da comunicação intercelular
  (a 1ª versão da tabela deixava a matriz extracelular sem hallmark). O texto do artigo
  confirma os integrativos; a divisão entre primários e antagonistas vem da Figura 1
  dele. Mecanismo novo, fora da tabela, vai para o log.
- **Gene:** `ncbiId` (Entrez) → HGNC; senão, o símbolo (3.1). Desde 2026-12-02 cada
  gene do recorte que o Open Genes tem vira uma `CuratorAssessment` registrada no Open
  Genes, explicada pelos hallmarks dos seus mecanismos (M5). A avaliação da GenAge não
  recebe mais hallmark.
- **Números (2026-12-01):** ver `instancias/relatorio.md` e AVALIACAO_MODELO.md 7b.
  Nenhuma evidência em *dysbiosis* (o Open Genes não tem o mecanismo).
- `Open Genes usesVocabulary GO` é instanciado (a atribuição usa a GO).
- *texto*: a ligação é derivada (M5), por gene, e herda a cobertura da GO.
- *texto*: licença dos dados do Open Genes não declarada (o código é MPL-2.0); citar o
  artigo.

### 3.8 Extensões de 2026-12-01 (fora da proposta)

Recorte: as fontes grandes (Reactome, HCOP, HPA tecidos, experimentos e doenças do
Open Genes) entram só para os genes da LongevityMap e da GenAge (999; o número atual está em `instancias/relatorio.md`). DrugAge e CellAge
entram inteiras (são pequenas e curadas, como a GenAge). Desde 2026-12-03 o recorte é
parâmetro (`--recorte`, com `cellage` e `opengenes` além das duas do padrão); o
relatório conta os genes da CellAge fora do recorte (695 no padrão), que ficam sem GAF,
HPA, Reactome, HCOP e fichas do Open Genes. Números atuais em
`instancias/relatorio.md`.

- **Produtos (M2), até 2026-12-01:** acesso UniProt canônico ou RNAcentral, ligado ao
  gene pela HGNC (`encodedBy`). Substituído pela cadeia molecular (3.4c).
- **Reactome:** `UniProt2Reactome.txt` (nível mais baixo, só *Homo sapiens*); vias
  anotadas mais os ancestrais pelo `ReactomePathwaysRelation.txt`. O código de evidência
  (TAS ou IEA) fica no relator.
- **HCOP:** 6 organismos (camundongo, rato, peixe-zebra, mosca, verme, levedura). Fica a
  predição com **pelo menos 2 recursos** (`HCOP_SUPORTE_MIN`); com 3, o corte usual,
  caem FOXO1/FOXO3/FOXO4 → *daf-16*, o par clássico da longevidade. O ID do gene de
  organismo modelo é o da autoridade (MGI:, RGD:, ZFIN:, FlyBase, WormBase, SGD:);
  sem ele, o Ensembl ou o NCBI Gene.
- **Organismos:** `tabelas/organismos.tsv` (nome na fonte → nome científico → táxon
  NCBI, consultado no esearch da NCBI Taxonomy). Aproximados: *Zaprionus paravittiger*
  e *Ceriodaphnia affinis* (espécies ausentes da NCBI → gênero) e o "hamster" do Open
  Genes (→ *Mesocricetus auratus*).
- **Open Genes, experimentos:** `researches.increaseLifespan` da ficha de cada gene.
  Entram os resultados sobre tempo de vida (aumenta/diminui, inclusive em animais com
  tempo de vida alterado); os de **sobrevivência sob estresse** saem (log). Estudo = PMID;
  sem PMID, o DOI é convertido no PubMed (esearch `[doi]`); sem nenhum dos dois, sai.
  `meanChangePercent` = variação da média, ou da mediana quando não há média.
  **Fundo genético** (2026-12-03, `GeneIntervention.background`): o Open Genes separa os
  resultados em animais de vida já encurtada ou alongada (*…in animals with decreased /
  increased lifespans*). Até 2026-12-02 eles viravam `Increases`/`Decreases` como os
  outros; agora o efeito fica e o fundo é `ShortLived` (aumento = resgate, 45) ou
  `LongLived` (diminuição = epistasia, 20). A QC7 separa por fundo.
- **Open Genes, doenças:** campo `diseases` da busca (nome e CID-10), só genes do recorte.
- **DrugAge:** uma linha = um `CompoundIntervention`; `sourceId` = `DrugAge:<hash>`
  (a base não tem ID; desde 2026-12-03 é um hash do conteúdo da linha, não o número da
  linha, que mudava com qualquer inserção; o mesmo vale para a CellAge e para os
  registros de mudança com a idade e de síndrome progeroide do Open Genes. Linha repetida
  exatamente na fonte ganha sufixo `-2`: 7 na DrugAge, 21 no Open Genes). Efeito: pela variação média (ou máxima, se não houver média);
  `NS` na significância → `NoEffect`. O composto é identificado pelo nome em minúsculas.
- **CellAge:** `cellage3.tsv`, uma linha = um `SenescenceExperiment` (era `SenescenceEvidence`), com o PMID da linha.
  O tipo celular/linhagem não está nesse arquivo: a evidência não aponta para `CellType`.
- **HPA tecidos:** `rna_tissue_consensus.tsv`, nTPM ≥ 1; 51 tecidos → UBERON pela
  tabela `tabelas/hpa_uberon.tsv` (todos exatos; 9 com nome diferente na UBERON, ex.:
  *heart muscle* → *cardiac muscle tissue*). Como na CL, `HPA_tissue usesVocabulary
  UBERON` não é instanciado: o mapeamento é nosso.
- *texto*: as extensões respondem a QCs novas (QC7–QC12), fora da proposta; cada uma
  traz uma fonte nova (FONTES.md [13]–[20]).

### 3.8b Evidências e parte molecular (2026-12-02)

- **LongevityMap, desenho do estudo (M9):** PMID no GWAS Catalog inteiro (qualquer
  traço, não só o recorte de longevidade) → `GenomeWideAssociation`; senão,
  `CandidateGeneAssociation`. O GWAS Catalog entra todo como `GenomeWideAssociation`.
- **Open Genes, avaliações de curador:** uma por gene do recorte que o Open Genes tem
  (`sourceId` = símbolo no Open Genes), com os hallmarks (3.3b).
- **Open Genes, mudanças com a idade:** `researches.ageRelatedChangesOfGene` da ficha
  de cada gene (cache `opengenes_pesquisas.json`). Direção pelo início de `changeType`
  (*increased…*/*decreased…*); a amostra fica como texto (não há termo UBERON). O
  organismo passa pela `tabelas/organismos.tsv` (inclui *Homo sapiens* e aproximações
  marcadas na coluna nota). PMID como nos experimentos (DOI → PubMed).
- **Open Genes, síndromes progeroides:** `researches.geneAssociatedWithProgeriaSyndromes`;
  a síndrome fica como texto (a API não dá código CID). Os registros de associação
  genética do Open Genes (`geneAssociatedWithLongevityEffects`) não entram: repetem a
  LongevityMap e o GWAS Catalog.

### 3.4c Cadeia molecular (UniProt + Ensembl, 2026-12-02)

- **Proteínas:** os acessos do GAF e do Reactome, consultados no UniProt (REST, JSON;
  cache `uniprot.json`): isoformas (`ALTERNATIVE PRODUCTS`), referências cruzadas ao
  Ensembl (transcrito, gene e, quando há várias isoformas, qual) e as features `Chain`
  e `Peptide`.
- **Isoforma:** ID do UniProt (`P05067-1`); entrada de uma isoforma só usa o acesso
  (`P02649`). Referência ao Ensembl sem isoforma → isoforma canônica. Isoforma sem
  transcrito no Ensembl atual sai (log).
- **Cadeia:** `Chain`/`Peptide` com `featureId` (PRO_…), exceto as que cobrem a isoforma
  inteira (1 até o fim): essas não foram cortadas, são a própria isoforma. As posições
  são da isoforma canônica, por isso `cleavedFrom` aponta para ela. No modelo a cadeia
  pode vir de várias isoformas (`[1..*]`, 2026-12-03); ligar também as outras isoformas
  que contêm a sequência exigiria comparar as sequências do UniProt (não feito).
- **Transcritos:** Ensembl REST `POST /lookup/id?expand=1` (cache
  `ensembl_transcritos.json`): todos os transcritos dos genes do recorte, mais os que
  as isoformas citam. Gene do transcrito: ENSG → HGNC. `isCanonical` = canônico do
  Ensembl (MANE Select quando há).
- **GAF → produto:** coluna 17 (`UniProtKB:P05067-4` → isoforma;
  `UniProtKB:P05067-PRO_0000000092` → cadeia); vazia → isoforma canônica. RNAcentral →
  transcrito canônico do gene (só 2 RNAs no recorte). Anotação cujo produto não se
  resolve sai (log). Duas linhas que caem no mesmo produto (coluna 17 igual à canônica)
  viram uma anotação só.
- **Reactome → produto:** a coluna 1 já pode ser a isoforma (`P12345-2`).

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
- **Gene da linha:** pelo Ensembl; pelo símbolo só se o Ensembl da HGNC para aquele gene
  não está no arquivo (2026-12-03). O HPA tem segundos loci com o mesmo símbolo
  (ENSG00000277196 "PRODH", ENSG00000258724 "PINX1") que caíam em cima do gene da HGNC
  com outro valor; apareceu ao pôr a CellAge no recorte.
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
