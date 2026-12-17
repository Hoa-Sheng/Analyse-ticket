"""Banc des 10 questions de Bruno : copilote (graphe + outils) contre tableur collé dans le prompt.

Le kit demande de « vérifier sur 10 questions de Bruno que le copilote répond juste et cite sa
source mieux qu'avec le tableur collé dans un prompt ». Pour chaque question de
eval/questions_bruno.json, deux modes avec le même LLM, à température 0 :
- graphe : l'agent de l'application (app.services.agent.repondre), qui appelle les outils du graphe ;
- tableur : un seul appel, sans outil, avec les trois feuilles du classeur dans le prompt.

La notation automatique (faits attendus, sources citées, motifs interdits) est une aide à la
relecture : le verdict final se donne en relisant les réponses, écrites en entier dans le rapport.

Usage (depuis backend/) :
    python eval/banc_questions.py                 # les 10 questions, les deux modes
    python eval/banc_questions.py --modes tableur --questions Q1 Q10
    python eval/banc_questions.py --jeu eval/questions_pieges.json
    python eval/banc_questions.py --renoter docs/mesures/banc_questions_<...>.json   # sans LLM
Sortie : docs/mesures/banc_questions_<date>_<heure>.json et .md
Prérequis : .env (LLM et Neo4j, voir .env.example) et data/extracted/referentiel.json.
"""
import argparse
import json
import logging
import re
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.services import llm  # noqa: E402
from app.services.agent import repondre  # noqa: E402
from app.services.assistant import sources_des_outils  # noqa: E402
from app.services.graph import Graphe  # noqa: E402

ROOT = BACKEND.parent
QUESTIONS = Path(__file__).resolve().parent / "questions_bruno.json"
PROMPT_TABLEUR = Path(__file__).resolve().parent / "prompt_tableur.md"
CLASSEUR = ROOT / "data" / "extracted" / "referentiel.json"
SORTIE = ROOT / "docs" / "mesures"
MODES = ("graphe", "tableur")

log = logging.getLogger("banc")


# ---------- Notation ----------

def normaliser(texte: str) -> str:
    """Minuscules, sans accents ni tirets typographiques, espaces réduits, virgule décimale -> point."""
    texte = re.sub("[\u2010-\u2015\u2212]", "-", texte)   # le LLM écrit souvent RGE‑PORTE‑03 avec U+2011
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    texte = re.sub(r"(\d),(\d)", r"\1.\2", texte)
    return re.sub(r"\s+", " ", texte)


def source_citee(source: dict, texte: str) -> bool:
    """Feuille (et ligne si donnée) ou texte de la source présents dans la réponse normalisée."""
    if "texte" in source:
        return normaliser(source["texte"]) in texte
    feuille = normaliser(source["feuille"]).replace("_", "[_ ]?")
    if not re.search(feuille, texte):
        return False
    if "ligne" not in source:
        return True
    # « ligne 4 », « l. 4 », « lignes 2, 3, 4, 5 », « lignes 2 à 5 » : le numéro dans la liste suffit
    liste = r"(?:\d+\s*(?:,|;|et|a|-)\s*)*"
    return re.search(rf"(ligne|lignes|l\.|row)\s*{liste}{source['ligne']}\b", texte) is not None


def noter(question: dict, reponse: str) -> dict:
    texte = normaliser(reponse)
    faits = [any(re.search(m, texte) for m in groupe) for groupe in question["faits"]]
    sources = [source_citee(s, texte) for s in question["sources"]]
    interdits = [m for m in question["interdits"] if re.search(m, texte)]
    return {
        "faits_trouves": sum(faits), "faits_attendus": len(faits),
        "faits_manquants": [g[0] for g, ok in zip(question["faits"], faits) if not ok],
        "sources_citees": sum(sources), "sources_attendues": len(sources),
        "sources_manquantes": [s for s, ok in zip(question["sources"], sources) if not ok],
        "interdits_trouves": interdits,
    }


# ---------- Exécution ----------

@dataclass
class Compteur:
    """Enveloppe du client LLM qui compte les appels et additionne les jetons consommés."""
    client: llm.LLMClient
    appels: int = 0
    jetons: dict = field(default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})

    def chat(self, messages, **kwargs) -> llm.Reply:
        reply = self.client.chat(messages, **kwargs)
        self.appels += 1
        for cle in self.jetons:
            self.jetons[cle] += (reply.usage or {}).get(cle) or 0
        return reply


def classeur_en_texte(chemin: Path = CLASSEUR) -> str:
    """Les trois feuilles du classeur, en tableaux Markdown avec le numéro de ligne Excel."""
    donnees = json.loads(chemin.read_text(encoding="utf-8"))["donnees"]
    blocs = []
    for lignes in donnees.values():
        colonnes = [c for c in lignes[0] if c != "_source"]
        tableau = [f"### Feuille {lignes[0]['_source']['feuille']}", "",
                   "| Ligne | " + " | ".join(colonnes) + " |", "|---" * (len(colonnes) + 1) + "|"]
        for ligne in lignes:
            valeurs = [str(ligne.get(c) or "").replace("|", "/") for c in colonnes]
            tableau.append(f"| {ligne['_source']['ligne']} | " + " | ".join(valeurs) + " |")
        blocs.append("\n".join(tableau))
    return "\n\n".join(blocs)


def prompt_tableur(aujourd_hui: date) -> str:
    return (PROMPT_TABLEUR.read_text(encoding="utf-8")
            .replace("{date_du_jour}", aujourd_hui.isoformat())
            .replace("{classeur}", classeur_en_texte()))


def poser(mode: str, question: str, compteur: Compteur, graphe: Graphe | None, aujourd_hui: date) -> dict:
    if mode == "graphe":
        reponse = repondre(question, compteur, graphe)
        return {"reponse": reponse.texte, "fournisseur": reponse.fournisseur,
                "outils": [{"outil": a["outil"], "arguments": a["arguments"]} for a in reponse.outils],
                "sources_structurees": [s["label"] for s in sources_des_outils(reponse.outils)]}
    messages = [{"role": "system", "content": prompt_tableur(aujourd_hui)}, {"role": "user", "content": question}]
    reply = compteur.chat(messages)
    return {"reponse": reply.content or "", "fournisseur": reply.provider, "outils": [], "sources_structurees": []}


def executer(questions: list[dict], modes: list[str], pause_s: float, client: llm.LLMClient,
             graphe: Graphe | None, aujourd_hui: date) -> list[dict]:
    resultats = []
    for i, q in enumerate(questions):
        for j, mode in enumerate(modes):
            if (i, j) != (0, 0) and pause_s:
                time.sleep(pause_s)   # quota de jetons par minute des offres gratuites
            compteur = Compteur(client)
            debut = time.monotonic()
            try:
                sortie, erreur = poser(mode, q["question"], compteur, graphe, aujourd_hui), None
            except llm.AllProvidersFailed as echec:
                sortie, erreur = {"reponse": "", "fournisseur": None, "outils": [], "sources_structurees": []}, str(echec)
            duree = round(time.monotonic() - debut, 1)
            note = noter(q, sortie["reponse"])
            log.info("%s %-7s %5.1f s  faits %d/%d  sources %d/%d%s", q["id"], mode, duree,
                     note["faits_trouves"], note["faits_attendus"], note["sources_citees"],
                     note["sources_attendues"], f"  ERREUR {erreur}" if erreur else "")
            resultats.append({"id": q["id"], "mode": mode, "duree_s": duree, "appels_llm": compteur.appels,
                              "jetons": compteur.jetons, "erreur": erreur, **sortie, "note": note})
    return resultats


# ---------- Rapport ----------

def juste(note: dict) -> bool:
    """Juste selon la notation automatique : tous les faits attendus et aucun motif interdit."""
    return note["faits_trouves"] == note["faits_attendus"] and not note["interdits_trouves"]


def synthese(resultats: list[dict], mode: str) -> dict:
    lignes = [r for r in resultats if r["mode"] == mode]
    total = lambda cle: sum(r["note"][cle] for r in lignes)  # noqa: E731
    return {
        "questions": len(lignes), "erreurs": sum(1 for r in lignes if r["erreur"]),
        "faits": f"{total('faits_trouves')}/{total('faits_attendus')}",
        "reponses_justes": sum(1 for r in lignes if juste(r["note"])),
        "sources": f"{total('sources_citees')}/{total('sources_attendues')}",
        "interdits": sum(len(r["note"]["interdits_trouves"]) for r in lignes),
        "jetons_moyens": round(sum(r["jetons"]["total_tokens"] for r in lignes) / max(len(lignes), 1)),
        "duree_moyenne_s": round(sum(r["duree_s"] for r in lignes) / max(len(lignes), 1), 1),
    }


def rapport_markdown(meta: dict, questions: list[dict], resultats: list[dict]) -> str:
    modes = meta["modes"]
    l = [f"# Banc {meta.get('jeu', 'questions_bruno')} : {meta['date']}", "",
         f"Modèle : {meta['modele']}. Température 0. Date de référence des questions : {meta['date_reference']}.",
         "Notation automatique : aide à la relecture, pas un verdict. « Juste (auto) » : tous les faits attendus et aucun "
         "motif interdit. Colonne « Verdict » à remplir après relecture.", "",
         "## Synthèse", "",
         "| Mode | Justes (auto) | Faits trouvés | Sources citées | Motifs interdits | Jetons moyens | Durée moyenne | Erreurs |",
         "|---|---|---|---|---|---|---|---|"]
    for mode in modes:
        s = synthese(resultats, mode)
        l.append(f"| {mode} | {s['reponses_justes']}/{s['questions']} | {s['faits']} | {s['sources']} | "
                 f"{s['interdits']} | {s['jetons_moyens']} | {s['duree_moyenne_s']} s | {s['erreurs']} |")
    l += ["", "## Par question", "",
          "| Question | Mode | Juste (auto) | Faits | Sources | Interdits | Jetons | Durée | Verdict |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in resultats:
        n = r["note"]
        l.append(f"| {r['id']} | {r['mode']} | {'oui' if juste(n) else 'non'} | {n['faits_trouves']}/{n['faits_attendus']} | "
                 f"{n['sources_citees']}/{n['sources_attendues']} | {', '.join(f'`{m}`' for m in n['interdits_trouves']) or '-'} | "
                 f"{r['jetons']['total_tokens']} | {r['duree_s']} s |  |")
    l += ["", "## Réponses", ""]
    par_id = {q["id"]: q for q in questions}
    for qid in dict.fromkeys(r["id"] for r in resultats):
        q = par_id[qid]
        l += [f"### {qid}. {q['question']}", "", f"**Attendu** : {q['attendu']}", ""]
        for r in (r for r in resultats if r["id"] == qid):
            n = r["note"]
            l.append(f"**{r['mode']}**" + (f" (erreur : {r['erreur']})" if r["erreur"] else ""))
            l += ["", "> " + (r["reponse"].strip() or "(vide)").replace("\n", "\n> "), ""]
            if n["faits_manquants"]:
                l.append(f"- Faits manquants : {', '.join(f'`{m}`' for m in n['faits_manquants'])}")
            if n["sources_manquantes"]:
                l.append("- Sources manquantes : " + ", ".join(
                    s.get("texte") or f"{s['feuille']}" + (f", ligne {s['ligne']}" if "ligne" in s else "")
                    for s in n["sources_manquantes"]))
            if r["outils"]:
                l.append("- Outils : " + ", ".join(f"`{o['outil']}({json.dumps(o['arguments'], ensure_ascii=False)})`"
                                                   for o in r["outils"]))
            if r["sources_structurees"]:
                l.append(f"- Sources renvoyées à l'interface : {', '.join(r['sources_structurees'])}")
            l.append("")
    return "\n".join(l)


def renoter(chemin: Path, questions: list[dict]) -> None:
    """Recalcule les notes d'un passage enregistré (après correction des motifs) et réécrit son rapport."""
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    par_id = {q["id"]: q for q in questions}
    for r in donnees["resultats"]:
        r["note"] = noter(par_id[r["id"]], r["reponse"])
    donnees["meta"]["synthese"] = {m: synthese(donnees["resultats"], m) for m in donnees["meta"]["modes"]}
    chemin.write_text(json.dumps(donnees, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    chemin.with_suffix(".md").write_text(rapport_markdown(donnees["meta"], questions, donnees["resultats"]),
                                         encoding="utf-8")
    log.info("Renoté : %s", chemin.with_suffix(".md").name)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES))
    parser.add_argument("--questions", nargs="+", help="identifiants, ex. Q1 Q10 (défaut : toutes)")
    parser.add_argument("--pause", type=float, default=60, help="secondes entre deux questions (défaut 60)")
    parser.add_argument("--jeu", type=Path, default=QUESTIONS, help="fichier de questions (défaut : les 10 du kit)")
    parser.add_argument("--renoter", type=Path, help="résultats .json à renoter avec le jeu actuel, sans LLM")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for bruyant in ("neo4j", "app.services.llm", "app.services.agent"):
        logging.getLogger(bruyant).setLevel(logging.WARNING)

    jeu = json.loads(args.jeu.read_text(encoding="utf-8"))
    questions = [q for q in jeu["questions"] if not args.questions or q["id"] in args.questions]
    if args.renoter:
        renoter(args.renoter, questions)
        return
    aujourd_hui = date.fromisoformat(jeu["date_reference"])   # les réponses attendues dépendent de la date
    client = llm.client_from_env()
    graphe = Graphe.depuis_env() if "graphe" in args.modes else None
    if graphe:
        graphe.aujourd_hui = lambda: aujourd_hui
    try:
        resultats = executer(questions, args.modes, args.pause, client, graphe, aujourd_hui)
    finally:
        if graphe:
            graphe.close()

    maintenant = datetime.now()
    meta = {"date": maintenant.strftime("%Y-%m-%d %H:%M"), "date_reference": jeu["date_reference"],
            "jeu": args.jeu.stem,
            "modes": args.modes, "modele": ", ".join(f"{p.name}/{p.model}" for p in client.providers),
            "synthese": {m: synthese(resultats, m) for m in args.modes}}
    SORTIE.mkdir(parents=True, exist_ok=True)
    base = SORTIE / f"banc_{args.jeu.stem.removeprefix('questions_')}_{maintenant:%Y-%m-%d_%H%M}"
    base.with_suffix(".json").write_text(json.dumps({"meta": meta, "resultats": resultats}, ensure_ascii=False,
                                                    indent=2, default=str), encoding="utf-8")
    base.with_suffix(".md").write_text(rapport_markdown(meta, questions, resultats), encoding="utf-8")
    log.info("Rapport : %s.md", base.relative_to(ROOT))


if __name__ == "__main__":
    main()
