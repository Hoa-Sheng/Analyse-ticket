"""Agent de réponse à Bruno : le LLM choisit les outils du graphe, le code les exécute.

Boucle : le LLM reçoit la question et la liste des outils (graph.OUTILS). Tant qu'il demande
des outils, on les exécute et on lui renvoie leurs résultats ; sa première réponse sans
appel d'outil est la réponse à Bruno.

Essai : python backend/app/services/agent.py "Quel taux de TVA pour KL-PORTE-ALU-03 sur un logement de 5 ans ?"
Sans question, ouvre une conversation (ligne vide pour quitter).
"""
import json
import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

if __package__ in (None, ""):   # lancé comme script : rendre le paquet « app » importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services import llm
from app.services.graph import OUTILS, Graphe, outil

log = logging.getLogger(__name__)

PROMPT = Path(__file__).resolve().parents[1] / "prompts" / "agent_bruno.md"
MAX_TOURS = 8   # appels successifs au LLM pour une même question

# Réponse finale donnée par un outil plutôt qu'en JSON dans le texte : un modèle à qui l'on demande du
# JSON tente souvent un appel d'outil « JSON », que Groq refuse (HTTP 400 tool_use_failed).
OUTIL_REPONSE = outil(
    "repondre", "Donne ta réponse finale à Bruno. À appeler une seule fois, quand tu as fini d'utiliser les "
    "autres outils, y compris pour lui poser une question ou dire que tu ne peux pas répondre.",
    {"reponse": {"type": "string", "description": "Le texte pour Bruno, sans ligne « Sources »"},
     "sources": {"type": "array", "items": {"type": "string"},
                 "description": "Le label exact de chaque source des outils sur lesquels repose la réponse ; "
                                "liste vide si aucune"}},
    ["reponse", "sources"])


@dataclass
class Reponse:
    texte: str
    outils: list[dict] = field(default_factory=list)   # trace : nom, arguments, résultat
    fournisseur: str | None = None
    historique: list[dict] = field(default_factory=list)
    sources_citees: list[str] = field(default_factory=list)   # labels donnés par le LLM, à vérifier


LIGNE_SOURCES = re.compile(r"^\s*\**\s*sources?\s*\**\s*:\s*(.*)$", re.IGNORECASE)


def lire_reponse(contenu: str) -> tuple[str, list[str]]:
    """Repli quand le modèle répond en texte au lieu d'appeler l'outil « repondre ».

    Un objet JSON {"reponse": ..., "sources": [...]} est lu s'il y en a un. Sinon le texte est
    gardé tel quel, sauf une ligne « Sources : … » à la fin, retirée et lue comme liste de sources.
    """
    texte = re.sub(r"<think>.*?</think>", "", contenu or "", flags=re.DOTALL).strip()
    sans_balises = re.sub(r"^```(?:json)?\s*|\s*```$", "", texte).strip()
    debut, fin = sans_balises.find("{"), sans_balises.rfind("}")
    if debut != -1 and fin > debut:
        try:
            lu = json.loads(sans_balises[debut:fin + 1])
        except json.JSONDecodeError:
            lu = None
        if isinstance(lu, dict) and isinstance(lu.get("reponse"), str):
            sources = lu.get("sources") if isinstance(lu.get("sources"), list) else []
            return lu["reponse"].strip(), [str(s).strip() for s in sources if str(s).strip()]
    lignes = texte.splitlines()
    for i in range(len(lignes) - 1, -1, -1):
        if not lignes[i].strip():
            continue
        trouve = LIGNE_SOURCES.match(lignes[i])
        if trouve:
            sources = [s.strip(" .") for s in re.split(r"\s*;\s*|,(?!\s*ligne\b)(?![^()]*\))\s*", trouve[1]) if s.strip(" .")]
            return "\n".join(lignes[:i]).strip(), sources
        break
    return texte, []


def prompt_systeme(aujourd_hui: date) -> str:
    return PROMPT.read_text(encoding="utf-8").replace("{date_du_jour}", aujourd_hui.isoformat())


def message_assistant(reply: llm.Reply) -> dict:
    """Message à remettre dans l'historique, sans les champs propres à un fournisseur."""
    message = {"role": "assistant", "content": reply.content or ""}
    if reply.message.get("tool_calls"):
        message["tool_calls"] = reply.message["tool_calls"]
    return message


def executer(graphe: Graphe, nom: str, arguments: dict) -> dict:
    noms = {o["function"]["name"] for o in OUTILS}
    if nom not in noms:
        return {"erreur": f"Outil « {nom} » inconnu.", "outils_disponibles": sorted(noms)}
    try:
        return getattr(graphe, nom)(**arguments)
    except (TypeError, AttributeError) as error:   # AttributeError : un texte à la place de l'objet chantier
        return {"erreur": f"Arguments invalides pour {nom} : {error}"}


def repondre(question: str, client: llm.LLMClient, graphe: Graphe,
             historique: list[dict] | None = None) -> Reponse:
    """Répond à une question de Bruno. historique : messages des échanges précédents (sans le système)."""
    conversation = list(historique or []) + [{"role": "user", "content": question}]
    systeme = {"role": "system", "content": prompt_systeme(graphe.aujourd_hui())}
    trace = []
    for _ in range(MAX_TOURS):
        reply = client.chat([systeme] + conversation, tools=OUTILS + [OUTIL_REPONSE])
        conversation.append(message_assistant(reply))
        if not reply.tool_calls:
            texte, sources = lire_reponse(reply.content or "")
            return Reponse(texte, trace, reply.provider, conversation, sources)
        finale = next((c for c in reply.tool_calls if c.name == "repondre"), None)
        if finale:
            # Chaque appel doit avoir son résultat dans l'historique, pour la question suivante.
            for call in reply.tool_calls:
                conversation.append({"role": "tool", "tool_call_id": call.id,
                                     "content": "Réponse transmise à Bruno." if call is finale else "Non exécuté."})
            texte = finale.arguments.get("reponse")
            sources = finale.arguments.get("sources")
            texte = texte.strip() if isinstance(texte, str) else ""
            sources = [str(s).strip() for s in sources if str(s).strip()] if isinstance(sources, list) else []
            if texte:
                return Reponse(texte, trace, reply.provider, conversation, sources)
            conversation.append({"role": "user", "content": "Ta réponse est vide : rappelle « repondre » avec le texte."})
            continue
        for call in reply.tool_calls:
            resultat = executer(graphe, call.name, call.arguments)
            log.info("outil %s(%s)", call.name, json.dumps(call.arguments, ensure_ascii=False))
            trace.append({"outil": call.name, "arguments": call.arguments, "resultat": resultat})
            conversation.append({"role": "tool", "tool_call_id": call.id,
                                 "content": json.dumps(resultat, ensure_ascii=False, default=str)})
    texte = "Je n'ai pas réussi à répondre : trop d'étapes. Peux-tu reformuler ou préciser la question ?"
    return Reponse(texte, trace, None, conversation)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, format="  · %(message)s")
    logging.getLogger("neo4j").setLevel(logging.WARNING)
    client, graphe = llm.client_from_env(), Graphe.depuis_env()
    try:
        question, historique = " ".join(sys.argv[1:]), []
        while True:
            question = question or input("\nBruno > ").strip()
            if not question:
                break
            reponse = repondre(question, client, graphe, historique)
            print(f"\nAssistant ({reponse.fournisseur}) > {reponse.texte}")
            if reponse.sources_citees:
                print(f"Sources citées : {' ; '.join(reponse.sources_citees)}")
            if len(sys.argv) > 1:
                break
            historique, question = reponse.historique, ""
    finally:
        graphe.close()


if __name__ == "__main__":
    main()
