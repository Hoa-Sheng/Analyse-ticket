"""Chronomètre du pré-devis, partie machine : temps entre les notes collées et la fiche chiffrée.

Pour chaque note de chantier, mesure séparément l'extraction (appel au LLM) et le chiffrage (code,
c'est aussi le temps d'un recalcul), et compte ce qui reste à faire pour Bruno : lignes sans
montant, questions posées, points à clarifier. La partie humaine (relire, répondre, valider)
se chronomètre à la main : voir docs/mesures/protocole_chrono_pre_devis.md.

Usage (depuis backend/) :
    python eval/chrono_pre_devis.py                     # les 4 notes du pack, 3 passages chacune
    python eval/chrono_pre_devis.py --repetitions 1 chemin/vers/note.txt
Sortie : docs/mesures/chrono_pre_devis_<date>_<heure>.json et .md
"""
import argparse
import json
import logging
import statistics
import sys
import time
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from banc_questions import ROOT, SORTIE, Compteur  # noqa: E402
from app.services import llm  # noqa: E402
from app.services.graph import Graphe  # noqa: E402
from app.services.pre_devis import ExtractionInvalide, chiffrer, extraire  # noqa: E402

NOTES = ROOT / "data" / "input_data" / "3-Donnees-Ateliers-Michel-FICTIF" / "05-Notes-de-chantier"
DATE_REFERENCE = date(2026, 12, 17)
REFERENCE_MANUELLE_MIN = 75   # temps déclaré par Bruno pour un devis fait à la main (kit pédagogique)

log = logging.getLogger("chrono")


def mesurer(notes: str, client: llm.LLMClient, ref_data: dict) -> dict:
    compteur = Compteur(client)
    debut = time.perf_counter()
    try:
        extraction = extraire(notes, compteur)
    except (ExtractionInvalide, llm.AllProvidersFailed) as erreur:
        return {"erreur": str(erreur), "extraction_s": round(time.perf_counter() - debut, 1),
                "jetons": compteur.jetons["total_tokens"]}
    milieu = time.perf_counter()
    fiche = chiffrer(extraction, ref_data, DATE_REFERENCE)
    fin = time.perf_counter()
    lignes = fiche["lines"]
    return {
        "erreur": None,
        "extraction_s": round(milieu - debut, 1),
        "chiffrage_ms": round((fin - milieu) * 1000, 1),
        "total_s": round(fin - debut, 1),
        "jetons": compteur.jetons["total_tokens"],
        "lignes": len(lignes),
        "lignes_chiffrees": sum(1 for l in lignes if l["amount_ht"] is not None),
        "questions_a_bruno": len(fiche["missing"]),
        "a_clarifier": len(fiche["to_clarify"]),
        "hors_devis": len(fiche["off_quote"]),
        "totaux_complets": fiche["totals"]["complete"],
        "montant_ht": fiche["totals"]["amount_ht"],
        "questions": [m.get("question") for m in fiche["missing"]],
    }


def rapport_markdown(meta: dict, mesures: list[dict]) -> str:
    l = [f"# Chronomètre du pré-devis, partie machine : {meta['date']}", "",
         f"Modèle : {meta['modele']}. {meta['repetitions']} passage(s) par note. Date de référence : {DATE_REFERENCE}.",
         f"Référence manuelle : {REFERENCE_MANUELLE_MIN} min par devis (déclaré par Bruno, kit pédagogique, non mesuré par nous).",
         "Ce temps machine ne remplace pas le chronométrage humain (relecture, réponses, validation) : "
         "voir `protocole_chrono_pre_devis.md`.", "",
         "| Note | Passage | Extraction LLM | Chiffrage | Total | Jetons | Lignes chiffrées | Questions à Bruno | À clarifier | Totaux complets |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for m in mesures:
        if m["erreur"]:
            l.append(f"| {m['note']} | {m['passage']} | erreur : {m['erreur'][:80]} | | | | | | | |")
            continue
        l.append(f"| {m['note']} | {m['passage']} | {m['extraction_s']} s | {m['chiffrage_ms']} ms | {m['total_s']} s | "
                 f"{m['jetons']} | {m['lignes_chiffrees']}/{m['lignes']} | {m['questions_a_bruno']} | {m['a_clarifier']} | "
                 f"{'oui' if m['totaux_complets'] else 'non'} |")
    ok = [m for m in mesures if not m["erreur"]]
    if ok:
        totaux = [m["total_s"] for m in ok]
        l += ["", "## Synthèse", "",
              f"- Passages réussis : {len(ok)}/{len(mesures)}.",
              f"- Notes → fiche chiffrée : médiane {statistics.median(totaux)} s, de {min(totaux)} à {max(totaux)} s.",
              f"- Recalcul (chiffrage seul) : médiane {statistics.median(m['chiffrage_ms'] for m in ok)} ms.",
              f"- Questions laissées à Bruno : médiane {statistics.median(m['questions_a_bruno'] for m in ok)} par fiche.",
              "", "## Questions posées à Bruno (premier passage de chaque note)", ""]
        for note in dict.fromkeys(m["note"] for m in ok):
            premier = next(m for m in ok if m["note"] == note)
            l.append(f"- **{note}** : " + ("; ".join(q for q in premier["questions"] if q) or "aucune"))
    return "\n".join(l) + "\n"


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("notes", nargs="*", type=Path, help="fichiers de notes (défaut : les 4 notes du pack)")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--pause", type=float, default=20, help="secondes entre deux passages (défaut 20)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for bruyant in ("neo4j", "app.services.llm"):
        logging.getLogger(bruyant).setLevel(logging.WARNING)

    fichiers = args.notes or sorted(NOTES.glob("note_*.txt"))
    client = llm.client_from_env()
    graphe = Graphe.depuis_env()
    try:
        ref_data = graphe.referentiel()
    finally:
        graphe.close()

    mesures = []
    for fichier in fichiers:
        notes = fichier.read_text(encoding="utf-8")
        for passage in range(1, args.repetitions + 1):
            if mesures and args.pause:
                time.sleep(args.pause)   # quota de jetons par minute des offres gratuites
            m = {"note": fichier.name, "passage": passage, **mesurer(notes, client, ref_data)}
            log.info("%s #%d  %s", fichier.name, passage, m["erreur"] or
                     f"{m['total_s']} s, {m['lignes_chiffrees']}/{m['lignes']} lignes chiffrées, "
                     f"{m['questions_a_bruno']} question(s)")
            mesures.append(m)

    maintenant = datetime.now()
    meta = {"date": maintenant.strftime("%Y-%m-%d %H:%M"), "repetitions": args.repetitions,
            "modele": ", ".join(f"{p.name}/{p.model}" for p in client.providers)}
    SORTIE.mkdir(parents=True, exist_ok=True)
    base = SORTIE / f"chrono_pre_devis_{maintenant:%Y-%m-%d_%H%M}"
    base.with_suffix(".json").write_text(json.dumps({"meta": meta, "mesures": mesures}, ensure_ascii=False,
                                                    indent=2, default=str), encoding="utf-8")
    base.with_suffix(".md").write_text(rapport_markdown(meta, mesures), encoding="utf-8")
    log.info("Rapport : %s.md", base.relative_to(ROOT))


if __name__ == "__main__":
    main()
