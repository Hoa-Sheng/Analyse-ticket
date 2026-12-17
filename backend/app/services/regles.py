"""Logique métier du référentiel : TVA, majorations de pose, accords fournisseurs.

Traduction en code de graph/ontologie.md §3.4 et §3.6. Aucune dépendance à Neo4j : les
fonctions reçoivent ce que graph.py a lu dans le graphe et renvoient des dictionnaires
prêts à être donnés au LLM. Le LLM ne calcule rien lui-même.

Logique à trois valeurs : True (vrai), False (faux), None (inconnu).
"""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

AGENCEMENT = "Agencement sur mesure"

OUI_NON = [{"label": "Oui", "value": True}, {"label": "Non", "value": False}]

# Ce qu'il faut demander à Bruno quand une information manque (phase 1, §3.6), au format
# « missing » de docs/api_contrat.md §1 : raison, question, type de saisie et choix possibles.
MANQUES = {
    "age_logement_ans": ("L'âge du logement n'est pas connu.", "Quel est l'âge du logement, en années ?",
                         "nombre", []),
    "local_professionnel": ("On ne sait pas si c'est un logement ou un local professionnel.",
                            "S'agit-il d'un logement ou d'un local professionnel ?", "choix",
                            [{"label": "Logement (habitation)", "value": False},
                             {"label": "Local professionnel", "value": True}]),
    "agencement_mobilier_pur": ("On ne sait pas s'il s'agit d'un agencement mobilier pur.",
                                "S'agit-il d'un agencement mobilier pur (dressing, meuble sur mesure) ?", "choix", OUI_NON),
    "depose_integrale": ("La majoration de dépose dépend de cette information.",
                         "Faut-il déposer intégralement l'ancien dormant ?", "choix", OUI_NON),
    "etage_sans_ascenseur": ("La majoration d'accès dépend de cette information.",
                             "Le chantier est-il au 2e étage ou plus, sans ascenseur ?", "choix", OUI_NON),
    "hyper_centre_abf": ("La majoration hyper-centre / ABF dépend de cette information.",
                         "Le chantier est-il en hyper-centre piéton ou en zone ABF ?", "choix", OUI_NON),
    "client": ("Le nom du client n'est pas dans les notes.", "Quel est le nom du client ?", "texte", []),
    "quantite": ("La quantité n'est pas précisée dans les notes ; 1 est retenu en attendant.",
                 "Combien d'ouvrages identiques faut-il prévoir ?", "nombre", []),
    "sw": ("Le facteur solaire Sw du produit n'est pas dans le catalogue ; la TVA à 5,5 % en dépend.",
           "Quel est le facteur solaire Sw du produit (fiche technique du fournisseur) ?", "nombre", []),
}


def manque(information: str) -> dict:
    raison, question, saisie, choix = MANQUES.get(information, (f"{information} n'est pas connu.", information,
                                                                "texte", []))
    return {"information": information, "reason": raison, "question": question, "input": saisie, "choices": choix}


def source_classeur(feuille: str | None, ligne: int | None) -> dict:
    """Source au format du contrat d'API (§6) : libellé, feuille et ligne du classeur."""
    return {"label": f"{feuille}, ligne {ligne}", "sheet": feuille, "row": ligne}


def source_texte(texte: str | None) -> dict | None:
    return {"label": texte, "sheet": None, "row": None} if texte else None


def dec(valeur) -> Decimal:
    return Decimal(str(valeur))


def arrondi(valeur, centimes: str = "0.01") -> float:
    """Arrondi commercial (au plus proche, 0,5 vers le haut), calculé en décimal exact."""
    return float(dec(valeur).quantize(Decimal(centimes), ROUND_HALF_UP))


OPERATORS = {
    "=": lambda a, b: a == b, "<": lambda a, b: a < b, "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b, ">=": lambda a, b: a >= b,
}
STATUTS = {"conforme": True, "non_conforme": False, "indetermine": None}


def libelle(valeur: bool | None) -> str:
    return {True: "vrai", False: "faux", None: "inconnu"}[valeur]


def comparer(valeur, operateur: str, attendu) -> bool | None:
    return None if valeur is None else OPERATORS[operateur](valeur, attendu)


def combiner(valeurs: list[bool | None], logique: str) -> bool | None:
    """ET : faux dès qu'une valeur est fausse. OU : vrai dès qu'une valeur est vraie."""
    decisive = False if logique == "ET" else True
    if decisive in valeurs:
        return decisive
    return None if None in valeurs else not decisive


def contexte_chantier(chantier: dict, categorie: str) -> dict:
    """Valeurs du chantier données par Bruno, plus celles déduites du produit (§3.6)."""
    contexte = {k: v for k, v in (chantier or {}).items() if v is not None}
    contexte.setdefault("agencement_mobilier_pur", categorie == AGENCEMENT)   # À VALIDER PAR BRUNO
    return contexte


def evaluer_conditions(conditions: list[dict], contexte: dict, logique: str) -> tuple[bool | None, list[dict]]:
    details = [{"condition": c["code"], "attribut": c["attribut"], "attendu": f"{c['operateur']} {c['valeur']}",
                "valeur_chantier": contexte.get(c["attribut"]),
                "resultat": libelle(comparer(contexte.get(c["attribut"]), c["operateur"], c["valeur"]))}
               for c in conditions]
    valeurs = [{"vrai": True, "faux": False, "inconnu": None}[d["resultat"]] for d in details]
    return combiner(valeurs, logique), details


def manquants(details: list[dict], sw_manquant: bool = False) -> list[dict]:
    attributs = list(dict.fromkeys(d["attribut"] for d in details if d["resultat"] == "inconnu"))
    attributs += ["sw"] if sw_manquant else []
    return [manque(a) for a in attributs]


def statut_mesure(evaluation: dict | None, regle: dict, sw: float | None) -> str | None:
    """Statut EVALUE_POUR, réévalué si Bruno donne le Sw d'un produit indéterminé."""
    if evaluation is None:
        return None
    if evaluation["statut"] == "indetermine" and sw is not None and regle.get("seuil_sw") is not None:
        return "conforme" if comparer(sw, regle["operateur_sw"], regle["seuil_sw"]) else "non_conforme"
    return evaluation["statut"]


def evaluer_tva(produit: dict, categorie: str, regles: list[dict], evaluations: dict[str, dict],
                chantier: dict, sw: float | None = None) -> dict:
    """Taux de TVA d'un produit sur un chantier, par priorité croissante (§3.6).

    regles : [{"regle": {...}, "conditions": [...], "source": "..."}] pour la catégorie du produit.
    evaluations : arêtes EVALUE_POUR du produit, par code de règle.
    """
    contexte = contexte_chantier(chantier, categorie)
    etapes = []
    for item in sorted((r for r in regles if r["regle"].get("priorite") is not None),
                       key=lambda r: r["regle"]["priorite"]):
        regle = item["regle"]
        valeur, details = evaluer_conditions(item["conditions"], contexte, regle["logique_conditions"])
        etape = {"priorite": regle["priorite"], "regle": regle["code"], "taux_tva_pct": regle["taux_tva_pct"],
                 "logique": regle["logique_conditions"], "conditions": details}
        sw_manquant = False
        if regle.get("seuil") is not None:   # règle RGE : la mesure du produit compte aussi
            statut = statut_mesure(evaluations.get(regle["code"]), regle, sw)
            evaluation = evaluations.get(regle["code"]) or {}
            etape["mesure"] = {"statut": statut or "pas d'évaluation", "mesure": evaluation.get("mesure"),
                               "seuil": f"{regle['operateur']} {regle['seuil']}",
                               "a_la_limite": evaluation.get("a_la_limite"),
                               "sw_donne": sw if regle.get("seuil_sw") is not None else None}
            mesure = STATUTS.get(statut, False)
            sw_manquant = mesure is None
            valeur = combiner([mesure, valeur], "ET")
        etape["resultat"] = libelle(valeur)
        etapes.append(etape)

        if valeur is True:
            return {"produit": produit["ref"], "statut": "determine", "taux_tva_pct": regle["taux_tva_pct"],
                    "regle": regle["code"], "mention_obligatoire": regle.get("mention_obligatoire"),
                    "sources": [s for s in (source_classeur(regle.get("feuille"), regle.get("ligne")),
                                            source_texte(item.get("source"))) if s],
                    "etapes": etapes}
        if valeur is None:
            return {"produit": produit["ref"], "statut": "inconnu", "taux_tva_pct": None, "regle": regle["code"],
                    "a_demander": manquants(details, sw_manquant),
                    "sources": [s for s in (source_classeur(regle.get("feuille"), regle.get("ligne")),
                                            source_texte(item.get("source"))) if s],
                    "consigne": "Aucun taux ne doit être donné : demander ces informations à Bruno.",
                    "etapes": etapes}
    return {"produit": produit["ref"], "statut": "aucune_regle", "taux_tva_pct": None,
            "consigne": "Aucune règle trouvée : demander à Bruno.", "etapes": etapes}


def evaluer_majorations(produit: dict, regles: list[dict], chantier: dict, categorie: str) -> dict:
    """Temps de pose avec les majorations de chantier, chacune examinée seule (§3.6)."""
    contexte = contexte_chantier(chantier, categorie)
    base = produit["temps_pose_h"]
    taux = produit["taux_horaire_pose_ht"]
    lignes = []
    for item in regles:
        regle = item["regle"]
        if regle.get("priorite") is not None or not regle.get("majoration_temps_pose_pct"):
            continue
        valeur, details = evaluer_conditions(item["conditions"], contexte, regle["logique_conditions"])
        lignes.append({"regle": regle["code"], "majoration_pct": regle["majoration_temps_pose_pct"],
                       "resultat": libelle(valeur), "conditions": details})

    resultat = {"produit": produit["ref"], "temps_pose_base_h": base, "taux_horaire_pose_ht": taux,
                "majorations": lignes}
    inconnues = [d for l in lignes if l["resultat"] == "inconnu" for d in l["conditions"]]
    vraies = [l for l in lignes if l["resultat"] == "vrai"]
    if inconnues:
        return resultat | {"statut": "inconnu", "a_demander": manquants(inconnues),
                           "consigne": "Ne pas donner de temps total : demander ces informations à Bruno."}
    if len(vraies) <= 1:
        pct = vraies[0]["majoration_pct"] if vraies else 0
        temps = dec(base) * (1 + dec(pct) / 100)
        return resultat | {"statut": "determine", "temps_pose_total_h": arrondi(temps),
                           "main_oeuvre_pose_ht": arrondi(temps * dec(taux))}
    somme = sum(l["majoration_pct"] for l in vraies)
    produit_pcts = 1.0
    for l in vraies:
        produit_pcts *= 1 + l["majoration_pct"] / 100
    return resultat | {
        "statut": "a_valider",
        "consigne": "Plusieurs majorations s'appliquent et leur cumul n'est pas défini (Q7) : "
                    "présenter les deux options et écrire « À VALIDER PAR BRUNO ».",
        "option_addition": {"majoration_pct": somme, "temps_pose_total_h": arrondi(dec(base) * (1 + dec(somme) / 100))},
        "option_multiplication": {"majoration_pct": arrondi((produit_pcts - 1) * 100),
                                  "temps_pose_total_h": arrondi(base * produit_pcts)},
    }


def etat_accord(accord: dict, aujourd_hui: date) -> dict:
    """État d'un accord-cadre et remise applicable (§3.4)."""
    jours = (accord["date_fin"] - aujourd_hui).days
    if not accord["actif"]:
        etat = "inactif"
    elif jours < 0:
        etat = "expire"
    else:
        etat = "actif"
    resultat = {"fournisseur": accord["fournisseur"], "etat": etat, "date_fin": accord["date_fin"].isoformat(),
                "jours_restants": jours, "remise_pct": accord["remise_pct"],
                "expire_sous_30_jours": etat == "actif" and jours <= 30,
                "donnees_demo": accord["donnees_demo"],
                "sources": [source_classeur(accord.get("feuille"), accord.get("ligne"))]}
    if etat != "actif":
        resultat["consigne"] = "Accord non applicable : aucune remise, signaler « hors accord »."
    elif accord.get("remise_incluse_prix_achat") is None:
        resultat["consigne"] = ("On ne sait pas si la remise est déjà incluse dans le prix d'achat : "
                                "ne pas calculer de prix remisé, écrire « À VALIDER PAR BRUNO ».")
    if accord["donnees_demo"]:
        resultat["avertissement"] = "Donnée de démo : ne pas présenter la remise comme réelle."
    return resultat
