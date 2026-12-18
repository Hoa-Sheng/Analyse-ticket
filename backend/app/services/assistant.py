"""Assistant de docs/api_contrat.md §6 : conversation, sources et informations manquantes.

Les conversations sont gardées en mémoire (perdues au redémarrage) en attendant la base SQL.
Le LLM renvoie sa réponse et les sources qu'il cite séparément (agent.lire_reponse). Une source
n'est gardée que si un outil l'a renvoyée ; les informations manquantes viennent des outils seuls.
"""
import threading
import time
import uuid

from app.services import llm
from app.services.agent import repondre
from app.services.graph import Graphe

DUREE_CONVERSATION_S = 2 * 3600
MAX_CONVERSATIONS = 500


class ConversationInconnue(Exception):
    pass


class Conversations:
    def __init__(self, duree_s: float = DUREE_CONVERSATION_S, maximum: int = MAX_CONVERSATIONS,
                 horloge=time.monotonic):
        self.duree_s, self.maximum, self.horloge = duree_s, maximum, horloge
        self._donnees: dict[str, tuple[float, list[dict]]] = {}
        self._verrou = threading.Lock()

    def lire(self, conversation_id: str) -> list[dict]:
        with self._verrou:
            self._purger()
            if conversation_id not in self._donnees:
                raise ConversationInconnue(conversation_id)
            return list(self._donnees[conversation_id][1])

    def ecrire(self, conversation_id: str | None, historique: list[dict]) -> str:
        conversation_id = conversation_id or uuid.uuid4().hex
        with self._verrou:
            self._donnees[conversation_id] = (self.horloge(), historique)
            self._purger()
        return conversation_id

    def _purger(self) -> None:
        limite = self.horloge() - self.duree_s
        for cle in [c for c, (t, _) in self._donnees.items() if t < limite]:
            del self._donnees[cle]
        for cle in sorted(self._donnees, key=lambda c: self._donnees[c][0])[:-self.maximum]:
            del self._donnees[cle]


def sources_des_outils(trace: list[dict]) -> list[dict]:
    """Toutes les sources {label, sheet, row} présentes dans les résultats des outils, sans doublon."""
    trouvees: dict[str, dict] = {}

    def parcourir(valeur):
        if isinstance(valeur, dict):
            for s in valeur.get("sources") or []:
                if isinstance(s, dict) and s.get("label"):
                    trouvees.setdefault(s["label"], {k: s.get(k) for k in ("label", "sheet", "row")})
            for v in valeur.values():
                parcourir(v)
        elif isinstance(valeur, list):
            for v in valeur:
                parcourir(v)

    for appel in trace:
        parcourir(appel["resultat"])
    return list(trouvees.values())


def choisir_sources(trace: list[dict], citees: list[str]) -> list[dict]:
    """Sources citées par le LLM, seulement si un outil les a bien renvoyées.

    Une source citée qu'aucun outil n'a donnée est écartée : le LLM ne peut pas en inventer.
    S'il n'en cite aucune de valable, toutes celles des outils sont gardées, pour ne pas
    perdre la traçabilité.
    """
    des_outils = sources_des_outils(trace)
    par_label = {s["label"].strip().casefold(): s for s in des_outils}
    retenues: dict[str, dict] = {}
    for label in citees:
        source = par_label.get(label.strip().casefold())
        if source:
            retenues.setdefault(source["label"], source)
    return list(retenues.values()) or des_outils


def manques_des_outils(trace: list[dict]) -> list[dict]:
    """Informations encore manquantes : dernier résultat de chaque outil pour chaque produit."""
    derniers = {(a["outil"], a["arguments"].get("ref")): a["resultat"] for a in trace}
    manques: dict[str, dict] = {}
    for resultat in derniers.values():
        for m in resultat.get("a_demander") or []:
            manques.setdefault(m["information"], m)
    return list(manques.values())


def poser(question: str, conversation_id: str | None, client: llm.LLMClient, graphe: Graphe,
          conversations: Conversations) -> dict:
    historique = conversations.lire(conversation_id) if conversation_id else []
    reponse = repondre(question, client, graphe, historique)
    manques = manques_des_outils(reponse.outils)
    return {
        "conversation_id": conversations.ecrire(conversation_id, reponse.historique),
        "status": "info_manquante" if manques else "repondu",
        "answer": reponse.texte,
        "sources": choisir_sources(reponse.outils, reponse.sources_citees),
        "missing": manques,
        "provider": reponse.fournisseur,
    }
