"""Assistant : conversations en mémoire, boucle de l'agent, sources et manques tirés des outils."""

from datetime import date

import pytest
from app.services import llm
from app.services.agent import MAX_TOURS, repondre
from app.services.assistant import (
    ConversationInconnue,
    Conversations,
    manques_des_outils,
    poser,
    sources_des_outils,
)

SOURCE = {"label": "Catalogue, ligne 7", "sheet": "Catalogue", "row": 7}
AGE = {"information": "age_logement_ans", "question": "Quel âge a le logement ?"}


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_conversation_is_kept_then_forgotten():
    clock = Clock()
    conversations = Conversations(duree_s=10, horloge=clock)
    cid = conversations.ecrire(None, [{"role": "user", "content": "a"}])
    history = conversations.lire(cid)
    history.append("changé par l'appelant")
    assert conversations.lire(cid) == [{"role": "user", "content": "a"}]
    clock.now = 11
    with pytest.raises(ConversationInconnue):
        conversations.lire(cid)


def test_oldest_conversation_goes_when_full():
    clock = Clock()
    conversations = Conversations(maximum=2, horloge=clock)
    ids = []
    for n in range(3):
        clock.now = n
        ids.append(conversations.ecrire(None, []))
    with pytest.raises(ConversationInconnue):
        conversations.lire(ids[0])
    assert conversations.lire(ids[2]) == []


def test_sources_come_from_tool_results_without_duplicates():
    trace = [
        {"resultat": {"sources": [SOURCE, {"label": None}], "accords": [{"sources": [SOURCE]}]}},
        {"resultat": {"evaluations": [{"sources": [{"label": "Texte RGE"}]}]}},
    ]
    assert sources_des_outils(trace) == [SOURCE, {"label": "Texte RGE", "sheet": None, "row": None}]


def test_only_the_last_answer_of_a_tool_tells_what_is_missing():
    asked = {"outil": "taux_tva", "arguments": {"ref": "P1"}, "resultat": {"a_demander": [AGE]}}
    answered = {"outil": "taux_tva", "arguments": {"ref": "P1"}, "resultat": {"taux_tva_pct": 10}}
    other = {"outil": "taux_tva", "arguments": {"ref": "P2"}, "resultat": {"a_demander": [AGE]}}
    assert manques_des_outils([asked, answered]) == []
    assert manques_des_outils([asked, other]) == [AGE]


class ScriptedLlm:
    """Rejoue des réponses : une liste d'appels d'outils, ou un texte final ; puis `repeat` sans fin."""

    def __init__(self, *script, repeat=None):
        self.script, self.repeat, self.seen = list(script), repeat, []

    def chat(self, messages, tools=None, **_):
        self.seen.append(messages)
        step = self.script.pop(0) if self.script else self.repeat
        calls = [llm.ToolCall(f"c{n}", name, args) for n, (name, args) in enumerate(step)] if isinstance(step, list) else []
        content = step if isinstance(step, str) else None
        return llm.Reply(content, calls, "faux", "m", {"tool_calls": calls} if calls else {})


class FakeGraph:
    def aujourd_hui(self) -> date:
        return date(2026, 12, 17)

    def taux_tva(self, ref, chantier=None, sw=None):
        if (chantier or {}).get("age_logement_ans") is None:
            return {"statut": "inconnu", "a_demander": [AGE], "sources": [SOURCE]}
        return {"statut": "determine", "taux_tva_pct": 10.0, "sources": [SOURCE]}


def test_agent_runs_the_tools_then_answers():
    client = ScriptedLlm([("taux_tva", {"ref": "P1"})], "Il me faut l'âge du logement.")
    answer = repondre("TVA de P1 ?", client, FakeGraph())
    assert (answer.texte, answer.fournisseur) == ("Il me faut l'âge du logement.", "faux")
    assert [(t["outil"], t["resultat"]["statut"]) for t in answer.outils] == [("taux_tva", "inconnu")]
    assert client.seen[0][0]["role"] == "system" and "2026-12-17" in client.seen[0][0]["content"]
    tool_message = answer.historique[2]
    assert (tool_message["role"], tool_message["tool_call_id"]) == ("tool", "c0")


def test_agent_gives_up_after_too_many_steps():
    client = ScriptedLlm(repeat=[("taux_tva", {"ref": "P1"})])
    answer = repondre("?", client, FakeGraph())
    assert "trop d'étapes" in answer.texte
    assert (len(answer.outils), answer.fournisseur) == (MAX_TOURS, None)


def test_follow_up_question_continues_the_conversation():
    conversations, graph = Conversations(), FakeGraph()
    first = poser("TVA de P1 ?", None, ScriptedLlm([("taux_tva", {"ref": "P1"})], "Quel âge ?"), graph, conversations)
    assert (first["status"], first["missing"], first["sources"]) == ("info_manquante", [AGE], [SOURCE])

    client = ScriptedLlm([("taux_tva", {"ref": "P1", "chantier": {"age_logement_ans": 5}})], "10 %.")
    second = poser("5 ans", first["conversation_id"], client, graph, conversations)
    assert (second["status"], second["answer"], second["missing"]) == ("repondu", "10 %.", [])
    assert second["conversation_id"] == first["conversation_id"]
    assert [m["content"] for m in client.seen[0] if m["role"] == "user"] == ["TVA de P1 ?", "5 ans"]
