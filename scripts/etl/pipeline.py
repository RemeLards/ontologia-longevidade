"""A sequência do ETL. A ordem das etapas importa; as dependências estão nos comentários."""
from __future__ import annotations

from pathlib import Path

from . import entidades, saida
from .contexto import Contexto
from .fontes import (cellage, drugage, gaf, genage, gwas, hallmarks, hcop, hpa, longevitymap,
                     molecular, opengenes, reactome, recursos, variacao, vep)
from .log import br, info
from .referencias import carregar_referencias


def rodar(offline: bool, fontes_recorte: list[str], pasta_saida: Path):
    ctx = Contexto(carregar_referencias(), offline, fontes_recorte, pasta_saida)

    # 1. Fontes que definem o recorte de genes
    recursos.instanciar(ctx)
    lm = longevitymap.instanciar(ctx)
    genage.instanciar(ctx)
    cellage.instanciar(ctx)             # antes do recorte: --recorte pode incluir a CellAge
    hallmarks.instanciar(ctx)
    og = opengenes.carregar_genes(ctx)  # idem: --recorte pode incluir o Open Genes
    ctx.definir_recorte()

    # 2. Fontes que dependem do recorte (ou não dependem de nada)
    opengenes.avaliacoes(ctx, og)
    gwas.instanciar(ctx)
    vep.anotar(ctx, lm)                 # soType e locatedIn das variantes da LongevityMap
    variacao.classificar(ctx)           # SNV/Indel e consequência: depois de todos os soType
    anot = gaf.extrair(ctx)             # registra produtos gênicos (ctx.produtos)
    m4 = gaf.medir_m4(ctx, anot)
    vias = reactome.extrair(ctx)        # idem
    hcop.instanciar(ctx)
    opengenes.experimentos(ctx)
    opengenes.pesquisas(ctx)
    drugage.instanciar(ctx)
    hpa.tipos_celulares(ctx)
    hpa.tecidos(ctx)

    # 3. Produtos gênicos: precisam de todos os produtos do GAF e do Reactome
    entidades.variantes(ctx)
    mol = molecular.construir(ctx)
    gaf.emitir(ctx, anot, mol)
    reactome.emitir(ctx, vias, mol)

    # 4. Entidades compartilhadas, depois de todos que as citam
    entidades.tipos_celulares(ctx)      # citados pelo GAF e pelo HPA
    entidades.estudos(ctx)              # títulos do PubMed
    entidades.genes(ctx)                # depois de todos os que citam genes
    entidades.tecidos_e_taxons(ctx)     # depois dos genes: inclui o táxon humano deles

    info("Gravando...")
    saida.gravar(ctx, m4)
    info(f"Pronto: {br(ctx.n['triplas_total'])} triplas. Ver {ctx.saida / 'relatorio.md'}")
