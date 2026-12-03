"""Cadeia molecular (PROBLEMAS_JUNCAO.md 7.1): gene -> Transcript -> ProteinIsoform -> ProteinChain.

Constrói os nós dos produtos citados pelo GAF e pelo Reactome (ctx.produtos), com o
UniProt (isoformas, transcritos de cada isoforma, cadeias e peptídeos) e o Ensembl
(transcritos de cada gene: biotipo, canônico). Depois, CadeiaMolecular.alvo() diz em
que nó cai cada produto (base, acesso, forma) das anotações e participações.

Regras:
  - cadeia que cobre a proteína inteira não é corte: a anotação vai para a isoforma;
  - isoforma sem transcrito no Ensembl atual fica fora (e o que aponta para ela também);
  - anotação sem forma vai para a isoforma canônica; se a canônica não tem transcrito,
    para a 1ª isoforma do acesso que tem (3.4c, M8);
  - produto RNAcentral vai para o transcrito canônico do gene, se houver um só.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pyoxigraph as ox

from .. import apis
from ..contexto import Contexto
from ..log import info
from ..rdf import booleano, grupo_qc2, lh, lit, nn


@dataclass
class CadeiaMolecular:
    # isoforma -> {"acc", "canonica", "tx": {(ENST, ENSG)}, "ok": [ENST com transcrito no Ensembl]}
    iso: dict[str, dict] = field(default_factory=dict)
    canonica: dict[str, str] = field(default_factory=dict)        # acesso -> isoforma canônica
    representante: dict[str, str] = field(default_factory=dict)   # acesso -> isoforma das anotações sem forma
    cadeias: dict[str, dict] = field(default_factory=dict)        # "acc-PRO_x" emitidas -> {"acc", "nome", "tipo"}
    cadeias_inteiras: dict[str, str] = field(default_factory=dict)   # cadeia = isoforma inteira -> acesso
    rna_tx: dict[str, str] = field(default_factory=dict)          # URS do RNAcentral -> ENST
    rotulos: dict[str, str] = field(default_factory=dict)         # IRI do nó -> rótulo

    def alvo(self, prod: tuple[str, str, str]) -> ox.NamedNode | None:
        """Produto do GAF ou do Reactome -> nó (isoforma, cadeia ou transcrito) ou None."""
        base, acc, forma = prod
        if base == "RNAcentral":
            t = self.rna_tx.get(acc)
            return nn("tx", t) if t else None
        if forma.startswith("PRO_"):
            k = f"{acc}-{forma}"
            if k in self.cadeias:
                return nn("prot", k)
            if k not in self.cadeias_inteiras:
                return None
            forma = ""        # a "cadeia" é a isoforma inteira, sem corte: vai para a isoforma
        i = forma or self.representante.get(acc)
        return nn("prot", i) if i and self.iso.get(i, {}).get("ok") else None


def construir(ctx: Contexto) -> CadeiaMolecular:
    info("UniProt e Ensembl (transcritos, isoformas e cadeias)...")
    mol = CadeiaMolecular()
    accs = {p[1] for p in ctx.produtos if p[0] == "UniProt"}
    nomes, cadeias, ensg = _ler_uniprot(ctx, mol, accs)
    info_tx = _ler_transcritos(ctx, ensg)

    usados = {t for t, v in info_tx.items() if v[0] in ctx.recorte}
    usados |= _validar_isoformas(ctx, mol, info_tx)
    _escolher_representantes(ctx, mol)
    usados |= _transcritos_rnacentral(ctx, mol, info_tx)

    _emitir(ctx, mol, info_tx, usados, nomes, cadeias)
    c = ctx.n
    c["proteinas_acessos"] = len(accs)
    c["proteinas_com_varias_isoformas"] = sum(
        1 for a in accs if sum(1 for v in mol.iso.values() if v["acc"] == a and v.get("ok")) > 1)
    c["genes_com_varios_transcritos"] = sum(
        1 for h in ctx.recorte if sum(1 for t in usados if info_tx[t][0] == h) > 1)
    return mol


# --------------------------------------------------------------------------
# Leitura
# --------------------------------------------------------------------------
def _ler_uniprot(ctx: Contexto, mol: CadeiaMolecular, accs: set[str]):
    """-> (acesso -> nome da proteína, cadeias com corte, genes Ensembl citados).
    Preenche mol.iso, mol.canonica e mol.cadeias_inteiras."""
    up = apis.proteinas_uniprot(accs, log=info, offline=ctx.offline)
    nomes: dict[str, str] = {}
    cadeias: dict[str, dict] = {}
    ensg: set[str] = set()
    for acc in sorted(accs):
        d = up.get(acc) or {}
        if not d:
            ctx.log.descarta("UniProt", acc, "acesso obsoleto ou desconhecido no UniProt")
            continue
        nomes[acc] = d.get("nome") or acc
        isos = [i for i in d["isoformas"] if i["id"].startswith(acc + "-")]
        can = next((i["id"] for i in isos if i["canonica"]), isos[0]["id"]) if isos else acc
        mol.canonica[acc] = can
        for i in ([i["id"] for i in isos] or [acc]):
            mol.iso[i] = {"acc": acc, "canonica": i == can, "tx": set()}
        for x in d["ensembl"]:
            i = x["isoforma"] or can
            if i in mol.iso and x["transcrito"]:
                mol.iso[i]["tx"].add((x["transcrito"], x["gene"]))
                ensg.add(x["gene"])
        for cd in d["cadeias"]:
            if cd["inicio"] is None or cd["fim"] is None:
                ctx.log.descarta("UniProt", f"{acc}-{cd['id']}", "cadeia com posição incerta")
                continue
            if cd["inicio"] == 1 and cd["fim"] == d["tamanho"]:
                ctx.n["cadeias_iguais_a_isoforma"] += 1       # sem corte: é a própria isoforma
                mol.cadeias_inteiras[f"{acc}-{cd['id']}"] = acc
                continue
            cadeias[f"{acc}-{cd['id']}"] = {"acc": acc, "nome": cd["nome"] or cd["id"], "tipo": cd["tipo"]}
    # genes do recorte e dos RNAs: todos os seus transcritos entram
    ens_por_hgnc = {h: e for e, h in ctx.hgnc.por_ensembl.items()}
    rnas = {h for p, hs in ctx.produtos.items() if p[0] == "RNAcentral" for h in hs}
    for h in ctx.recorte | rnas:
        if h in ens_por_hgnc:
            ensg.add(ens_por_hgnc[h])
    return nomes, cadeias, ensg


def _ler_transcritos(ctx: Contexto, ensg: set[str]) -> dict[str, tuple[str, str, bool]]:
    """ENST -> (hgncId, biotipo, canônico), para os genes pedidos."""
    tx = apis.transcritos_ensembl(ensg, log=info, offline=ctx.offline)
    info_tx: dict[str, tuple] = {}
    for e, d in sorted(tx.items()):
        h = ctx.hgnc.por_ensembl.get(e)
        if not d or not h:
            ctx.log.descarta("Ensembl", e, "gene sem transcritos no Ensembl ou sem hgncId")
            continue
        for t in d["transcritos"]:
            info_tx[t["id"]] = (h, t["biotipo"], t["canonico"])
    return info_tx


# --------------------------------------------------------------------------
# Resolução
# --------------------------------------------------------------------------
def _validar_isoformas(ctx: Contexto, mol: CadeiaMolecular, info_tx: dict) -> set[str]:
    """Marca em cada isoforma os transcritos que existem no Ensembl atual (v["ok"]);
    devolve esses transcritos."""
    usados: set[str] = set()
    for i, v in mol.iso.items():
        v["ok"] = sorted(t for t, _ in v["tx"] if t in info_tx)
        for t, _ in sorted(v["tx"]):     # sorted: ordem do log estável entre execuções
            if t not in info_tx:
                ctx.log.descarta("UniProt", f"{i} {t}", "transcrito ausente do Ensembl atual")
        if v["ok"]:
            usados |= set(v["ok"])
        elif v["canonica"] or v["tx"]:
            ctx.log.descarta("UniProt", i, "isoforma sem transcrito no Ensembl (fora)")
    return usados


def _escolher_representantes(ctx: Contexto, mol: CadeiaMolecular):
    """Anotação sem forma (coluna 17 vazia) -> isoforma canônica; se o UniProt não liga
    a canônica a nenhum transcrito, a 1ª isoforma que tem transcrito (3.4c, M8)."""
    for acc, can in mol.canonica.items():
        if mol.iso[can]["ok"]:
            mol.representante[acc] = can
        else:
            outras = sorted(i for i, v in mol.iso.items() if v["acc"] == acc and v["ok"])
            if outras:
                mol.representante[acc] = outras[0]
                ctx.n["acessos_canonica_sem_transcrito"] += 1


def _transcritos_rnacentral(ctx: Contexto, mol: CadeiaMolecular, info_tx: dict) -> set[str]:
    """RNAcentral -> transcrito canônico do gene, se houver um só (3.4c)."""
    usados: set[str] = set()
    for p, hs in ctx.produtos.items():
        if p[0] != "RNAcentral":
            continue
        cands = sorted(t for t, v in info_tx.items() if v[0] in hs and v[2])
        if len(cands) == 1:
            mol.rna_tx[p[1]] = cands[0]
            usados.add(cands[0])
        else:
            ctx.log.descarta("RNAcentral", p[1], "sem transcrito canônico único", str(len(cands)))
    return usados


# --------------------------------------------------------------------------
# Emissão
# --------------------------------------------------------------------------
def _emitir(ctx: Contexto, mol: CadeiaMolecular, info_tx: dict, usados: set[str],
            nomes: dict[str, str], cadeias: dict[str, dict]):
    """Transcritos, isoformas e cadeias; guarda o rótulo de cada nó em mol.rotulos."""
    g, c, hgnc = ctx.g, ctx.n, ctx.hgnc

    def simbolos(hs):
        return "/".join(sorted(hgnc.simbolo[h] for h in hs))

    # transcritos
    urs_por_tx = {t: u for u, t in mol.rna_tx.items()}
    for t in sorted(usados):
        h, bio, can = info_tx[t]
        no = nn("tx", t)
        grupo = grupo_qc2("prod", h in ctx.qc2)
        rot = f"{t} ({hgnc.simbolo[h]}, {bio})"
        mol.rotulos[no.value] = rot
        g.individuo(no, "Transcript", rot, grupo)
        g.add(no, lh("Transcript.ensemblId"), lit(t), grupo)
        g.add(no, lh("Transcript.biotype"), lit(bio), grupo)
        g.add(no, lh("Transcript.isCanonical"), booleano(can), grupo)
        if t in urs_por_tx:
            g.add(no, lh("Transcript.rnacentralId"), lit(urs_por_tx[t]), grupo)
        g.add(no, lh("Transcript.transcribedFrom"), ctx.gene(h), grupo)
        c["transcritos"] += 1
        c[f"transcritos_{'codificantes' if bio == 'protein_coding' else 'outros'}"] += 1

    # isoformas
    genes_iso: dict[str, set[str]] = {}
    for i, v in sorted(mol.iso.items()):
        if not v["ok"]:
            continue
        hs = {info_tx[t][0] for t in v["ok"]}
        genes_iso[i] = hs
        no = nn("prot", i)
        grupo = grupo_qc2("prod", hs & ctx.qc2)
        rot = f"{i} {nomes[v['acc']]} ({simbolos(hs)})"
        mol.rotulos[no.value] = rot
        g.individuo(no, "ProteinIsoform", rot, grupo)
        g.add(no, lh("Protein.uniprotId"), lit(i), grupo)
        g.add(no, lh("ProteinIsoform.isCanonical"), booleano(v["canonica"]), grupo)
        for t in v["ok"]:
            g.add(no, lh("ProteinIsoform.translatedFrom"), nn("tx", t), grupo)
        c["isoformas"] += 1
        if not v["canonica"]:
            c["isoformas_nao_canonicas"] += 1
        if len(hs) > 1:
            c["isoformas_varios_genes"] += 1

    # cadeias e peptídeos (só de acessos cuja canônica entrou)
    for k, v in sorted(cadeias.items()):
        can = mol.canonica[v["acc"]]
        if not mol.iso.get(can, {}).get("ok"):
            continue
        mol.cadeias[k] = v
        hs = genes_iso[can]
        no = nn("prot", k)
        grupo = grupo_qc2("prod", hs & ctx.qc2)
        rot = f"{v['nome']} ({k}, {simbolos(hs)})"
        mol.rotulos[no.value] = rot
        g.individuo(no, "ProteinChain", rot, grupo)
        g.add(no, lh("Protein.uniprotId"), lit(k), grupo)
        g.add(no, lh("ProteinChain.name"), lit(v["nome"]), grupo)
        g.add(no, lh("ProteinChain.cleavedFrom"), nn("prot", can), grupo)
        c["cadeias"] += 1
