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
min/maxQualified, someValuesFrom), conta os valores de cada indivíduo da classe (inclusive os das
subpropriedades: aboutGene etc. especializam AgeingEvidence.concerns). Pula as restrições
sobre classes sem instâncias por desenho: os eventos (Transcription, Translation...),
que o modelo descreve mas as bases não registram (PROBLEMAS_JUNCAO.md, M8), e Person,
Cell, Disease, Organism e AnatomicalStructure, que existem no domínio mas nenhuma base lista (SEM_INSTANCIAS). Confere também o
domínio e a imagem (range) de cada propriedade usada.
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
# AnatomicalStructure): ver validar()
SEM_INSTANCIAS = ("Person", "Cell", "Disease", "Organism", "AnatomicalStructure")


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
        SELECT ?c ?p ?card ?min ?max ?qcard ?some WHERE {
          ?c rdfs:subClassOf ?r . ?r a owl:Restriction ; owl:onProperty ?p .
          FILTER(STRSTARTS(STR(?c), STR(lh:)))
          OPTIONAL { ?r owl:cardinality ?card }
          OPTIONAL { ?r owl:minCardinality|owl:minQualifiedCardinality ?min }
          OPTIONAL { ?r owl:maxCardinality|owl:maxQualifiedCardinality ?max }
          OPTIONAL { ?r owl:qualifiedCardinality ?qcard }
          OPTIONAL { ?r owl:someValuesFrom ?some }
        }"""))
    sem_limite = [r for r in restricoes if not any(r[k] for k in ("card", "min", "max", "qcard", "some"))]
    for r in sem_limite:     # tipo de restrição que a validação não sabe ler: avisa, não engole
        erros += 1
        print(f"  ERRO restrição não reconhecida: {valor(r['c'])} {valor(r['p'])}")
    # Classes sem instâncias por desenho, cujas restrições o mundo fechado não pode checar:
    #   - eventos (gufo:Event) sem instâncias (M8): as bases registram o resultado do
    #     processo (transcribedFrom...), não o processo. Study também é evento, mas é
    #     instanciado, por isso a lista sai dos dados e não só do modelo;
    #   - SEM_INSTANCIAS: endurants que existem no domínio mas que nenhuma base lista
    #     (regra "a ontologia descreve o domínio", longevidade-humana.tonto).
    # Uma classe da lista que ganhar instâncias volta a ser checada.
    pre_gufo = pre + "PREFIX gufo: <http://purl.org/nemo/gufo#>\n"
    eventos = {x["c"] for x in s.query(pre_gufo + """
        SELECT ?c WHERE { ?c rdfs:subClassOf+ gufo:Event
                          FILTER NOT EXISTS { ?x a/rdfs:subClassOf* ?c } }""")}
    vazias = {ox.NamedNode(LH + c) for c in SEM_INSTANCIAS
              if not bool(s.query(f"ASK {{ ?x a/<{RDFS}subClassOf>* <{LH}{c}> }}"))}
    nao_instanciadas = eventos | vazias
    para_vazia = {x["p"] for x in s.query(pre + "SELECT ?p ?r WHERE { ?p rdfs:range ?r }") if x["r"] in nao_instanciadas}
    pulei = [r for r in restricoes if r["c"] in nao_instanciadas or r["p"] in para_vazia]
    restricoes = [r for r in restricoes if r not in pulei and r not in sem_limite]
    print(f"\nValidação: {len(restricoes)} restrições de cardinalidade "
          f"({len(pulei)} sobre classes sem instâncias por desenho, puladas: "
          f"{', '.join(sorted(valor(e) for e in nao_instanciadas))})")
    # propriedade inversa (nó anônimo owl:inverseOf P): a restrição conta os ?o com ?o P ?x
    # (ex.: todo Study é descrito por >= 1 Publication: inverso de Publication.describes)
    inversa = {x["b"]: x["q"] for x in s.query(pre + "SELECT ?b ?q WHERE { ?b owl:inverseOf ?q FILTER(isBlank(?b)) }")}
    for r in restricoes:
        c, p = r["c"], r["p"]
        if p in inversa:
            padrao = f"?o ?sp ?x . ?sp <{RDFS}subPropertyOf>* {inversa[p]}"
        else:
            padrao = f"?x ?sp ?o . ?sp <{RDFS}subPropertyOf>* {p}"
        n = r["card"] or r["qcard"]
        lo = int(n.value) if n else (int(r["min"].value) if r["min"] else (1 if r["some"] else 0))
        hi = int(n.value) if n else (int(r["max"].value) if r["max"] else None)
        cond = [f"?n < {lo}"] + ([f"?n > {hi}"] if hi is not None else [])
        membro = f"?x a/<{RDFS}subClassOf>* {c}"     # instâncias da classe e das subclasses
        # valores da propriedade e das subpropriedades (ex.: aboutGene especializa
        # AgeingEvidence.concerns, que não é gravada: vem por inferência)
        q = f"""SELECT ?x ?n WHERE {{
                  {{ SELECT ?x (COUNT(?o) AS ?n) WHERE {{ {{ SELECT DISTINCT ?x WHERE {{ {membro} }} }}
                                                       OPTIONAL {{ {padrao} }} }} GROUP BY ?x }}
                  FILTER({' || '.join(cond)}) }} LIMIT 5"""
        ruins = list(s.query(q))
        total = next(iter(s.query(f"SELECT (COUNT(DISTINCT ?x) AS ?n) WHERE {{ {membro} }}")))["n"].value
        if ruins:
            erros += 1
            ex = ", ".join(f"{valor(x['x'])} ({x['n'].value})" for x in ruins)
            nome_p = f"inverso de {valor(inversa[p])}" if p in inversa else valor(p)
            print(f"  ERRO {valor(c)} {nome_p} [{lo}..{hi if hi is not None else '*'}]: {ex}")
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
    # disjunção dos gensets (Gene/Variant, Dataset/Ontology)
    q = pre + """PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
        SELECT ?x ?a ?b WHERE {
          { ?a owl:disjointWith ?b } UNION
          { ?d a owl:AllDisjointClasses ; owl:members ?l .
            ?l rdf:rest*/rdf:first ?a . ?l rdf:rest*/rdf:first ?b . FILTER(?a != ?b) }
          ?x a ?a , ?b } LIMIT 3"""
    for x in s.query(q):
        erros += 1
        print(f"  ERRO disjunção: {valor(x['x'])} é {valor(x['a'])} e {valor(x['b'])}")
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
