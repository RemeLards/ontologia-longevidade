"""relatorio.md: indivíduos por classe, números por fonte, medições do M4 e descartes."""
from __future__ import annotations

import collections
from datetime import date

from .config import GWAS_LIMIAR, HALLMARKS, HCOP_ESPECIES, HCOP_SUPORTE_MIN
from .contexto import Contexto
from .fontes.variacao import SUBTIPOS_CONSEQUENCIA
from .log import br


def escrever_relatorio(ctx: Contexto, m4: dict[str, int]):
    linhas = (_cabecalho(ctx) + _tabela_fontes(ctx) + _tabela_m4(m4) + _tabela_descartes(ctx))
    (ctx.saida / "relatorio.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _cabecalho(ctx: Contexto) -> list[str]:
    n = ctx.n
    return [
        "# Relatório da instanciação",
        "",
        f"Gerado por `scripts/instanciar.py` em {date.today().isoformat()}. Não editar: rodar de novo.",
        "",
        "## Indivíduos por classe",
        "",
        "| Classe | Indivíduos |",
        "|---|---|",
    ] + [f"| `{k}` | {br(v)} |" for k, v in sorted(ctx.g.tipos.items())] + [
        "",
        f"Triplas: {br(n['triplas_total'])} no arquivo completo, {br(n['triplas_amostra'])} na amostra.",
        "",
    ]


def _tabela_fontes(ctx: Contexto) -> list[str]:
    n = ctx.n
    hcop_por_especie = ", ".join(f"{e}: {br(n['hcop_' + e])}" for e in HCOP_ESPECIES)
    por_hallmark = ", ".join(f"{HALLMARKS[k][0]}: {n['og_hallmark_' + k]}" for k in HALLMARKS)
    linhas = [
        # LongevityMap
        ("LongevityMap", "registros no CSV", n['lm_registros']),
        ("LongevityMap", "associações instanciadas",
         f"{n['lm_associacoes']} ({n['lm_Significant']} significativas, {n['lm_NotSignificant']} não)"),
        ("LongevityMap", "gene + variante / só gene / só variante",
         f"{n['lm_gene+variante']} / {n['lm_só gene']} / {n['lm_só variante']}"),
        ("LongevityMap", "nomes de gene distintos", n['lm_nomes_gene']),
        ("LongevityMap", "nomes de gene que não são símbolo atual",
         f"{n['lm_nomes_gene_nao_atuais']} (resolvidos por anterior/alias: {n['lm_nomes_gene_resolvidos_hgnc']})"),
        ("LongevityMap", "genes (hgncId)", len(ctx.genes_lm)),
        ("LongevityMap", "rsIDs anotados pelo VEP", f"{n['lm_rsids_vep']} de {n['lm_rsids']}"),
        ("LongevityMap", "registros com vários genes e variante sem rsID (par desconhecido)", n['lm_registros_par_ambiguo']),
        ("LongevityMap", "registros corrigidos (`tabelas/correcoes_longevitymap.tsv`) / suspeitas novas do detector "
         "(alelo ligado ao gene errado?)", f"{n['lm_corrigidos']} / {n['lm_suspeitas']}"),
        ("LongevityMap", "gene candidato / genoma inteiro (PMID no GWAS Catalog)",
         f"{n['lm_CandidateGeneAssociation']} / {n['lm_GenomeWideAssociation']}"),
        # GenAge, Open Genes, hallmarks
        ("GenAge", "avaliações de curador",
         f"{n['genage_evidencias']} (com mais de um motivo: {n['genage_varios_motivos']}; "
         f"símbolo antigo: {n['genage_simbolo_antigo']})"),
        ("Open Genes", "genes na base / avaliações de curador (genes do recorte) / com hallmark / sem hallmark",
         f"{n['og_genes']} / {n['og_avaliacoes']} / {n['og_aval_com_hallmark']} / {n['og_aval_sem_hallmark']}"),
        ("Open Genes", "avaliações com mais de um hallmark / genes da GenAge fora do Open Genes",
         f"{n['og_aval_varios_hallmarks']} / {n['genage_fora_opengenes']}"),
        ("Hallmarks", "avaliações do Open Genes por hallmark", por_hallmark),
        ("Open Genes", "mudanças com a idade (aumenta / diminui) / genes",
         f"{n['og_mudancas_idade']} ({n['og_mudanca_Increased']} / {n['og_mudanca_Decreased']}) / {len(ctx.genes_mudanca)}"),
        ("Open Genes", "associações com síndrome progeroide / genes", f"{n['og_progeroides']} / {len(ctx.genes_progeroides)}"),
        # Cadeia molecular
        ("UniProt", "acessos (GAF + Reactome) / isoformas (não canônicas) / cadeias e peptídeos",
         f"{n['proteinas_acessos']} / {n['isoformas']} ({n['isoformas_nao_canonicas']}) / {n['cadeias']}"),
        ("UniProt", "acessos com mais de uma isoforma / isoformas de mais de um gene / cadeias iguais à isoforma (fora)",
         f"{n['proteinas_com_varias_isoformas']} / {n['isoformas_varios_genes']} / {n['cadeias_iguais_a_isoforma']}"),
        ("UniProt", "acessos cuja canônica não tem transcrito (anotação vai para outra isoforma)",
         n['acessos_canonica_sem_transcrito']),
        ("Ensembl", "transcritos (codificantes / outros) / genes do recorte com mais de um",
         f"{br(n['transcritos'])} ({br(n['transcritos_codificantes'])} / {br(n['transcritos_outros'])}) / "
         f"{n['genes_com_varios_transcritos']}"),
        # Reactome, HCOP
        ("Reactome", "linhas / participações / vias anotadas / vias com ancestrais / genes do recorte",
         f"{br(n['reactome_linhas'])} / {br(n['reactome_participacoes'])} / {n['reactome_vias_usadas']} / "
         f"{n['reactome_vias']} / {n['reactome_genes']}"),
        ("HCOP", f"predições (suporte ≥ {HCOP_SUPORTE_MIN}) / genes humanos / genes de organismo modelo",
         f"{br(n['hcop_predicoes'])} / {n['hcop_genes_humanos']} / {br(n['hcop_genes_modelo'])}"),
        ("HCOP", "predições por organismo", hcop_por_especie),
        ("HCOP", "abaixo do suporte mínimo (fora)", br(n['hcop_abaixo_suporte'])),
        # Open Genes: experimentos e doenças
        ("Open Genes", "genes do recorte consultados / experimentos / PMID achado pelo DOI",
         f"{n['og_genes_consultados']} / {n['og_experimentos']} / {n['og_exp_pmid_por_doi']}"),
        ("Open Genes", "experimentos que aumentam / diminuem / sem efeito",
         f"{n['og_exp_Increases']} / {n['og_exp_Decreases']} / {n['og_exp_NoEffect']}"),
        ("Open Genes", "fundo normal: aumentam / diminuem; resgate (aumenta em vida encurtada) / epistasia "
         "(diminui em vida alongada)",
         f"{n['og_exp_Increases_Normal']} / {n['og_exp_Decreases_Normal']}; "
         f"{n['og_exp_Increases_ShortLived']} / {n['og_exp_Decreases_LongLived']}"),
        ("Open Genes", "experimentos com mais de um gene-alvo", n['og_exp_varios_genes']),
        ("Open Genes", "doenças / associações gene–doença (recorte)", f"{n['og_doencas']} / {n['og_assoc_doenca']}"),
        # DrugAge, CellAge, HPA tecidos, táxons
        ("DrugAge", "linhas / experimentos / compostos",
         f"{n['drugage_linhas']} / {n['drugage_experimentos']} / {n['drugage_compostos']}"),
        ("DrugAge", "aumentam / diminuem / sem efeito",
         f"{n['drugage_Increases']} / {n['drugage_Decreases']} / {n['drugage_NoEffect']}"),
        ("CellAge", "linhas / evidências / genes",
         f"{n['cellage_linhas']} / {n['cellage_evidencias']} / {len(ctx.genes_cellage)}"),
        ("CellAge", "induz / inibe / incerto",
         f"{n['cellage_Induces']} / {n['cellage_Inhibits']} / {n['cellage_Unclear']}"),
        ("HPA tecidos", "linhas / expressões no recorte (nTPM ≥ 1) / tecidos",
         f"{br(n['hpat_linhas'])} / {br(n['hpat_expressoes'])} / {len(ctx.tecidos)}"),
        ("Táxons", "total (DrugAge, Open Genes, HCOP; inclui Homo sapiens, táxon dos genes humanos)", len(ctx.organismos)),
        # GWAS e variantes
        ("GWAS", f"associações significativas (p ≤ {GWAS_LIMIAR}) / sugestivas", f"{n['gwas_Significant']} / {n['gwas_Suggestive']}"),
        ("GWAS", "associações",
         f"{n['gwas_associacoes']} (com parental longevity entre os traços: {n['gwas_parental']}; com mais de um traço: "
         f"{n['gwas_varios_traits']}, que recebem o primeiro traço de longevidade listado)"),
        ("GWAS", "GCST / PMIDs", f"{n['gwas_gcst']} / {n['gwas_pmids']}"),
        ("GWAS", "estudos com população derivada (tabela `populacoes_gwas_nr.tsv`)", n['gwas_estudos_pop_derivada']),
        ("GWAS", "variantes sem rsID", n['gwas_variante_sem_rs']),
        ("Variantes", "total / com rsID / com gene (locatedIn)",
         f"{len(ctx.variantes)} / {n['variantes_rs']} / {n['variantes_com_gene']}"),
        ("Variantes", "SNV / Indel / sem tipo de alteração", f"{n['var_SNV']} / {n['var_Indel']} / {n['var_sem_alteracao']}"),
        ("Variantes", "consequência mais grave", " / ".join(f"{c} {n['var_' + c]}" for c in SUBTIPOS_CONSEQUENCIA)),
        # Recorte
        ("QC2", "genes LongevityMap ∩ GenAge", len(ctx.qc2)),
        ("Recorte", f"genes de {' ∪ '.join(ctx.fontes_recorte)} (`--recorte`)", len(ctx.recorte)),
        ("Recorte", "genes da CellAge fora do recorte (sem GAF, HPA, Reactome, HCOP, Open Genes)", n['genes_cellage_fora_recorte']),
        # GAF, GO, HPA
        ("GAF", "linhas de processo (P)", br(n['gaf_linhas_P'])),
        ("GAF", "fora: NOT / upstream / ND / ComplexPortal / outro tipo de produto / sem hgncId",
         f"{n['gaf_fora_NOT']} / {n['gaf_fora_upstream']} / {n['gaf_fora_ND']} / {n['gaf_fora_complexo']} / "
         f"{n['gaf_fora_tipo_produto']} / {n['gaf_sem_hgnc']}"),
        ("GAF", "linhas no recorte / anotações (produto, termo, evidência, referência) / instanciadas",
         f"{br(n['gaf_linhas_recorte'])} / {br(n['gaf_anotacoes'])} / {br(n['gaf_anotacoes_emitidas'])}"),
        ("GAF", "anotações em cadeia / em isoforma não canônica (coluna 17)",
         f"{n['gaf_em_cadeia']} / {n['gaf_em_isoforma_nao_canonica']}"),
        ("GAF", "anotações com `basedOn` (PMID)", br(n['gaf_baseada_em_estudo'])),
        ("GO", "termos anotados / processos instanciados (com ancestrais)", f"{br(n['go_termos_usados'])} / {br(n['go_processos'])}"),
        ("HPA", "linhas / expressões no recorte (nCPM ≥ 1)", f"{br(n['hpa_linhas'])} / {br(n['hpa_expressoes'])}"),
        # Estudos
        ("Publicações", "total (PMIDs das evidências, do GAF e a revisão dos hallmarks)", len(ctx.publicacoes)),
        ("Estudos", "relatados por evidências (LongevityMap, GWAS, Open Genes, DrugAge, CellAge)", len(ctx.estudos)),
        ("Coortes", "total / com tamanho (GWAS)", f"{len(ctx.coortes)} / {n['coortes_com_tamanho']}"),
        ("Populações", "total", len(ctx.populacoes)),
    ]
    return ["## Fontes", "", "| Fonte | Número | Valor |", "|---|---|---|"] + \
        [f"| {f} | {o} | {v} |" for f, o, v in linhas] + [""]


def _tabela_m4(m: dict[str, int]) -> list[str]:
    def pct(a, b):
        return f"{100 * m[a] / m[b]:.1f}%"
    linhas = [
        ("Anotações no recorte", br(m['anotacoes_recorte'])),
        ("... com `occurs_in(CL)`", f"{br(m['anotacoes_com_cl'])} ({pct('anotacoes_com_cl', 'anotacoes_recorte')})"),
        ("Anotações dos genes da QC2", br(m['anotacoes_qc2'])),
        ("... com `occurs_in(CL)`", f"{br(m['anotacoes_qc2_com_cl'])} ({pct('anotacoes_qc2_com_cl', 'anotacoes_qc2')})"),
        ("Genes da QC2 com alguma anotação com célula", f"{m['genes_qc2_com_cl']} de {m['genes_qc2']}"),
        ("Anotações em processo de organismo (GO:0032501, GO:0007568 e descendentes)", br(m['anotacoes_processo_organismo'])),
        ("... com `occurs_in(CL)`", br(m['anotacoes_processo_organismo_com_cl'])),
        ("QC3, todas as evidências: genes da QC2 / só com anotações com célula",
         f"{m['genes_qc3_todas']} / {m['genes_qc3_so_com_cl']}"),
        ("QC3, experimental + IBA: genes da QC2 / só com anotações com célula",
         f"{m['genes_qc3_padrao']} / {m['genes_qc3_padrao_so_com_cl']}"),
    ]
    return ["## Medições para o M4 (PROBLEMAS_JUNCAO.md 3.4b)", "", "| Medida | Valor |", "|---|---|"] + \
        [f"| {k} | {v} |" for k, v in linhas] + [""]


def _tabela_descartes(ctx: Contexto) -> list[str]:
    desc = collections.Counter(ctx.log.contagem)
    return ["## Descartes e ajustes (detalhe em `log/descartes.tsv`)", "", "| Fonte | Motivo | Ocorrências |", "|---|---|---|"] + \
        [f"| {f} | {mo} | {k} |" for (f, mo), k in sorted(desc.items())]
