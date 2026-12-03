#!/usr/bin/env python3
"""Roda as consultas SPARQL de consultas/ e valida as instâncias contra o modelo.

Uso:
    .venv/bin/python scripts/consultar.py                 # valida e roda todas as consultas
    .venv/bin/python scripts/consultar.py qc2 qc5         # só as consultas que começam assim
    .venv/bin/python scripts/consultar.py --sem-validar
    .venv/bin/python scripts/consultar.py --amostra       # usa a amostra em vez do arquivo completo

Carrega o modelo (ontologia-tonto/generated/longevidadehumana.ttl) e as instâncias
(instancias/*.ttl) num banco em memória (Oxigraph). Os resultados vão para
consultas/resultados/<consulta>.tsv.

Validação (mundo fechado, que o raciocinador OWL não faz): para cada restrição de
cardinalidade do modelo exportado (owl:cardinality, min, max, qualified e
min/maxQualified, someValuesFrom, também sobre a inversa), conta os valores de cada
indivíduo da classe (inclusive os das subpropriedades: aboutGene etc. especializam
AgeingEvidence.concerns). Pula as restrições sobre classes sem instâncias por desenho: os
eventos (Transcription, Translation...), que o modelo descreve mas as bases não registram
(PROBLEMAS_JUNCAO.md, M8), e Person, Cell, Disease, Organism, AnatomicalStructure e as moléculas (RNAMolecule,
ProteinMolecule...), que existem no domínio mas nenhuma base lista (SEM_INSTANCIAS). Confere também o
domínio e a imagem (range) de cada propriedade usada, as disjunções (também as herdadas),
os gensets completos, as restrições "só com" (allValuesFrom) e se todo indivíduo tem um tipo sortal (category não se instancia
direto). Regras de domínio fora do modelo: identificadores externos únicos e hierarquia
de processos sem ciclo.
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

import pyoxigraph as ox

RAIZ = Path(__file__).resolve().parent.parent
MODELO = RAIZ / "ontologia-tonto" / "generated" / "longevidadehumana.ttl"
INSTANCIAS = RAIZ / "instancias"
CONSULTAS = RAIZ / "consultas"
RESULTADOS = CONSULTAS / "resultados"

OWL = "http://www.w3.org/2002/07/owl#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
XSD = "http://www.w3.org/2001/XMLSchema#"
LH = "https://remelards.github.io/ontologia-longevidade/longevidadehumana#"
# Endurants que o modelo declara sem instâncias (Person, Cell, Disease, Organism,
# AnatomicalStructure e as moléculas do pacote molecular): ver validar()
SEM_INSTANCIAS = ("Person", "Cell", "Disease", "Organism", "AnatomicalStructure",
                  "PrimaryTranscript", "RNAMolecule", "ProteinMolecule", "TranslatedProtein",
                  "CleavedProtein")
# identificadores externos: um valor, um indivíduo (regra de domínio, fora do modelo)
IDENTIFICADORES = ["HumanGene.hgncId", "ModelOrganismGene.sourceId", "Variant.rsId",
                   "Transcript.ensemblId", "Protein.uniprotId", "BiologicalProcess.goId",
                   "CellType.clId", "Tissue.uberonId", "Taxon.taxonId", "Pathway.reactomeId",
                   "Publication.pubmedId"]


def carregar(amostra: bool) -> ox.Store:
    s = ox.Store()
    arq = INSTANCIAS / ("longevidadehumana-amostra.ttl" if amostra else "longevidadehumana-instancias.ttl")
    if not arq.exists():
        sys.exit(f"falta {arq}: rode scripts/instanciar.py")
    t = time.time()
    for p in (MODELO, arq):
        s.bulk_load(path=str(p), format=ox.RdfFormat.TURTLE)
    print(f"carregado {arq.name}: {len(s):,} triplas em {time.time() - t:.0f}s".replace(",", "."))
    return s


def valor(termo) -> str:
    if termo is None:
        return ""
    if isinstance(termo, ox.NamedNode):
        v = termo.value
        for pre, curto in ((LH, "lh:"), ("https://remelards.github.io/ontologia-longevidade/instancias/", "")):
            if v.startswith(pre):
                return curto + v[len(pre):]
        return v
    return termo.value


def validar(s: ox.Store) -> int:
    pre = f"PREFIX owl: <{OWL}> PREFIX rdfs: <{RDFS}> PREFIX lh: <{LH}>\n"
    erros = 0
    restricoes = list(s.query(pre + """
        SELECT ?c ?p ?inv ?card ?min ?max ?qcard ?qmin ?qmax ?oc ?some ?todos WHERE {
          ?c rdfs:subClassOf ?r . ?r a owl:Restriction ; owl:onProperty ?p .
          FILTER(STRSTARTS(STR(?c), STR(lh:)))
          OPTIONAL { ?p owl:inverseOf ?inv }                 # restrição sobre a inversa
          OPTIONAL { ?r owl:cardinality ?card }
          OPTIONAL { ?r owl:minCardinality ?min }
          OPTIONAL { ?r owl:maxCardinality ?max }
          OPTIONAL { ?r owl:qualifiedCardinality ?qcard }
          OPTIONAL { ?r owl:minQualifiedCardinality ?qmin }
          OPTIONAL { ?r owl:maxQualifiedCardinality ?qmax }
          OPTIONAL { ?r owl:onClass ?oc }
          OPTIONAL { ?r owl:someValuesFrom ?some }
          OPTIONAL { ?r owl:allValuesFrom ?todos }            # "só com": conferida à parte
        }"""))
    sem_limite = [r for r in restricoes
                  if not any(r[k] for k in ("card", "min", "max", "qcard", "qmin", "qmax", "some", "todos"))]
    for r in sem_limite:     # tipo de restrição que a validação não sabe ler: avisa, não engole
        erros += 1
        print(f"  ERRO restrição não reconhecida: {valor(r['c'])} {valor(r['p'])}")
    # Classes sem instâncias por desenho, cujas restrições o mundo fechado não pode checar:
    #   - eventos (gufo:Event) sem instâncias (M8): as bases registram o resultado do
    #     processo (transcribedFrom...), não o processo. Study também é evento, mas é
    #     instanciado, por isso a lista sai dos dados e não só do modelo;
    #   - SEM_INSTANCIAS: endurants que existem no domínio mas que nenhuma base lista
    #     (regra "a ontologia descreve o domínio", longevidade-humana.tonto).
    # Pula a restrição SOBRE elas, a feita por uma propriedade cuja imagem é uma delas e
    # a qualificada cujo alvo (onClass, someValuesFrom) é uma delas. A lista é explícita
    # (não "toda classe vazia") para que uma classe esvaziada por erro no ETL seja acusada.
    # Uma classe da lista que ganhar instâncias volta a ser checada.
    pre_gufo = pre + "PREFIX gufo: <http://purl.org/nemo/gufo#>\n"
    eventos = {x["c"] for x in s.query(pre_gufo + """
        SELECT ?c WHERE { ?c rdfs:subClassOf+ gufo:Event
                          FILTER NOT EXISTS { ?x a/rdfs:subClassOf* ?c } }""")}
    vazias = {ox.NamedNode(LH + c) for c in SEM_INSTANCIAS
              if not bool(s.query(f"ASK {{ ?x a/<{RDFS}subClassOf>* <{LH}{c}> }}"))}
    nao_instanciadas = eventos | vazias
    para_vazia = {x["p"] for x in s.query(pre + "SELECT ?p ?r WHERE { ?p rdfs:range ?r }")
                  if x["r"] in nao_instanciadas}
    def alvo(r):
        return r["oc"] or (r["some"] if isinstance(r["some"], ox.NamedNode) else None)
    pulei = [r for r in restricoes if r["c"] in nao_instanciadas or r["p"] in para_vazia
             or r["inv"] in para_vazia or alvo(r) in nao_instanciadas]
    so_com = [r for r in restricoes if r["todos"] and not any(
        r[k] for k in ("card", "min", "max", "qcard", "qmin", "qmax", "some"))]
    restricoes = [r for r in restricoes if r not in pulei and r not in sem_limite and r not in so_com]
    print(f"\nValidação: {len(restricoes)} restrições de cardinalidade "
          f"({len(pulei)} sobre classes sem instâncias por desenho, puladas: "
          f"{', '.join(sorted(valor(e) for e in nao_instanciadas))})")
    for r in restricoes:
        c, p = r["c"], r["p"]
        n = r["card"] or r["qcard"]
        piso = r["min"] or r["qmin"]
        teto = r["max"] or r["qmax"]
        lo = int(n.value) if n else (int(piso.value) if piso else (1 if r["some"] else 0))
        hi = int(n.value) if n else (int(teto.value) if teto else None)
        cond = [f"?n < {lo}"] + ([f"?n > {hi}"] if hi is not None else [])
        membro = f"?x a/<{RDFS}subClassOf>* {c}"     # instâncias da classe e das subclasses
        # valores da propriedade e das subpropriedades (ex.: aboutGene especializa
        # AgeingEvidence.concerns, que não é gravada: vem por inferência). Na inversa, o
        # indivíduo é o objeto. Na qualificada (onClass, someValuesFrom), só contam os
        # valores daquela classe.
        prop = r["inv"] or p
        par = f"?o ?sp ?x" if r["inv"] else f"?x ?sp ?o"
        classe = alvo(r)
        filtro = f" . ?o a/<{RDFS}subClassOf>* {classe}" if classe is not None else ""
        q = f"""SELECT ?x ?n WHERE {{
                  {{ SELECT ?x (COUNT(DISTINCT ?o) AS ?n) WHERE {{ {{ SELECT DISTINCT ?x WHERE {{ {membro} }} }}
                       OPTIONAL {{ {par} . ?sp <{RDFS}subPropertyOf>* {prop}{filtro} }} }} GROUP BY ?x }}
                  FILTER({' || '.join(cond)}) }} LIMIT 5"""
        ruins = list(s.query(q))
        total = next(iter(s.query(f"SELECT (COUNT(DISTINCT ?x) AS ?n) WHERE {{ {membro} }}")))["n"].value
        nome = ("inversa de " + valor(r["inv"])) if r["inv"] else valor(p)
        if ruins:
            erros += 1
            ex = ", ".join(f"{valor(x['x'])} ({x['n'].value})" for x in ruins)
            print(f"  ERRO {valor(c)} {nome} [{lo}..{hi if hi is not None else '*'}]: {ex}")
        elif int(total) == 0:
            print(f"  aviso: nenhuma instância de {valor(c)}")
    # domínio e imagem
    props = list(s.query(pre + """
        SELECT ?p ?d ?r ?tipo WHERE {
          ?p a ?tipo ; rdfs:domain ?d ; rdfs:range ?r .
          FILTER(?tipo IN (owl:ObjectProperty, owl:DatatypeProperty))
          FILTER(STRSTARTS(STR(?p), STR(lh:)))
        }"""))
    print(f"Validação: domínio e imagem de {len(props)} propriedades")
    for r in props:
        p, d, rg = r["p"], r["d"], r["r"]
        q = f"""SELECT ?x WHERE {{ ?x {p} ?o . FILTER NOT EXISTS {{ ?x a/rdfs:subClassOf* {d} }} }} LIMIT 3"""
        ruins = list(s.query(pre + q))
        if ruins:
            erros += 1
            print(f"  ERRO domínio {valor(p)}: {', '.join(valor(x['x']) for x in ruins)}")
        if r["tipo"].value == OWL + "ObjectProperty":
            q = f"""SELECT ?o WHERE {{ ?x {p} ?o . FILTER NOT EXISTS {{ ?o a/rdfs:subClassOf* {rg} }} }} LIMIT 3"""
        else:
            q = f"""SELECT ?o WHERE {{ ?x {p} ?o . FILTER(!isLiteral(?o) || DATATYPE(?o) != {rg}) }} LIMIT 3"""
        ruins = list(s.query(pre + q))
        if ruins:
            erros += 1
            print(f"  ERRO imagem {valor(p)}: {', '.join(valor(x['o']) for x in ruins)}")
    # disjunção dos gensets (Gene/Variant, Dataset/Ontology), também a herdada: Missense é
    # CodingVariant, que é disjunta de SpliceVariant. As instâncias de cada classe (com as
    # subclasses) são calculadas uma vez e cruzadas em Python (a consulta única com
    # a/rdfs:subClassOf* nos dois lados não termina no grafo inteiro).
    q = pre + """PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
        SELECT DISTINCT ?a ?b WHERE {
          { ?a owl:disjointWith ?b } UNION
          { ?d a owl:AllDisjointClasses ; owl:members ?l .
            ?l rdf:rest*/rdf:first ?a . ?l rdf:rest*/rdf:first ?b . FILTER(?a != ?b) } }"""
    pares = {tuple(sorted((x["a"].value, x["b"].value))) for x in s.query(q)}
    membros = {}
    def de(c):
        if c not in membros:
            membros[c] = {x["x"].value for x in s.query(
                f"SELECT DISTINCT ?x WHERE {{ ?x a/<{RDFS}subClassOf>* <{c}> }}")}
        return membros[c]
    for a, b in sorted(pares):
        comuns = de(a) & de(b)
        if comuns:
            erros += 1
            ex = ", ".join(valor(ox.NamedNode(x)) for x in sorted(comuns)[:3])
            print(f"  ERRO disjunção: {ex} é {valor(ox.NamedNode(a))} e {valor(ox.NamedNode(b))}")
    # genset completo (owl:equivalentClass + owl:unionOf): toda instância do geral é de um
    # dos específicos. O raciocinador não acusa (mundo aberto: supõe um subtipo desconhecido).
    uniao = {}
    for x in s.query(pre + """PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
        SELECT ?c ?m WHERE { ?c owl:equivalentClass ?u . ?u owl:unionOf ?l . ?l rdf:rest*/rdf:first ?m }"""):
        uniao.setdefault(x["c"].value, []).append(x["m"].value)
    for c, ms in sorted(uniao.items()):
        sem = de(c) - set().union(*(de(m) for m in ms))
        if sem:
            erros += 1
            ex = ", ".join(valor(ox.NamedNode(x)) for x in sorted(sem)[:3])
            print(f"  ERRO genset completo: {ex} é {valor(ox.NamedNode(c))} sem nenhum subtipo")
    # "só com" (owl:allValuesFrom, vem de uma ponta redefinida no Tonto): todo valor da
    # propriedade (e das subpropriedades) é da classe. Ex.: HumanVariant usa
    # Variant.locatedIn só com HumanGene.
    for x in s.query(pre + """SELECT ?c ?p ?todos WHERE {
            ?c rdfs:subClassOf ?r . ?r owl:onProperty ?p ; owl:allValuesFrom ?todos .
            FILTER(isIRI(?p) && STRSTARTS(STR(?c), STR(lh:))) }"""):
        c, p, todos = x["c"], x["p"], x["todos"]
        q = f"""SELECT ?x ?o WHERE {{ ?x a/<{RDFS}subClassOf>* {c} . ?x ?sp ?o .
                  ?sp <{RDFS}subPropertyOf>* {p} .
                  FILTER NOT EXISTS {{ ?o a/<{RDFS}subClassOf>* {todos} }} }} LIMIT 3"""
        ruins = list(s.query(q))
        if ruins:
            erros += 1
            ex = ", ".join(f"{valor(y['x'])} → {valor(y['o'])}" for y in ruins)
            print(f"  ERRO só com: {valor(c)} {valor(p)} só aceita {valor(todos)}: {ex}")
    # UFO: category não tem instância direta; todo indivíduo instancia um tipo sortal (kind e
    # seus subtipos, evento, type, enum). Acusa quem só tem tipos que são category.
    q = pre + """PREFIX gufo: <http://purl.org/nemo/gufo#>
        SELECT DISTINCT ?x ?c WHERE { ?x a ?c . ?c a gufo:Category .
          FILTER NOT EXISTS { ?x a ?d . FILTER(STRSTARTS(STR(?d), STR(lh:)))
                              FILTER NOT EXISTS { ?d a gufo:Category } } } LIMIT 3"""
    for x in s.query(q):
        erros += 1
        print(f"  ERRO sem kind: {valor(x['x'])} só é {valor(x['c'])} (category não se instancia direto)")
    # Regras de domínio que o modelo não expressa (o Tonto não marca atributo como
    # identificador nem proíbe ciclos): identificador externo único por indivíduo...
    for prop in IDENTIFICADORES:
        for x in s.query(pre + f"""SELECT ?v (COUNT(DISTINCT ?x) AS ?k) WHERE {{ ?x lh:{prop} ?v }}
                                    GROUP BY ?v HAVING (COUNT(DISTINCT ?x) > 1) LIMIT 3"""):
            erros += 1
            print(f"  ERRO identificador repetido: lh:{prop} = {x['v'].value} em {x['k'].value} indivíduos")
    # ... e hierarquia de processos (GO) sem ciclo.
    for x in s.query(pre + "SELECT DISTINCT ?p WHERE { ?p lh:BiologicalProcess.subprocessOf+ ?p } LIMIT 3"):
        erros += 1
        print(f"  ERRO ciclo: {valor(x['p'])} é subprocesso de si mesmo")
    print("Validação: " + ("sem erros" if erros == 0 else f"{erros} problemas"))
    return erros


def rodar(s: ox.Store, filtros: list[str], linhas: int):
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    for arq in sorted(CONSULTAS.glob("*.rq")):
        if filtros and not any(arq.stem.startswith(f) for f in filtros):
            continue
        t = time.time()
        res = s.query(arq.read_text(encoding="utf-8"))
        vars_ = [v.value for v in res.variables]
        dados = [[valor(sol[v]) for v in vars_] for sol in res]
        with open(RESULTADOS / f"{arq.stem}.tsv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(vars_)
            w.writerows(dados)
        print(f"\n== {arq.stem}: {len(dados)} linhas ({time.time() - t:.1f}s)")
        print("   " + " | ".join(vars_))
        for d in dados[:linhas]:
            print("   " + " | ".join(x if len(x) < 60 else x[:57] + "..." for x in d))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("filtros", nargs="*", help="prefixos dos nomes das consultas (ex.: qc2)")
    ap.add_argument("--sem-validar", action="store_true")
    ap.add_argument("--amostra", action="store_true")
    ap.add_argument("--linhas", type=int, default=5, help="linhas mostradas de cada resultado")
    a = ap.parse_args()
    s = carregar(a.amostra)
    erros = 0 if a.sem_validar else validar(s)
    rodar(s, a.filtros, a.linhas)
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
