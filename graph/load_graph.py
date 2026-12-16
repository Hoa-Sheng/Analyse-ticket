"""Charge le référentiel dans Neo4j, puis vérifie les comptages de l'ontologie.

Usage : python graph/load_graph.py
Prérequis :
- data/extracted/referentiel.json, produit par python ingestion/import_sources.py ;
- le pilote Python : pip install -r requirements.txt ;
- une base Neo4j joignable, décrite par NEO4J_URI, NEO4J_USER et NEO4J_PASSWORD
  (variables d'environnement, ou fichier .env à la racine : voir .env.example).

Le chargement est rejouable : il remplace le référentiel déjà présent sans créer de doublon.
Il ne touche qu'aux types de nœuds et de relations du référentiel.
"""
import os
import sys
from pathlib import Path

import referentiel as ref

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = Path(__file__).resolve().parent / "schema.cypher"


def read_env() -> dict[str, str]:
    """Variables NEO4J_* : environnement d'abord, puis fichier .env (jamais versionné)."""
    values = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.partition("=")
            if sep and not line.lstrip().startswith("#"):
                values[name.strip()] = value.strip().strip('"').strip("'")
    values |= {k: v for k, v in os.environ.items() if k.startswith("NEO4J_")}
    missing = [k for k in ("NEO4J_URI", "NEO4J_PASSWORD") if not values.get(k)]
    if missing:
        raise SystemExit(f"Variables manquantes : {', '.join(missing)} (voir .env.example)")
    return values


def apply_schema(session) -> None:
    for statement in SCHEMA.read_text(encoding="utf-8").split(";"):
        lines = [l for l in statement.splitlines() if l.strip() and not l.strip().startswith("//")]
        if lines:
            session.run("\n".join(lines))


def write_graph(tx, graph: ref.Graph) -> None:
    # Les noms de types viennent des constantes de referentiel.py, jamais des données.
    rel_types = "|".join(ref.EXPECTED_EDGES)
    tx.run(f"MATCH ()-[r:{rel_types}]->() DELETE r")
    for label, rows in graph.nodes.items():
        key = ref.KEYS[label]
        keys = [row[key] for row in rows]
        tx.run(f"MATCH (n:{label}) WHERE NOT n.{key} IN $keys DETACH DELETE n", keys=keys)
        tx.run(f"UNWIND $rows AS row MERGE (n:{label} {{{key}: row.{key}}}) SET n = row", rows=rows)
    for kind in ref.EXPECTED_EDGES:
        groups: dict[tuple[str, str], list[dict]] = {}
        for e in graph.edges:
            if e.type == kind:
                groups.setdefault((e.start[0], e.end[0]), []).append(
                    {"start": e.start[1], "end": e.end[1], "props": e.props})
        for (start_label, end_label), rows in groups.items():
            tx.run(
                f"UNWIND $rows AS row "
                f"MATCH (a:{start_label} {{{ref.KEYS[start_label]}: row.start}}) "
                f"MATCH (b:{end_label} {{{ref.KEYS[end_label]}: row.end}}) "
                f"CREATE (a)-[r:{kind}]->(b) SET r = row.props",
                rows=rows)


def count_in_database(session) -> tuple[dict[str, int], dict[str, int]]:
    nodes = {label: session.run(f"MATCH (n:{label}) RETURN count(n) AS c").single()["c"]
             for label in ref.EXPECTED_NODES}
    edges = {kind: session.run(f"MATCH ()-[r:{kind}]->() RETURN count(r) AS c").single()["c"]
             for kind in ref.EXPECTED_EDGES}
    return nodes, edges


def main() -> int:
    sys.stdout.reconfigure(errors="replace")
    graph = ref.load()
    gaps = ref.check_counts(graph)
    if gaps:
        print("Le référentiel lu ne correspond pas à l'ontologie, rien n'est chargé :")
        print("\n".join(f"ÉCART {g}" for g in gaps))
        return 1

    from neo4j import GraphDatabase  # importé ici : le reste du module se teste sans le pilote

    env = read_env()
    with GraphDatabase.driver(env["NEO4J_URI"], auth=(env.get("NEO4J_USER", "neo4j"), env["NEO4J_PASSWORD"])) as driver:
        driver.verify_connectivity()
        with driver.session(database=env.get("NEO4J_DATABASE") or None) as session:
            apply_schema(session)
            session.execute_write(write_graph, graph)
            nodes, edges = count_in_database(session)

    errors = 0
    for name, found, expected in ([(k, nodes[k], v) for k, v in ref.EXPECTED_NODES.items()]
                                  + [(k, edges[k], v) for k, v in ref.EXPECTED_EDGES.items()]):
        errors += found != expected
        print(f"{'OK   ' if found == expected else 'ÉCART'} {name} : {found} en base, {expected} attendus")
    print(f"{sum(nodes.values())} nœuds et {sum(edges.values())} arêtes en base.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
