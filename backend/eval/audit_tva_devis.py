"""Audit de la TVA des anciens devis : ce que les règles du graphe disent des taux choisis à la main.

Pour chaque devis (suivi des devis 2026 et 5 devis PDF), chaque ouvrage est rattaché à sa
catégorie du catalogue. On cherche alors quels taux les règles du graphe permettent, pour un
produit quelconque de cette catégorie et sous toutes les hypothèses de chantier (logement de
plus ou de moins de 2 ans, habitation ou local professionnel, Sw connu ou non). Le taux du
devis est classé :
- absent : pas de taux, ou « ? » ;
- sans règle : un ouvrage n'a rien d'équivalent au catalogue (volet battant), aucun taux justifiable ;
- non prévu : sous aucune hypothèse, un produit de la catégorie n'a ce taux avec les règles du graphe.
  Exemple : 10 % sur une porte d'entrée, alors que toutes celles du catalogue sont RGE (5,5 %).
  Dépend du catalogue et de l'ordre des règles (ontologie §5.2, Q5, à valider par Bruno) ;
- non résidentiel : 5,5 % ou 10 % pour un client qui n'est pas un logement (mairie) ;
- à justifier : le taux est possible, mais repose sur des informations que le devis n'écrit pas
  (âge du logement, usage d'habitation, Sw du produit). L'application poserait ces questions.
Le tout sans LLM : rejouable à l'identique.

Usage (depuis backend/) : python eval/audit_tva_devis.py
Sortie : docs/mesures/audit_tva_devis_<date>_<heure>.json et .md
"""
import itertools
import json
import logging
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]   # eval/, backend/

from app.services import regles
from app.services.graph import Graphe
from banc_questions import ROOT, SORTIE, normaliser

sys.path.insert(0, str(ROOT / "ingestion"))
import import_sources

log = logging.getLogger("audit")

# Ouvrage du devis (texte normalisé) -> catégorie du catalogue. None : rien d'équivalent au catalogue.
CATEGORIES = [
    ("porte-fenetre pvc", "Fenêtres PVC"), ("fenetre pvc", "Fenêtres PVC"), ("fenetre alu", "Fenêtres Alu"),
    ("fenetre bois", "Fenêtres Bois"), ("baie", "Baies Vitrées"), ("porte d'entree", "Portes d'entrée"),
    ("volet roulant", "Volets Roulants"), ("volet battant", None), ("dressing", "Agencement sur mesure"),
    ("biblio", "Agencement sur mesure"),
]
NON_RESIDENTIEL = ["mairie"]   # clients qui ne sont pas un logement ; une SCI ou une copro peut l'être
HYPOTHESES = [dict(zip(("age_logement_ans", "local_professionnel"), h)) | {"_sw": sw}
              for h in itertools.product((1, 10), (False, True)) for sw in (None, 0.2, 0.4)]


def taux_du_devis(brut) -> float | None:
    """« 5,5 RGE », « 5.5% », « 10 », 20 -> nombre ; vide ou « ? » -> None."""
    m = re.search(r"\d+(?:[.,]\d+)?", str(brut or ""))
    return float(m.group().replace(",", ".")) if m else None


def categorie(ouvrage: str) -> tuple[bool, str | None]:
    texte = normaliser(ouvrage).replace("\u2019", "'")
    for motif, cat in CATEGORIES:
        if motif in texte:
            return True, cat
    return False, None


def taux_possibles(ref_data: dict) -> dict[str, dict[float, set[str]]]:
    """Catégorie -> taux atteignable -> règles qui le donnent, sur tous les produits et hypothèses."""
    possibles: dict[str, dict[float, set[str]]] = defaultdict(lambda: defaultdict(set))
    for lu in ref_data["produits"]:
        cat = lu["categorie"]
        evaluations = {e["regle"]: e for e in lu["evaluations"]}
        for h in HYPOTHESES:
            chantier = {k: v for k, v in h.items() if not k.startswith("_")}
            r = regles.evaluer_tva(lu["produit"], cat, ref_data["regles_par_categorie"].get(cat, []),
                                   evaluations, chantier, h["_sw"])
            if r["taux_tva_pct"] is not None:
                possibles[cat][float(r["taux_tva_pct"])].add(r["regle"])
    return possibles


def auditer(devis: dict, possibles: dict) -> dict:
    taux = devis["taux"]
    constats, regles_utiles, sans_regle = [], set(), False
    for ouvrage in devis["ouvrages"]:
        reconnu, cat = categorie(ouvrage)
        if not reconnu or cat is None:
            sans_regle = True
            constats.append(f"« {ouvrage} » : rien d'équivalent au catalogue")
        elif taux is not None and taux not in possibles[cat]:
            constats.append(f"« {ouvrage} » : {taux:g} % non prévu (possibles : "
                            + ", ".join(f"{t:g} %" for t in sorted(possibles[cat])) + ")")
        elif taux is not None:
            regles_utiles |= possibles[cat][taux]
    if taux is None:
        verdict = "absent"
    elif sans_regle:
        verdict = "sans_regle"
    elif constats:
        verdict = "non_prevu"
    elif taux < 20 and any(m in normaliser(devis["client"] or "") for m in NON_RESIDENTIEL):
        verdict = "non_residentiel"
    else:
        verdict = "a_justifier"
    a_fournir = []
    if taux is not None and taux < 20:
        a_fournir += ["âge du logement", "usage d'habitation"]
    if "RGE-FEN-01" in regles_utiles and taux == 5.5:
        a_fournir.append("Sw du produit")
    return {**devis, "verdict": verdict, "constats": constats, "regles_possibles": sorted(regles_utiles),
            "a_fournir": a_fournir}


def lire_devis() -> list[dict]:
    devis = []
    for l in import_sources.import_sheet("SUIVI DEVIS*.xlsx", "suivi devis 2026 (vrai)")["donnees"]:
        if not l.get("objet") and not l.get("N°"):
            continue
        remarque = str(l.get("remarque") or "")
        devis.append({"source": f"suivi, ligne {l['_source'].get('ligne')}", "numero": l.get("N°"),
                      "client": l.get("client"), "taux_brut": l.get("TVA?"), "taux": taux_du_devis(l.get("TVA?")),
                      "ouvrages": [o.strip() for o in str(l.get("objet") or "").split(",") if o.strip()],
                      "attestation": None, "doublon": "doublon" in normaliser(remarque), "ecart_ttc": None})
    for d in import_sources.import_devis_pdf()["donnees"]:
        devis.append({"source": d["_source"]["fichier"], "numero": d["numero"], "client": d["client"],
                      "taux_brut": d["taux_tva_pct"], "taux": taux_du_devis(d["taux_tva_pct"]),
                      "ouvrages": [l["designation"] for l in d["lignes"] if l["type_ligne"] == "ouvrage"],
                      "attestation": d["attestation_tva"], "doublon": False, "ecart_ttc": d["ecart_ttc"]})
    return devis


def incoherences_client(resultats: list[dict]) -> list[str]:
    """Même client, même catégorie d'ouvrage, taux différents : le logement n'a pas changé d'âge."""
    taux = defaultdict(set)
    for r in resultats:
        for ouvrage in r["ouvrages"]:
            _, cat = categorie(ouvrage)
            if cat and r["taux"] is not None:
                taux[(r["client"], cat)].add(r["taux"])
    return [f"{client} : {cat} à " + ", ".join(f"{t:g} %" for t in sorted(t_))
            for (client, cat), t_ in sorted(taux.items(), key=lambda x: (str(x[0][0]), x[0][1])) if len(t_) > 1]


LIBELLES = {"absent": "Taux absent", "sans_regle": "Ouvrage sans équivalent au catalogue",
            "non_prevu": "Taux non prévu par les règles pour les produits du catalogue",
            "non_residentiel": "5,5 ou 10 % pour un client a priori non résidentiel (mairie)",
            "a_justifier": "Taux possible, mais conditions non écrites dans le devis"}


def rapport_markdown(meta: dict, resultats: list[dict], incoherences: list[str]) -> str:
    total = len(resultats)
    compte = Counter(r["verdict"] for r in resultats)
    l = [f"# Audit de la TVA des anciens devis : {meta['date']}", "",
         (f"{total} devis lus : {meta['suivi']} lignes du suivi des devis 2026 et {meta['pdf']} devis PDF. "
           "Règles du graphe, sans LLM. Hypothèses de chantier essayées : logement de 1 ou 10 ans, habitation ou "
          "local professionnel, Sw inconnu, 0,2 ou 0,4. Un ouvrage est rattaché à une catégorie du catalogue, "
          "pas à un produit précis (correspondances à valider, ontologie §2.2). « Non prévu » dépend du catalogue "
          "et de l'ordre des règles (Q5, à valider par Bruno) : c'est un écart à vérifier, pas une erreur prouvée."), "",
         "## Synthèse", "", "| Verdict | Devis | Part |", "|---|---|---|"]
    for v, libelle in LIBELLES.items():
        l.append(f"| {libelle} | {compte[v]} | {compte[v] / total:.0%} |")
    a55 = [r for r in resultats if r["taux"] == 5.5]
    l += ["", (f"- Devis à 5,5 % : {len(a55)}. Attestation « NON FOURNIE » : "
               f"{sum(1 for r in a55 if r['attestation'] == 'NON FOURNIE')} ; attestation inconnue (suivi) : "
               f"{sum(1 for r in a55 if r['attestation'] is None)}."),
          f"- Devis marqués « doublon » dans le suivi : {sum(1 for r in resultats if r['doublon'])} (gardés, pas fusionnés).",
          (f"- Même client et même catégorie d'ouvrage avec des taux différents : {len(incoherences)} cas, à vérifier "
           "(un client peut avoir plusieurs chantiers, et le Sw distingue deux fenêtres)."),
          "- Écart de TTC dans les PDF : " + (", ".join(f"{r['numero']} ({r['ecart_ttc']} €)" for r in resultats
                                                     if r["ecart_ttc"] is not None and float(r["ecart_ttc"])) or "aucun") + ".",
          "", ("Par construction de l'application, le taux est calculé par ces mêmes règles : quand une information "
               "manque (âge du logement, usage, Sw), la fiche pose la question au lieu de donner un taux. Aucun des "
               "devis ci-dessus ne sortirait avec un taux que les informations du devis ne justifient pas."), "",
          "## Taux différents pour un même client (à vérifier)", ""]
    l += [f"- {i}" for i in incoherences] or ["- aucun"]
    l += ["", "## Devis sans taux justifiable en l'état", "",
          "| Source | N° | Client | TVA saisie | Verdict | Constats |", "|---|---|---|---|---|---|"]
    for r in resultats:
        if r["verdict"] != "a_justifier":
            l.append(f"| {r['source']} | {r['numero'] or ''} | {r['client'] or ''} | {r['taux_brut'] or ''} | "
                     f"{LIBELLES[r['verdict']]} | {'; '.join(r['constats'])} |")
    return "\n".join(l) + "\n"


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("neo4j").setLevel(logging.WARNING)
    graphe = Graphe.depuis_env()
    try:
        possibles = taux_possibles(graphe.referentiel())
    finally:
        graphe.close()
    devis = lire_devis()
    resultats = [auditer(d, possibles) for d in devis]
    incoherences = incoherences_client(resultats)

    maintenant = datetime.now()
    meta = {"date": maintenant.strftime("%Y-%m-%d %H:%M"),
            "suivi": sum(1 for d in devis if d["source"].startswith("suivi")),
            "pdf": sum(1 for d in devis if not d["source"].startswith("suivi")),
            "taux_possibles": {c: {f"{t:g}": sorted(r) for t, r in sorted(p.items())} for c, p in possibles.items()},
            "synthese": dict(Counter(r["verdict"] for r in resultats))}
    SORTIE.mkdir(parents=True, exist_ok=True)
    base = SORTIE / f"audit_tva_devis_{maintenant:%Y-%m-%d_%H%M}"
    base.with_suffix(".json").write_text(json.dumps({"meta": meta, "incoherences_client": incoherences,
                                                     "devis": resultats}, ensure_ascii=False, indent=2,
                                                    default=str), encoding="utf-8")
    base.with_suffix(".md").write_text(rapport_markdown(meta, resultats, incoherences), encoding="utf-8")
    log.info("%s ; rapport : %s.md", meta["synthese"], base.relative_to(ROOT))


if __name__ == "__main__":
    main()
