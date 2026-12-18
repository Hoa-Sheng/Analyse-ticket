"""Pré-devis : notes de chantier → fiche chiffrée en brouillon, que Bruno valide.

1. extraire()  : le LLM structure les notes (schemas.pre_devis.Extraction). Il ne fait rien d'autre.
2. chiffrer()  : le code, sans LLM. Pour chaque ouvrage, tous les produits candidats du catalogue,
                 classés, chacun avec sa TVA, son temps de pose, ses montants, ses atouts, ses écarts
                 et ses conditions. Bruno choisit (par défaut : le premier) ; les totaux suivent ses choix.

Prix HT d'une ligne = (prix de vente base HT + temps de pose majoré × taux horaire) × quantité.
Arrondis : tout est calculé en décimal exact et le montant HT de chaque ligne est arrondi une seule
fois au centime. Le total HT est la somme des lignes arrondies (il correspond donc à ce qui est
affiché), et la TVA est calculée une fois par taux, sur le total HT de ce taux. À revérifier
avec Bruno et son comptable : docs/axe_amelioration.md §6.
Tant qu'une information manque (TVA, majoration), la ligne n'a pas de montant et la question
est posée à Bruno : aucun montant n'est deviné. La fiche reste un brouillon jusqu'à sa validation.

Format de la fiche : docs/api_contrat.md, section Pré-devis (champs en anglais, Connu<T>, missing).

Essai : python backend/app/services/pre_devis.py chemin/vers/note.txt
"""
import json
import sys
from datetime import date, datetime
from pathlib import Path

if __package__ in (None, ""):   # lancé comme script : rendre le paquet « app » importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.db.connection import fold
from app.schemas.pre_devis import Chantier, Extraction, Item, nouvel_id
from app.services import llm, regles
from app.services.graph import Graphe
from app.services.missing import manque
from app.services.regles import arrondi, dec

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


def connu(valeur, information: str, raw: str | None = None) -> dict:
    """Valeur au format Connu<T> du contrat : value, raw, missing (null si la valeur est connue)."""
    return {"value": valeur, "raw": raw, "missing": None if valeur is not None else manque(information)}


def alerte(niveau: str, code: str, texte: str) -> dict:
    return {"level": niveau, "code": code, "text": texte}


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
    texte = fold(f"{categorie} {produit['designation']}")
    for materiau, mots in (("alu", ["alu"]), ("pvc", ["pvc"]), ("bois", ["bois", "chene", "meleze"])):
        if any(m in texte for m in mots):
            return materiau
    return None


def vantaux_produit(produit: dict) -> int | None:
    texte = fold(produit["designation"])
    for n in range(1, 5):
        if f"{n} vantaux" in texte or f"{n} vantail" in texte:
            return n
    return None


def motorisation_produit(produit: dict) -> str | None:
    texte = fold(produit["designation"])
    if "solaire" in texte:
        return "solaire"
    if "motoris" in texte or "elec" in texte:
        return "electrique"
    return None


def comparer_dimensions(item: Item, produit: dict) -> tuple[str | None, bool]:
    """Écart entre les dimensions relevées et le standard du produit, sans tenir compte de l'ordre (Q14)."""
    standard = sorted([produit["largeur_cm"], produit["hauteur_cm"]])
    texte_std = f"{produit['largeur_cm']:g} × {produit['hauteur_cm']:g} cm"
    releve = [d for d in (item.width_cm, item.height_cm) if d]
    if not releve:
        return None, False
    if len(releve) == 2:
        ecart = max(abs(a - b) for a, b in zip(sorted(releve), standard))
        texte = f"{item.width_cm:g} × {item.height_cm:g} cm"
    else:
        ecart = min(abs(releve[0] - s) for s in standard)
        texte = f"{releve[0]:g} cm"
    if ecart <= TOLERANCE_CM:
        return f"Dimensions relevées ({texte}) proches du standard ({texte_std})", True
    return f"Dimensions relevées ({texte}) différentes du standard ({texte_std}) : prix à valider", False


def classer(item: Item, produit_lu: dict) -> tuple[int, list[str], list[str]]:
    """Score de pertinence, atouts et écarts d'un produit pour un ouvrage."""
    produit, categorie, fournisseur = produit_lu["produit"], produit_lu["categorie"], produit_lu["fournisseur"]["nom"]
    score, atouts, ecarts = 0, [], []
    materiau = materiau_produit(produit, categorie)
    if item.material:
        if materiau == item.material:
            score += 3
            atouts.append(f"Matériau {materiau} comme demandé")
        else:
            score -= 3
            ecarts.append(f"{materiau or 'Matériau inconnu'} au lieu de {item.material} demandé")
    est_porte_fenetre = "porte-fenetre" in fold(produit["designation"])
    if item.type == "porte_fenetre":
        score += 2 if est_porte_fenetre else -2
        (atouts if est_porte_fenetre else ecarts).append(
            "Porte-fenêtre comme demandé" if est_porte_fenetre else "Fenêtre, pas une porte-fenêtre")
    elif item.type == "fenetre" and est_porte_fenetre:
        score -= 2
        ecarts.append("Porte-fenêtre, pas une fenêtre")
    vantaux = vantaux_produit(produit)
    if item.leaves and vantaux:
        if vantaux == item.leaves:
            score += 1
            atouts.append(f"{vantaux} vantail(aux) comme demandé")
        else:
            score -= 1
            ecarts.append(f"{vantaux} vantail(aux) au lieu de {item.leaves}")
    if item.motorisation and item.motorisation != "manuelle":
        motorisation = motorisation_produit(produit)
        if motorisation == item.motorisation:
            score += 2
            atouts.append(f"Motorisation {motorisation} comme demandé")
        else:
            score -= 2
            ecarts.append(f"Motorisation {motorisation or 'absente'} au lieu de {item.motorisation}")
    precisions = fold(" ".join(item.details + [item.description]))
    if any(mot in precisions for mot in fold(fournisseur).replace("/", " ").split() if len(mot) > 3):
        score += 1
        atouts.append(f"Marque demandée ({fournisseur})")
    texte_dim, proche = comparer_dimensions(item, produit)
    if texte_dim:
        score += 1 if proche else 0
        (atouts if proche else ecarts).append(texte_dim)
    return score, atouts, ecarts


def conditions_tva(produit_lu: dict, regles_categorie: list[dict], libelles: dict) -> list[str]:
    """Ce qu'il faut pour obtenir chaque taux, par priorité, indépendamment du chantier."""
    textes = []
    evaluations = {e["regle"]: e for e in produit_lu["evaluations"]}
    tva = sorted((r for r in regles_categorie if r["regle"].get("priorite")), key=lambda r: r["regle"]["priorite"])
    for rang, r in enumerate(tva):
        regle = r["regle"]
        sinon = "Sinon, " if rang else ""
        lien = " ou " if regle["logique_conditions"] == "OU" else " et "
        quand = lien.join(libelles.get(c["code"], c["code"]).lower() for c in r["conditions"])
        if regle.get("seuil") is not None:
            e = evaluations.get(regle["code"])
            if not e or e["statut"] == "non_conforme":
                textes.append(f"{sinon}pas de TVA réduite RGE ({regle['code']}) : mesure hors seuil")
                continue
            if e["statut"] == "indetermine":
                quand += f", et Sw {regle['operateur_sw']} {regle['seuil_sw']} (Sw inconnu, à demander au fournisseur)"
        textes.append(f"{sinon}TVA {regle['taux_tva_pct']:g} % ({regle['code']}) si {quand}")
    return textes


def conditions_accord(produit_lu: dict, aujourd_hui: date) -> list[str]:
    if produit_lu["fournisseur"].get("interne"):
        return ["Fabrication interne : pas d'accord nécessaire"]
    textes = []
    for a in (regles.etat_accord(a, aujourd_hui) for a in produit_lu["accords"]):
        if a["etat"] != "actif":
            textes.append(f"Hors accord : accord {a['fournisseur']} {a['etat']}")
            continue
        texte = (f"Accord {a['fournisseur']} actif, remise {a['remise_pct']:g} % "
                 "(non appliquée : inclusion dans le prix d'achat à valider)")
        if a["expire_sous_30_jours"]:
            texte += f", expire dans {a['jours_restants']} jours"
        textes.append(texte + (" · donnée de démo" if a["donnees_demo"] else ""))
    return textes or ["Hors accord : aucun accord-cadre"]


def chiffrer_candidat(item: Item, produit_lu: dict, ref_data: dict, contexte: dict, aujourd_hui: date,
                      libelles: dict, sw: float | None = None) -> dict:
    produit, categorie = produit_lu["produit"], produit_lu["categorie"]
    regles_categorie = ref_data["regles_par_categorie"].get(categorie, [])
    chantier = contexte | ({"depose_integrale": item.depose_integrale} if item.depose_integrale is not None else {})
    tva = regles.evaluer_tva(produit, categorie, regles_categorie,
                             {e["regle"]: e for e in produit_lu["evaluations"]}, chantier, sw)
    pose = regles.evaluer_majorations(produit, regles_categorie, chantier, categorie)
    quantite = item.quantity or 1
    produits_exact = dec(produit["prix_vente_base_ht"]) * dec(quantite)
    produits_ht = arrondi(produits_exact)
    total_ht = pose_ht = None
    if pose["statut"] == "determine":   # temps majoré exact × taux × quantité, sans arrondi intermédiaire
        temps_exact = dec(pose["temps_pose_base_h"]) * (1 + dec(pose["majoration_totale_pct"]) / 100)
        total_ht = arrondi(produits_exact + temps_exact * dec(produit["taux_horaire_pose_ht"]) * dec(quantite))
        pose_ht = arrondi(dec(total_ht) - dec(produits_ht))   # pour que produits + pose = montant affiché
    taux = tva["taux_tva_pct"] if tva["statut"] == "determine" else None
    # TVA de la ligne seule : indicative, pour comparer les candidats. Le total la recalcule par taux.
    montant_tva = arrondi(dec(total_ht) * dec(taux) / 100) if total_ht is not None and taux is not None else None
    score, atouts, ecarts = classer(item, produit_lu)
    return {
        "product_ref": produit["ref"], "label": produit["designation"], "category": categorie,
        "supplier": produit_lu["fournisseur"]["nom"], "score": score, "pros": atouts, "cons": ecarts,
        "conditions": conditions_tva(produit_lu, regles_categorie, libelles) + conditions_accord(produit_lu, aujourd_hui),
        "pricing": {
            "quantity": quantite, "unit_price_ht": produit["prix_vente_base_ht"], "products_ht": produits_ht,
            "labour_hours_per_unit": pose.get("temps_pose_total_h"), "labour_rate_ht": produit["taux_horaire_pose_ht"],
            "labour_ht": pose_ht, "amount_ht": total_ht, "tva_pct": taux, "tva_amount": montant_tva,
            "amount_ttc": arrondi(dec(total_ht) + dec(montant_tva)) if montant_tva is not None else None,
            "complete": montant_tva is not None,
        },
        "tva": {"status": tva["statut"], "rule_code": tva.get("regle") if tva["statut"] == "determine" else None,
                "mention": tva.get("mention_obligatoire"), "note": tva.get("consigne"), "sources": tva.get("sources") or []},
        "labour": {"status": pose["statut"], "base_hours": pose["temps_pose_base_h"],
                   "surcharge_pct": pose.get("majoration_totale_pct"), "note": pose.get("consigne")},
        "missing": tva.get("a_demander", []) + pose.get("a_demander", []),
        "sources": [s for s in (regles.source_classeur(produit["feuille"], produit["ligne"]),
                                regles.source_texte(produit_lu["source_catalogue"])) if s] + (tva.get("sources") or []),
    }


def marquer_avantages(candidats: list[dict]) -> None:
    """Atouts relatifs : le moins cher, la TVA la plus basse."""
    def meilleurs(cle) -> list[dict]:
        valeurs = [(cle(c), c) for c in candidats if cle(c) is not None]
        if len(valeurs) < 2:
            return []
        cible = min(v for v, _ in valeurs)
        if all(v == cible for v, _ in valeurs):
            return []
        return [c for v, c in valeurs if v == cible]
    for c in meilleurs(lambda c: c["pricing"]["amount_ht"] or c["pricing"]["products_ht"]):
        c["pros"].append("Le moins cher des candidats")
    for c in meilleurs(lambda c: c["pricing"]["tva_pct"]):
        c["pros"].append("TVA la plus basse des candidats")


# ---------- 3. Fiche complète ----------

def contexte_de(chantier: Chantier, aujourd_hui: date) -> tuple[dict, str | None]:
    """Informations connues du chantier, avec l'âge calculé depuis l'année de construction."""
    contexte = {k: v for k, v in chantier.model_dump().items() if k != "annee_construction" and v is not None}
    if chantier.age_logement_ans is not None:
        return contexte, f"{chantier.age_logement_ans:g} ans (donné par Bruno)"
    if chantier.annee_construction:
        contexte["age_logement_ans"] = aujourd_hui.year - chantier.annee_construction
        return contexte, f"construit en {chantier.annee_construction}"
    return contexte, None


def conditions_ligne(chantier: Chantier, override: Chantier) -> Chantier:
    """Conditions d'un ouvrage : celles du chantier, remplacées par celles propres à l'ouvrage."""
    propres = {k: v for k, v in override.model_dump().items() if v is not None}
    if "annee_construction" in propres and "age_logement_ans" not in propres:
        propres["age_logement_ans"] = None   # une autre année de construction remplace l'âge du chantier
    return chantier.model_copy(update=propres)


def chiffrer(extraction: Extraction, ref_data: dict, aujourd_hui: date, choix: dict[str, str] | None = None,
             depose_integrale: dict[str, bool] | None = None, sw: dict[str, float] | None = None) -> dict:
    """Fiche de pré-devis complète, sans LLM.

    choix : produit retenu par Bruno, par id d'ouvrage. depose_integrale : ses réponses par id
    d'ouvrage. sw : facteurs solaires qu'il a donnés, par référence de produit.
    """
    choix, depose_integrale, sw = choix or {}, depose_integrale or {}, sw or {}
    chantier = extraction.chantier
    contexte, brut_age = contexte_de(chantier, aujourd_hui)
    notes, alertes = [], []
    if chantier.age_logement_ans is None and chantier.annee_construction:
        notes.append(f"Âge du logement : {aujourd_hui.year} − {chantier.annee_construction} = "
                     f"{contexte['age_logement_ans']} ans (à la date du jour, voir Q12)")
    libelles = {}
    for regles_cat in ref_data["regles_par_categorie"].values():
        for r in regles_cat:
            libelles |= {c["code"]: c["libelle"] for c in r["conditions"]}

    lignes, manques, vus = [], {}, set()
    for rang, item in enumerate(extraction.items, start=1):
        if item.id in vus:   # ligne dupliquée par le front : nouvel id, sans reprendre les réponses de l'autre
            item = item.model_copy(update={"id": nouvel_id()})
        vus.add(item.id)
        cle_ligne = item.id
        if cle_ligne in depose_integrale:
            item = item.model_copy(update={"depose_integrale": depose_integrale[cle_ligne]})
        contexte_ligne, _ = contexte_de(conditions_ligne(chantier, item.chantier_override), aujourd_hui)
        categories = CATEGORIES_PAR_TYPE[item.type]
        candidats = [chiffrer_candidat(item, p, ref_data, contexte_ligne, aujourd_hui, libelles,
                                       sw.get(p["produit"]["ref"]))
                     for p in ref_data["produits"] if p["categorie"] in categories]
        candidats.sort(key=lambda c: (-c["score"], c["pricing"]["amount_ht"] or c["pricing"]["products_ht"]))
        marquer_avantages(candidats)
        refs = [c["product_ref"] for c in candidats]
        if cle_ligne in choix and choix[cle_ligne] not in refs:
            alertes.append(alerte("attention", "choix_ignore",
                                  f"Ligne {rang} : « {choix[cle_ligne]} » n'est pas un candidat, choix ignoré."))
        retenu = choix.get(cle_ligne) if choix.get(cle_ligne) in refs else (refs[0] if refs else None)
        candidat = next((c for c in candidats if c["product_ref"] == retenu), None)
        if not candidats:
            alertes.append(alerte("bloquant", "aucun_produit",
                                  f"Ligne {rang} ({item.description}) : aucun produit de ce type au catalogue, "
                                  "à chiffrer par Bruno."))
        if not item.quantity:
            alertes.append(alerte("attention", "quantite_inconnue",
                                  f"Ligne {rang} ({item.description}) : quantité non précisée, 1 retenu."))
        for m in (candidat or {}).get("missing", []):
            # La dépose se répond par ligne, le Sw par produit, le reste pour tout le chantier.
            cle = m["information"] + {"depose_integrale": f"#{cle_ligne}", "sw": f"#{retenu}"}.get(m["information"], "")
            portee = {"depose_integrale": "line", "sw": "product"}.get(m["information"], "chantier")
            manques.setdefault(cle, m | {"scope": portee, "lines": [],
                                         "product_ref": retenu if m["information"] == "sw" else None})
            manques[cle]["lines"].append(cle_ligne)
        lignes.append({
            "id": cle_ligne, "rank": rang, "label": item.description, "room": item.room, "type": item.type,
            "chantier_override": {k: v for k, v in item.chantier_override.model_dump().items() if v is not None},
            "quantity": connu(item.quantity, "quantite"),
            "selected_ref": retenu, "selected_by": "bruno" if retenu and choix.get(cle_ligne) == retenu else "proposition",
            "amount_ht": candidat["pricing"]["amount_ht"] if candidat else None,
            "candidates": candidats,
        })

    retenus = [next(c for c in l["candidates"] if c["product_ref"] == l["selected_ref"]) for l in lignes if l["selected_ref"]]
    complet = (bool(retenus) and len(retenus) == len(lignes) and all(c["pricing"]["complete"] for c in retenus)
               and all(l["quantity"]["value"] is not None for l in lignes))   # quantité supposée : pas de total
    somme = lambda valeurs: arrondi(sum((dec(v) for v in valeurs), dec(0)))
    ht_par_taux: dict[float, list[float]] = {}
    for c in retenus:
        if c["pricing"]["complete"]:
            ht_par_taux.setdefault(c["pricing"]["tva_pct"], []).append(c["pricing"]["amount_ht"])
    total_ht = somme(c["pricing"]["amount_ht"] or 0 for c in retenus)
    tva_par_taux = [{"rate_pct": t, "base_ht": somme(ht), "amount": arrondi(sum(map(dec, ht), dec(0)) * dec(t) / 100)}
                    for t, ht in sorted(ht_par_taux.items())]
    total_tva = somme(t["amount"] for t in tva_par_taux)
    return {
        "status": "brouillon", "validated": False,
        "warning": "Pré-devis à valider par Bruno : aucun prix ne part chez un client sans sa validation.",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "client": connu(extraction.client, "client"),
        "chantier": {
            "age_logement_ans": connu(contexte.get("age_logement_ans"), "age_logement_ans", brut_age),
            "local_professionnel": connu(chantier.local_professionnel, "local_professionnel"),
            "etage_sans_ascenseur": connu(chantier.etage_sans_ascenseur, "etage_sans_ascenseur"),
            "hyper_centre_abf": connu(chantier.hyper_centre_abf, "hyper_centre_abf"),
        },
        "notes": notes, "lines": lignes,
        "totals": {
            "complete": complet,
            "amount_ht": total_ht if complet else None,
            "tva_by_rate": tva_par_taux if complet else [],
            "tva_amount": total_tva if complet else None,
            "amount_ttc": somme([total_ht, total_tva]) if complet else None,
            "products_ht_without_labour": None if complet else somme(c["pricing"]["products_ht"] for c in retenus),
            "note": None if complet else ("Totaux incomplets : répondre aux questions et choisir les produits "
                                          "manquants. products_ht_without_labour ne compte ni la pose ni la TVA."),
        },
        "missing": list(manques.values()),
        "to_clarify": extraction.to_clarify, "off_quote": extraction.off_quote,
        "alerts": alertes,
        # Extraction à renvoyer à /recalcul, avec l'id définitif de chaque ouvrage.
        "extraction": extraction.model_copy(update={"items": [it.model_copy(update={"id": l["id"]})
                                                              for it, l in zip(extraction.items, lignes)]}).model_dump(),
    }


def tva_du_devis(fiche: dict) -> dict | None:
    """Taux du devis entier : celui de toutes ses lignes, s'il est connu partout et le même partout.

    Un ticket ne garde qu'un taux : un devis à plusieurs taux reste à trancher par Bruno
    (docs/api_contrat.md, remarques de Noah).
    """
    tvas = [(c["pricing"]["tva_pct"], c["tva"]) for l in fiche["lines"] for c in l["candidates"]
            if c["product_ref"] == l["selected_ref"]]
    taux = {t for t, _ in tvas}
    if len(tvas) != len(fiche["lines"]) or len(taux) != 1 or None in taux:
        return None
    joindre = lambda textes: " ; ".join(dict.fromkeys(t for t in textes if t)) or None
    return {"rate_pct": taux.pop(), "rule_code": joindre(t["rule_code"] for _, t in tvas),
            "mention": joindre(t["mention"] for _, t in tvas),
            "source": joindre(s["label"] for _, t in tvas for s in t["sources"])}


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
