"""Subtipos de Variant (pacote genoma): tipo de alteração e consequência mais grave.

Alteração (genset VariantAlterationTypes, SNV/Indel): com rsID, a classe da variante no
Ensembl variation (var_class); sem rsID, pelo rótulo da fonte, só nos padrões claros. O
resto fica sem tipo de alteração (genset incompleto) e vai para o log.

Consequência (genset VariantConsequences): o termo SO mais grave entre os soType da
variante, na ordem do VEP. Precisa de todos os soType: roda depois do GWAS e do VEP.
"""
from __future__ import annotations

import re

from .. import apis
from ..contexto import Contexto
from ..log import info

RE_INDEL = re.compile(r"(?i)ins|del|\d+G/\d+G")      # repetição (VNTR, (GT)n) não é indel na SO
RE_SNV = re.compile(r"(?i)^(mt)?-?\d{2,5}[ACGT](>|/)?[ACGT]?$|^(mt)?[ACGT]-?\d{2,5}[ACGT]$|^-?\d+[ACGT]>[ACGT]$")

# classe do Ensembl -> subkind de alteração
CLASSES = {"SNP": "SNV", "indel": "Indel", "insertion": "Indel", "deletion": "Indel"}

# Termos SO de consequência na ordem de gravidade do VEP -> subkind de Variant.
CONSEQUENCIAS = [
    ("SO:0001574", "SpliceVariant"),                # splice_acceptor_variant
    ("SO:0001575", "SpliceVariant"),                # splice_donor_variant
    ("SO:0001587", "NonsenseVariant"),              # stop_gained
    ("SO:0001589", "FrameshiftVariant"),            # frameshift_variant
    ("SO:0001578", "CodingVariant"),                # stop_lost
    ("SO:0002012", "CodingVariant"),                # start_lost
    ("SO:0001821", "CodingVariant"),                # inframe_insertion
    ("SO:0001822", "CodingVariant"),                # inframe_deletion
    ("SO:0001583", "MissenseVariant"),              # missense_variant
    ("SO:0001818", "CodingVariant"),                # protein_altering_variant
    ("SO:0001787", "SpliceVariant"),                # splice_donor_5th_base_variant
    ("SO:0001630", "SpliceVariant"),                # splice_region_variant
    ("SO:0002170", "SpliceVariant"),                # splice_donor_region_variant
    ("SO:0002169", "SpliceVariant"),                # splice_polypyrimidine_tract_variant
    ("SO:0001626", "CodingVariant"),                # incomplete_terminal_codon_variant
    ("SO:0002019", "CodingVariant"),                # start_retained_variant
    ("SO:0001567", "CodingVariant"),                # stop_retained_variant
    ("SO:0001819", "SynonymousVariant"),            # synonymous_variant
    ("SO:0001580", "CodingVariant"),                # coding_sequence_variant
    ("SO:0001620", "NoncodingVariant"),             # mature_miRNA_variant
    ("SO:0001623", "NoncodingVariant"),             # 5_prime_UTR_variant
    ("SO:0001624", "NoncodingVariant"),             # 3_prime_UTR_variant
    ("SO:0001792", "NoncodingVariant"),             # non_coding_transcript_exon_variant
    ("SO:0001627", "NoncodingVariant"),             # intron_variant
    ("SO:0001619", "NoncodingVariant"),             # non_coding_transcript_variant
    ("SO:0001631", "NoncodingVariant"),             # upstream_gene_variant
    ("SO:0001632", "NoncodingVariant"),             # downstream_gene_variant
    ("SO:0001782", "NoncodingVariant"),             # TF_binding_site_variant
    ("SO:0001566", "NoncodingVariant"),             # regulatory_region_variant
    ("SO:0001628", "NoncodingVariant"),             # intergenic_variant
]
SUBTIPOS_CONSEQUENCIA = list(dict.fromkeys(c for _, c in CONSEQUENCIAS))


def classificar(ctx: Contexto):
    info("Ensembl variation (subtipos de variante)...")
    rsids = {v["rs"] for v in ctx.variantes.values() if v["rs"]}
    res = apis.classes_variantes(rsids, log=info, offline=ctx.offline)
    for v in ctx.variantes.values():
        if v["rs"]:
            d = res.get(v["rs"]) or {}
            v["alteracao"] = CLASSES.get(d.get("var_class"))
            if not v["alteracao"]:
                ctx.log.descarta("Ensembl", v["rs"], "classe da variante desconhecida (fica sem SNV/Indel)",
                                 d.get("var_class") or "rsID retirado")
        else:
            r = sorted(v["descricoes"])[0]
            if RE_INDEL.search(r):
                v["alteracao"] = "Indel"
            elif RE_SNV.match(r):
                v["alteracao"] = "SNV"
            else:
                ctx.log.descarta("variantes", r, "rótulo sem tipo de alteração claro (fica sem SNV/Indel)")
        ctx.n[f"var_{v['alteracao'] or 'sem_alteracao'}"] += 1
        for so, sub in CONSEQUENCIAS:
            if so in v["so"]:
                v["consequencia"] = sub
                break
        if v["consequencia"]:
            ctx.n[f"var_{v['consequencia']}"] += 1
