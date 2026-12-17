"""Pré-devis : notes de chantier → fiche chiffrée en brouillon, que Bruno valide.

1. extraire()  : le LLM structure les notes (schemas.pre_devis.Extraction). Il ne fait rien d'autre.
2. chiffrer()  : le code, sans LLM. Pour chaque ouvrage, tous les produits candidats du catalogue,
                 classés, chacun avec sa TVA, son temps de pose, ses montants, ses atouts, ses écarts
                 et ses conditions. Bruno choisit (par défaut : le premier) ; les totaux suivent ses choix.

Prix HT d'une ligne = (prix de vente base HT + temps de pose majoré × taux horaire) × quantité.
Tant qu'une information manque (TVA, majoration), la ligne n'a pas de total et la question
est posée à Bruno : aucun montant n'est deviné. La fiche reste un brouillon jusqu'à sa validation.

Essai : python backend/app/services/pre_devis.py chemin/vers/note.txt
"""
import json
import sys
from datetime import date, datetime
from pathlib import Path

if __package__ in (None, ""):   # lancé comme script : rendre le paquet « app » importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.schemas.pre_devis import Extraction, Ouvrage
from app.services import llm, regles
from app.services.graph import Graphe, normaliser

PROMPT = Path(__file__).resolve().parents[1] / "prompts" / "extraction_notes.md"

FENETRES = ["Fenêtres Alu", "Fenêtres PVC", "Fenêtres Bois"]
CATEGORIES_PAR_TYPE = {
    "fenetre": FENETRES, "porte_fenetre": FENETRES, "baie": ["Baies Vitrées"],
    "porte_entree": ["Portes d'entrée"], "volet_roulant": ["Volets Roulants"],
    "agencement": ["Agencement sur mesure"], "volet_battant": [], "autre": [],
}
TOLERANCE_CM = 5


class ExtractionInvalide(Exception):
    pass


# ---------- 1. Extraction par le LLM ----------

def extraire(notes: str, client: llm.LLMClient) -> Extraction:
    messages = [{"role": "system", "content": PROMPT.read_text(encoding="utf-8")},
                {"role": "user", "content": notes}]
    reply = client.chat(messages, json_output=True)
    try:
        return Extraction.model_validate(json.loads(reply.content or ""))
    except (json.JSONDecodeError, ValueError) as error:
        raise ExtractionInvalide(f"Le LLM n'a pas renvoyé une extraction lisible : {error}") from None


# ---------- 2. Candidats ----------

def materiau_produit(produit: dict, categorie: str) -> str | None:
    texte = normaliser(f"{categorie} {produit['designation']}")
    for materiau, mots in (("alu", ["alu"]), ("pvc", ["pvc"]), ("bois", ["bois", "chene", "meleze"])):
        if any(m in texte for m in mots):
            return materiau
    return None


def vantaux_produit(produit: dict) -> int | None:
    texte = normaliser(produit["designation"])
    for n in range(1, 5):
        if f"{n} vantaux" in texte or f"{n} vantail" in texte:
            return n
    return None


def motorisation_produit(produit: dict) -> str | None:
    texte = normaliser(produit["designation"])
    if "solaire" in texte:
        return "solaire"
    if "motoris" in texte or "elec" in texte:
        return "electrique"
    return None


def comparer_dimensions(ouvrage: Ouvrage, produit: dict) -> tuple[str | None, bool]:
    """Écart entre les dimensions relevées et le standard du produit, sans tenir compte de l'ordre (Q14)."""
    standard = sorted([produit["largeur_cm"], produit["hauteur_cm"]])
    texte_std = f"{produit['largeur_cm']:g} × {produit['hauteur_cm']:g} cm"
    releve = [d for d in (ouvrage.largeur_cm, ouvrage.hauteur_cm) if d]
    if not releve:
        return None, False
    if len(releve) == 2:
        ecart = max(abs(a - b) for a, b in zip(sorted(releve), standard))
        texte = f"{ouvrage.largeur_cm:g} × {ouvrage.hauteur_cm:g} cm"
    else:
        ecart = min(abs(releve[0] - s) for s in standard)
        texte = f"{releve[0]:g} cm"
    if ecart <= TOLERANCE_CM:
        return f"Dimensions relevées ({texte}) proches du standard ({texte_std})", True
    return f"Dimensions relevées ({texte}) différentes du standard ({texte_std}) : prix à valider", False


def classer(ouvrage: Ouvrage, item: dict) -> tuple[int, list[str], list[str]]:
    """Score de pertinence, atouts et écarts d'un produit pour un ouvrage."""
    produit, categorie, fournisseur = item["produit"], item["categorie"], item["fournisseur"]["nom"]
    score, atouts, ecarts = 0, [], []
    materiau = materiau_produit(produit, categorie)
    if ouvrage.materiau:
        if materiau == ouvrage.materiau:
            score += 3; atouts.append(f"Matériau {materiau} comme demandé")
        else:
            score -= 3; ecarts.append(f"{materiau or 'Matériau inconnu'} au lieu de {ouvrage.materiau} demandé")
    est_porte_fenetre = "porte-fenetre" in normaliser(produit["designation"])
    if ouvrage.type == "porte_fenetre":
        score += 2 if est_porte_fenetre else -2
        (atouts if est_porte_fenetre else ecarts).append(
            "Porte-fenêtre comme demandé" if est_porte_fenetre else "Fenêtre, pas une porte-fenêtre")
    elif ouvrage.type == "fenetre" and est_porte_fenetre:
        score -= 2; ecarts.append("Porte-fenêtre, pas une fenêtre")
    vantaux = vantaux_produit(produit)
    if ouvrage.vantaux and vantaux:
        if vantaux == ouvrage.vantaux:
            score += 1; atouts.append(f"{vantaux} vantail(aux) comme demandé")
        else:
            score -= 1; ecarts.append(f"{vantaux} vantail(aux) au lieu de {ouvrage.vantaux}")
    if ouvrage.motorisation and ouvrage.motorisation != "manuelle":
        motorisation = motorisation_produit(produit)
        if motorisation == ouvrage.motorisation:
            score += 2; atouts.append(f"Motorisation {motorisation} comme demandé")
        else:
            score -= 2; ecarts.append(f"Motorisation {motorisation or 'absente'} au lieu de {ouvrage.motorisation}")
    precisions = normaliser(" ".join(ouvrage.precisions + [ouvrage.description]))
    if any(mot in precisions for mot in normaliser(fournisseur).replace("/", " ").split() if len(mot) > 3):
        score += 1; atouts.append(f"Marque demandée ({fournisseur})")
    texte_dim, proche = comparer_dimensions(ouvrage, produit)
    if texte_dim:
        score += 1 if proche else 0
        (atouts if proche else ecarts).append(texte_dim)
    return score, atouts, ecarts


def conditions_tva(item: dict, regles_categorie: list[dict], conditions_libelles: dict) -> list[str]:
    """Ce qu'il faut pour obtenir chaque taux, indépendamment du chantier."""
    textes = []
    evaluations = {e["regle"]: e for e in item["evaluations"]}
    for rang, r in enumerate(sorted((r for r in regles_categorie if r["regle"].get("priorite")), key=lambda r: r["regle"]["priorite"])):
        regle = r["regle"]
        sinon = "Sinon, " if rang else ""
        lien =" ou " if regle["logique_conditions"] == "OU" else " et "
        quand = lien.join(conditions_libelles.get(c["code"], c["code"]).lower() for c in r["conditions"])
        if regle.get("seuil") is not None:
            e = evaluations.get(regle["code"])
            if not e or e["statut"] == "non_conforme":
                textes.append(f"{sinon}pas de TVA réduite RGE ({regle['code']}) : mesure hors seuil")
                continue
            if e["statut"] == "indetermine":
                quand += f", et Sw {regle['operateur_sw']} {regle['seuil_sw']} (Sw inconnu, à demander au fournisseur)"
        textes.append(f"{sinon}TVA {regle['taux_tva_pct']:g} % ({regle['code']}) si {quand}")
    return textes


def conditions_accord(item: dict, aujourd_hui: date) -> list[str]:
    if item["fournisseur"].get("interne"):
        return ["Fabrication interne : pas d'accord nécessaire"]
    textes = []
    for a in (regles.etat_accord(a, aujourd_hui) for a in item["accords"]):
        if a["etat"] != "actif":
            textes.append(f"Hors accord : accord {a['fournisseur']} {a['etat']}")
            continue
        texte = f"Accord {a['fournisseur']} actif, remise {a['remise_pct']:g} % (non appliquée : inclusion dans le prix d'achat à valider)"
        if a["expire_sous_30_jours"]:
            texte += f", expire dans {a['jours_restants']} jours"
        textes.append(texte + (" · donnée de démo" if a["donnees_demo"] else ""))
    return textes or ["Hors accord : aucun accord-cadre"]


def chiffrer_candidat(ouvrage: Ouvrage, item: dict, ref_data: dict, contexte: dict, aujourd_hui: date,
                      conditions_libelles: dict, sw: float | None = None) -> dict:
    produit, categorie = item["produit"], item["categorie"]
    regles_categorie = ref_data["regles_par_categorie"].get(categorie, [])
    chantier = contexte | ({"depose_integrale": ouvrage.depose_integrale} if ouvrage.depose_integrale is not None else {})
    tva = regles.evaluer_tva(produit, categorie, regles_categorie,
                             {e["regle"]: e for e in item["evaluations"]}, chantier, sw)
    pose = regles.evaluer_majorations(produit, regles_categorie, chantier, categorie)
    quantite = ouvrage.quantite or 1
    dec, arrondi = regles.dec, regles.arrondi
    produits_ht = arrondi(dec(produit["prix_vente_base_ht"]) * dec(quantite))
    pose_ht = arrondi(dec(pose["main_oeuvre_pose_ht"]) * dec(quantite)) if pose["statut"] == "determine" else None
    total_ht = arrondi(dec(produits_ht) + dec(pose_ht)) if pose_ht is not None else None
    taux = tva["taux_tva_pct"] if tva["statut"] == "determine" else None
    montant_tva = arrondi(dec(total_ht) * dec(taux) / 100) if total_ht is not None and taux is not None else None
    score, atouts, ecarts = classer(ouvrage, item)
    a_demander = tva.get("a_demander", []) + pose.get("a_demander", [])
    return {
        "ref": produit["ref"], "designation": produit["designation"], "categorie": categorie,
        "fournisseur": item["fournisseur"]["nom"], "score": score, "atouts": atouts, "ecarts": ecarts,
        "conditions": conditions_tva(item, regles_categorie, conditions_libelles) + conditions_accord(item, aujourd_hui),
        "chiffrage": {
            "quantite": quantite, "prix_unitaire_ht": produit["prix_vente_base_ht"], "produits_ht": produits_ht,
            "temps_pose_unitaire_h": pose.get("temps_pose_total_h"), "taux_horaire_pose_ht": produit["taux_horaire_pose_ht"],
            "pose_ht": pose_ht, "total_ht": total_ht, "taux_tva_pct": taux, "montant_tva": montant_tva,
            "total_ttc": arrondi(dec(total_ht) + dec(montant_tva)) if montant_tva is not None else None,
            "complet": montant_tva is not None,
        },
        "tva": {k: tva.get(k) for k in ("statut", "regle", "mention_obligatoire", "sources", "consigne")},
        "pose": {k: pose.get(k) for k in ("statut", "temps_pose_base_h", "consigne", "option_addition",
                                          "option_multiplication")},
        "a_demander": a_demander,
        "sources": [f"{produit['feuille']}, ligne {produit['ligne']}", item["source_catalogue"]] + (tva.get("sources") or []),
    }


def marquer_avantages(candidats: list[dict]) -> None:
    """Atouts relatifs : le moins cher, la meilleure isolation, la TVA la plus basse."""
    def meilleur(cle, minimum=True):
        valeurs = [(cle(c), c) for c in candidats if cle(c) is not None]
        if len(valeurs) < 2:
            return []
        cible = (min if minimum else max)(v for v, _ in valeurs)
        if all(v == cible for v, _ in valeurs):
            return []
        return [c for v, c in valeurs if v == cible]
    for c in meilleur(lambda c: c["chiffrage"]["total_ht"] or c["chiffrage"]["produits_ht"]):
        c["atouts"].append("Le moins cher des candidats")
    for c in meilleur(lambda c: c["chiffrage"]["taux_tva_pct"]):
        c["atouts"].append("TVA la plus basse des candidats")


def chiffrer(extraction: Extraction, ref_data: dict, aujourd_hui: date, choix: dict[int, str] | None = None,
             depose_integrale: dict[int, bool] | None = None, sw: dict[str, float] | None = None) -> dict:
    """Fiche de pré-devis complète, sans LLM.

    choix : produit retenu par Bruno, par indice d'ouvrage. depose_integrale : ses réponses par ouvrage.
    sw : facteurs solaires qu'il a donnés, par référence de produit.
    """
    choix, depose_integrale, sw = choix or {}, depose_integrale or {}, sw or {}
    chantier = extraction.chantier
    contexte = {k: v for k, v in chantier.model_dump().items() if k != "annee_construction" and v is not None}
    notes_chantier = []
    if chantier.age_logement_ans is not None:
        notes_chantier.append(f"Âge du logement donné par Bruno : {chantier.age_logement_ans:g} ans")
    elif chantier.annee_construction:
        contexte["age_logement_ans"] = aujourd_hui.year - chantier.annee_construction
        notes_chantier.append(f"Âge du logement : {aujourd_hui.year} − {chantier.annee_construction} = "
                              f"{contexte['age_logement_ans']} ans (à la date du jour, voir Q12)")
    conditions_libelles = {}
    for regles_cat in ref_data["regles_par_categorie"].values():
        for r in regles_cat:
            conditions_libelles |= {c["code"]: c["libelle"] for c in r["conditions"]}

    lignes, questions, alertes = [], {}, []
    for i, ouvrage in enumerate(extraction.ouvrages):
        if i in depose_integrale:
            ouvrage = ouvrage.model_copy(update={"depose_integrale": depose_integrale[i]})
        categories = CATEGORIES_PAR_TYPE[ouvrage.type]
        items = [p for p in ref_data["produits"] if p["categorie"] in categories]
        candidats = [chiffrer_candidat(ouvrage, item, ref_data, contexte, aujourd_hui, conditions_libelles,
                                       sw.get(item["produit"]["ref"])) for item in items]
        candidats.sort(key=lambda c: (-c["score"], c["chiffrage"]["total_ht"] or c["chiffrage"]["produits_ht"]))
        marquer_avantages(candidats)
        refs = [c["ref"] for c in candidats]
        if i in choix and choix[i] not in refs:
            alertes.append(f"Ouvrage {i + 1} : « {choix[i]} » n'est pas un candidat, choix ignoré")
        retenu = choix.get(i) if choix.get(i) in refs else (refs[0] if refs else None)
        ligne = {"indice": i, "ouvrage": ouvrage.model_dump(), "candidats": candidats, "choix": retenu,
                 "choix_par": "bruno" if choix.get(i) == retenu and retenu else "proposition"}
        if not candidats:
            ligne["consigne"] = "Aucun produit de ce type au catalogue : ligne à chiffrer par Bruno."
            alertes.append(f"Ouvrage {i + 1} ({ouvrage.description}) : aucun produit au catalogue, non chiffré")
        if not ouvrage.quantite:
            alertes.append(f"Ouvrage {i + 1} ({ouvrage.description}) : quantité non précisée, 1 retenu")
        retenu_c = next((c for c in candidats if c["ref"] == retenu), None)
        for q in (retenu_c or {}).get("a_demander", []):
            # La dépose se répond par ouvrage, le Sw par produit, le reste pour tout le chantier.
            cle = q["information"] + {"depose_integrale": f"#{i}", "sw": f"#{retenu}"}.get(q["information"], "")
            questions.setdefault(cle, {"information": q["information"], "question": q["question"], "ouvrages": [],
                                       "ref": retenu if q["information"] == "sw" else None})
            questions[cle]["ouvrages"].append(i)
        lignes.append(ligne)

    retenus = [next(c for c in l["candidats"] if c["ref"] == l["choix"]) for l in lignes if l["choix"]]
    complet = bool(retenus) and all(c["chiffrage"]["complet"] for c in retenus) and len(retenus) == len(lignes)
    tva_par_taux: dict[str, float] = {}
    for c in retenus:
        if c["chiffrage"]["montant_tva"] is not None:
            cle = f"{c['chiffrage']['taux_tva_pct']:g}"
            tva_par_taux[cle] = regles.arrondi(regles.dec(tva_par_taux.get(cle, 0)) + regles.dec(c["chiffrage"]["montant_tva"]))
    somme = lambda valeurs: regles.arrondi(sum((regles.dec(v) for v in valeurs), regles.dec(0)))
    total_ht = somme(c["chiffrage"]["total_ht"] or 0 for c in retenus)
    produits_seuls = somme(c["chiffrage"]["produits_ht"] for c in retenus)
    total_tva = somme(tva_par_taux.values())
    return {
        "statut": "brouillon", "valide_par_bruno": False,
        "avertissement": "Pré-devis à valider par Bruno : aucun prix ne part chez un client sans sa validation.",
        "genere_le": datetime.now().isoformat(timespec="seconds"),
        "client": extraction.client, "chantier": chantier.model_dump() | {"age_logement_ans": contexte.get("age_logement_ans")},
        "notes_chantier": notes_chantier, "lignes": lignes,
        "totaux": {"complet": complet, "total_ht": total_ht if complet else None, "tva_par_taux": tva_par_taux if complet else {},
                   "total_tva": total_tva if complet else None,
                   "total_ttc": somme([total_ht, total_tva]) if complet else None,
                   "produits_ht_sans_pose": None if complet else produits_seuls,
                   "note": None if complet else "Totaux incomplets : répondre aux questions et choisir les produits manquants. "
                                                       "produits_ht_sans_pose ne compte ni la pose ni la TVA."},
        "questions": list(questions.values()),
        "points_a_clarifier": extraction.points_a_clarifier, "infos_hors_devis": extraction.infos_hors_devis,
        "alertes": alertes, "extraction": extraction.model_dump(),
    }


def pre_devis(notes: str, client: llm.LLMClient, graphe: Graphe) -> dict:
    return chiffrer(extraire(notes, client), graphe.referentiel(), graphe.aujourd_hui())


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    texte = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else sys.stdin.read()
    graphe = Graphe.depuis_env()
    try:
        print(json.dumps(pre_devis(texte, llm.client_from_env(), graphe), ensure_ascii=False, indent=2, default=str))
    finally:
        graphe.close()
