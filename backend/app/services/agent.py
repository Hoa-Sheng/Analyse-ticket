"""Agent de réponse à Bruno : le LLM choisit les outils du graphe, le code les exécute.

Boucle : le LLM reçoit la question et la liste des outils (graph.OUTILS). Tant qu'il demande
des outils, on les exécute et on lui renvoie leurs résultats ; sa première réponse sans
appel d'outil est la réponse à Bruno.

Essai : python backend/app/services/agent.py "Quel taux de TVA pour KL-PORTE-ALU-03 sur un logement de 5 ans ?"
Sans question, ouvre une conversation (ligne vide pour quitter).
"""
import json
import logging
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

if __package__ in (None, ""):   # lancé comme script : rendre le paquet « app » importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.services import llm
from app.services.graph import OUTILS, Graphe

log = logging.getLogger(__name__)

PROMPT = Path(__file__).resolve().parents[1] / "prompts" / "agent_bruno.md"
MAX_TOURS = 8   # appels successifs au LLM pour une même question


@dataclass
class Reponse:
    texte: str
    outils: list[dict] = field(default_factory=list)   # trace : nom, arguments, résultat
    fournisseur: str | None = None
    historique: list[dict] = field(default_factory=list)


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
        reply = client.chat([systeme] + conversation, tools=OUTILS)
        conversation.append(message_assistant(reply))
        if not reply.tool_calls:
            return Reponse(reply.content or "", trace, reply.provider, conversation)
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
            if len(sys.argv) > 1:
                break
            historique, question = reponse.historique, ""
    finally:
        graphe.close()


if __name__ == "__main__":
    main()
