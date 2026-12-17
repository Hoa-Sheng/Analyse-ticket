"""Transforme le référentiel brut (data/extracted/referentiel.json) en nœuds et arêtes du graphe.

Modèle : graph/ontologie.md. Connaissance explicitée hors classeur : graph/explicitation.json.
Ce module ne dépend pas de Neo4j : il produit des listes que graph/load_graph.py charge.
Les valeurs du classeur sont converties (« 1 470,00 € » → 1470.0), jamais corrigées.
"""
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "extracted" / "referentiel.json"
EXPLICITATION = Path(__file__).resolve().parent / "explicitation.json"

# Propriété qui identifie chaque type de nœud (contraintes d'unicité de graph/schema.cypher).
KEYS = {
    "Produit": "ref", "Categorie": "nom", "Fournisseur": "nom", "AccordCadre": "accord_id",
    "Regle": "code", "Condition": "code", "SourceCatalogue": "texte", "SourceReglementaire": "texte",
}

# Comptages attendus : graph/ontologie.md §1.1 et §2.1.
EXPECTED_NODES = {
    "Produit": 14, "Categorie": 7, "Fournisseur": 6, "AccordCadre": 5,
    "Regle": 9, "Condition": 8, "SourceCatalogue": 10, "SourceReglementaire": 9,
}
EXPECTED_EDGES = {
    "APPARTIENT_A": 14, "FOURNI_PAR": 14, "A_NEGOCIE": 5, "DOCUMENTE_PAR": 14,
    "FONDEE_SUR": 9, "S_APPLIQUE_A": 41, "EXIGE": 15, "EVALUE_POUR": 12,
}

OPERATORS = {
    "<=": lambda a, b: a <= b, "<": lambda a, b: a < b,
    ">=": lambda a, b: a >= b, ">": lambda a, b: a > b,
}


@dataclass
class Edge:
    type: str
    start: tuple[str, str]   # (type de nœud, clé)
    end: tuple[str, str]
    props: dict = field(default_factory=dict)


@dataclass
class Graph:
    nodes: dict[str, list[dict]]   # type de nœud → liste des propriétés
    edges: list[Edge]

    def node_counts(self) -> dict[str, int]:
        return {label: len(rows) for label, rows in self.nodes.items()}

    def edge_counts(self) -> dict[str, int]:
        counts = dict.fromkeys(EXPECTED_EDGES, 0)
        for edge in self.edges:
            counts[edge.type] = counts.get(edge.type, 0) + 1
        return counts


# ---------- Conversion des valeurs du classeur ----------

def number(text: str | int | float | None) -> float | None:
    """« 1 470,00 € », « 2,5 h », « 5,5% », « 1,30 », « 1.30 » → nombre. Vide → None."""
    if text is None or isinstance(text, (int, float)):
        return text
    cleaned = re.sub(r"[^\d,.\-]", "", str(text)).replace(",", ".")
    return float(cleaned) if cleaned else None


def dimensions(text: str) -> tuple[float, float]:
    """« 115 x 100 cm » → (115, 100), dans l'ordre du classeur (largeur, hauteur : voir Q14)."""
    match = re.fullmatch(r"\s*([\d.,]+)\s*x\s*([\d.,]+)\s*cm\s*", text)
    if not match:
        raise ValueError(f"Dimensions illisibles : « {text} »")
    return number(match[1]), number(match[2])


def threshold(text: str) -> tuple[str, str, float] | None:
    """« <= 1.30 W/m²K », « Ud <= 1.40 W/m²K », « Delta R > 0.22 m²K/W » → (métrique, opérateur, seuil)."""
    match = re.search(r"(<=|>=|<|>)\s*([\d.,]+)", text or "")
    if not match:
        return None   # « Non requis », « Non applicable », « N/A »
    metric = "DeltaR" if "Delta R" in text else "Ud" if "Ud" in text else "Uw"
    return metric, match[1], number(match[2])


def sw_threshold(text: str) -> tuple[str, float] | None:
    """Critère Sw écrit dans le texte de la condition : « Sw >= 0.3 » → (« >= », 0.3)."""
    match = re.search(r"Sw\s*(<=|>=|<|>)\s*([\d.,]+)", text or "")
    return (match[1], number(match[2])) if match else None


def source(record: dict) -> dict:
    return {"feuille": record["_source"]["feuille"], "ligne": record["_source"]["ligne"]}


# ---------- Construction du graphe ----------

def build(raw: dict, explicitation: dict) -> Graph:
    data = raw["donnees"]
    mesures = explicitation["type_mesure_par_categorie"]
    rules_extra = explicitation["regles"]
    nodes = {label: [] for label in KEYS}
    edges: list[Edge] = []

    categories = sorted({p["Categorie"] for p in data["produits"]})
    unknown = set(categories) - mesures.keys()
    if unknown:
        raise ValueError(f"Catégories absentes de explicitation.json : {sorted(unknown)}")
    nodes["Categorie"] = [{"nom": c} for c in categories]

    suppliers = sorted({p["Fournisseur"] for p in data["produits"]} | {a["Fournisseur"] for a in data["accords"]})
    nodes["Fournisseur"] = [{"nom": s, "interne": s.startswith("Atelier Michel")} for s in suppliers]

    # Produits
    for p in data["produits"]:
        largeur, hauteur = dimensions(p["Dimensions_Standard"])
        type_mesure = mesures[p["Categorie"]]
        nodes["Produit"].append({
            "ref": p["Ref_Produit"], "designation": p["Designation"],
            "largeur_cm": largeur, "hauteur_cm": hauteur,
            "prix_achat_ht": number(p["Prix_Achat_HT"]), "coefficient_marge": number(p["Coefficient_Marge"]),
            "prix_vente_base_ht": number(p["Prix_Vente_Base_HT"]), "temps_pose_h": number(p["Temps_Pose_Heures"]),
            "taux_horaire_pose_ht": number(p["Taux_Horaire_Pose_HT"]),
            "mesure_thermique": number(p.get("Coef_Uw_Thermique")) if type_mesure else None,
            "type_mesure": type_mesure, "sw": None,
        } | source(p))
        ref = ("Produit", p["Ref_Produit"])
        edges.append(Edge("APPARTIENT_A", ref, ("Categorie", p["Categorie"])))
        edges.append(Edge("FOURNI_PAR", ref, ("Fournisseur", p["Fournisseur"])))
        edges.append(Edge("DOCUMENTE_PAR", ref, ("SourceCatalogue", p["Source_Catalogue"])))
    nodes["SourceCatalogue"] = [{"texte": t} for t in sorted({p["Source_Catalogue"] for p in data["produits"]})]

    # Accords-cadres
    for a in data["accords"]:
        accord_id = f"{a['Fournisseur']} + {a['Date_Fin_Accord']}"
        nodes["AccordCadre"].append({
            "accord_id": accord_id, "fournisseur": a["Fournisseur"],
            "remise_pct": number(a["Remise_Negociee_Pct"]), "date_fin": date.fromisoformat(a["Date_Fin_Accord"]),
            "actif": str(a["Accord_Actif"]).strip().lower() in ("oui", "true", "1"),
            "donnees_demo": "DÉMO" in str(a.get("Note", "")).upper(),
            "remise_incluse_prix_achat": None,
        } | source(a))
        edges.append(Edge("A_NEGOCIE", ("Fournisseur", a["Fournisseur"]), ("AccordCadre", accord_id)))

    # Conditions (toutes explicitées : le classeur ne les écrit qu'en texte)
    nodes["Condition"] = [dict(c) for c in explicitation["conditions"]]
    condition_codes = {c["code"] for c in nodes["Condition"]}

    # Règles
    for r in data["regles"]:
        code = r["Code_Regle"]
        if code not in rules_extra:
            raise ValueError(f"Règle {code} absente de explicitation.json")
        extra = rules_extra[code]
        seuil = threshold(r["Seuil_Technique_Uw"])
        sw = sw_threshold(r["Condition_Declenchement"])
        taux = number(r["Taux_TVA_Applicable"])
        is_maj = code.startswith("MAJ-")
        nodes["Regle"].append({
            "code": code, "famille": r["Categorie_Regle"],
            "metrique": seuil[0] if seuil else None, "operateur": seuil[1] if seuil else None,
            "seuil": seuil[2] if seuil else None,
            "operateur_sw": sw[0] if sw else None, "seuil_sw": sw[1] if sw else None,
            # H5 : le « 5,5 % » des règles MAJ n'est pas un taux applicable.
            "taux_tva_pct": None if is_maj else taux, "taux_tva_source_pct": taux if is_maj else None,
            "majoration_temps_pose_pct": number(r["Majoration_Temps_Pose_Pct"]),
            "portee": extra["portee"], "condition_texte": r["Condition_Declenchement"],
            "mention_obligatoire": r["Mention_Obligatoire_Devis"],
            "logique_conditions": extra["logique_conditions"], "priorite": extra["priorite"],
        } | source(r))
        edges.append(Edge("FONDEE_SUR", ("Regle", code), ("SourceReglementaire", r["Source_Reglementaire"])))
        targets = categories if extra["categories"] == "toutes" else extra["categories"]
        for category in targets:
            if category not in categories:
                raise ValueError(f"{code} : catégorie inconnue « {category} »")
            edges.append(Edge("S_APPLIQUE_A", ("Regle", code), ("Categorie", category)))
        for condition in extra["exige"]:
            if condition not in condition_codes:
                raise ValueError(f"{code} : condition inconnue « {condition} »")
            edges.append(Edge("EXIGE", ("Regle", code), ("Condition", condition)))
    nodes["SourceReglementaire"] = [{"texte": t} for t in sorted({r["Source_Reglementaire"] for r in data["regles"]})]

    edges += evaluate(nodes, edges)
    return Graph(nodes, edges)


def evaluate(nodes: dict[str, list[dict]], edges: list[Edge]) -> list[Edge]:
    """EVALUE_POUR (ontologie §3.3, §3.4) : la mesure du produit comparée au seuil de sa règle RGE.

    Seule la mesure du produit compte ici. Les conditions du chantier sont évaluées à la requête.
    """
    rules = {r["code"]: r for r in nodes["Regle"]}
    category_of = {e.start[1]: e.end[1] for e in edges if e.type == "APPARTIENT_A"}
    rge_by_category: dict[str, list[dict]] = {}
    for e in edges:
        rule = rules[e.start[1]] if e.type == "S_APPLIQUE_A" else None
        if rule and rule["seuil"] is not None:
            rge_by_category.setdefault(e.end[1], []).append(rule)

    result = []
    for product in nodes["Produit"]:
        mesure = product["mesure_thermique"]
        for rule in rge_by_category.get(category_of[product["ref"]], []):
            if mesure is None or rule["metrique"] != product["type_mesure"]:
                continue
            passes = OPERATORS[rule["operateur"]](mesure, rule["seuil"])
            if not passes:
                statut = "non_conforme"
            elif rule["seuil_sw"] is not None and product["sw"] is None:
                statut = "indetermine"
            else:
                statut = "conforme"
            at_limit = mesure == rule["seuil"]
            gap = rule["seuil"] - mesure if rule["operateur"] in ("<=", "<") else mesure - rule["seuil"]
            result.append(Edge("EVALUE_POUR", ("Produit", product["ref"]), ("Regle", rule["code"]), {
                "statut": statut, "mesure": mesure, "seuil": rule["seuil"], "marge": round(gap, 4),
                # Q8 : mesure au seuil mais non conforme (seuil strict) → à valider, donc vide.
                "a_la_limite": at_limit if passes else None,
            }))
    return result


def check_counts(graph: Graph) -> list[str]:
    """Écarts entre le graphe construit et les comptages de l'ontologie. Liste vide si tout est bon."""
    gaps = [f"{label} : {graph.node_counts().get(label, 0)} nœuds, {n} attendus"
            for label, n in EXPECTED_NODES.items() if graph.node_counts().get(label, 0) != n]
    gaps += [f"{kind} : {graph.edge_counts().get(kind, 0)} arêtes, {n} attendues"
             for kind, n in EXPECTED_EDGES.items() if graph.edge_counts().get(kind, 0) != n]
    return gaps


def load(source: Path = SOURCE, explicitation: Path = EXPLICITATION) -> Graph:
    if not source.exists():
        raise FileNotFoundError(f"{source} introuvable : lancer d'abord python ingestion/import_sources.py")
    raw = json.loads(source.read_text(encoding="utf-8"))
    return build(raw, json.loads(explicitation.read_text(encoding="utf-8")))
