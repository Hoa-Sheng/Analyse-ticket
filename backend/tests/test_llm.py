"""Tests du client LLM, sans réseau. Usage : python -m unittest discover -s backend/tests -t backend -v"""
import json
import unittest

from app.services import llm


def answer(content="ok", tool_calls=None, model="m"):
    message = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {"model": model, "choices": [{"message": message}], "usage": {"total_tokens": 3}}


class FakeTransport:
    """Rejoue, pour chaque fournisseur (reconnu à son adresse), une suite de réponses ou d'erreurs."""

    def __init__(self, script: dict[str, list]):
        self.script, self.calls = script, []

    def __call__(self, url, headers, body, timeout):
        name = url.split("//")[1].split(".")[0]
        self.calls.append((name, headers, body))
        outcome = self.script[name].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


PROVIDERS = [llm.Provider("a", "https://a.test/v1", "model-a", "key-a"),
             llm.Provider("b", "https://b.test/v1", "model-b", "key-b")]


def client(script, clock=None):
    transport = FakeTransport(script)
    return llm.LLMClient(PROVIDERS, cooldown_s=60, transport=transport, clock=clock or Clock()), transport


class Bascule(unittest.TestCase):
    def test_premier_fournisseur_qui_repond(self):
        c, t = client({"a": [answer("bonjour")]})
        reply = c.chat([{"role": "user", "content": "salut"}])
        self.assertEqual((reply.content, reply.provider), ("bonjour", "a"))
        name, headers, body = t.calls[0]
        self.assertEqual(headers["Authorization"], "Bearer key-a")
        self.assertEqual((body["model"], body["temperature"]), ("model-a", 0))
        self.assertNotIn("tools", body)

    def test_bascule_si_pas_de_reponse(self):
        c, t = client({"a": [TimeoutError()], "b": [answer("de b")]})
        self.assertEqual(c.chat([]).provider, "b")
        self.assertEqual([n for n, *_ in t.calls], ["a", "b"])

    def test_bascule_sur_erreur_serveur_ou_quota(self):
        for status in (429, 500, 503):
            c, _ = client({"a": [llm.HTTPStatusError(status, "")], "b": [answer()]})
            self.assertEqual(c.chat([]).provider, "b", status)

    def test_fournisseur_en_pause_puis_reessaye(self):
        clock = Clock()
        c, t = client({"a": [llm.HTTPStatusError(503, ""), answer("revenu")], "b": [answer(), answer()]}, clock)
        c.chat([])
        clock.now = 30
        self.assertEqual(c.chat([]).provider, "b")          # a est sauté pendant la pause
        clock.now = 61
        self.assertEqual(c.chat([]).content, "revenu")      # a est réessayé après la pause
        self.assertEqual([n for n, *_ in t.calls], ["a", "b", "b", "a"])

    def test_requete_refusee_ne_met_pas_en_pause(self):
        clock = Clock()
        c, t = client({"a": [llm.HTTPStatusError(400, "bad"), answer()], "b": [answer()]}, clock)
        c.chat([])
        self.assertEqual(c.chat([]).provider, "a")

    def test_tous_en_panne(self):
        c, _ = client({"a": [TimeoutError()], "b": [llm.HTTPStatusError(502, "")]})
        with self.assertRaises(llm.AllProvidersFailed) as ctx:
            c.chat([])
        self.assertEqual([e.provider for e in ctx.exception.errors], ["a", "b"])

    def test_tous_en_pause_on_reessaye_quand_meme(self):
        clock = Clock()
        c, _ = client({"a": [TimeoutError(), answer("a")], "b": [TimeoutError()]}, clock)
        with self.assertRaises(llm.AllProvidersFailed):
            c.chat([])
        self.assertEqual(c.chat([]).provider, "a")

    def test_quota_atteint_partout_on_attend_puis_reessaye(self):
        waits = []
        transport = FakeTransport({"a": [llm.HTTPStatusError(429, "", retry_after=12), answer("après attente")],
                                   "b": [llm.HTTPStatusError(429, "", retry_after=20)]})
        c = llm.LLMClient(PROVIDERS, transport=transport, clock=Clock(), sleep=waits.append, max_wait_s=60)
        self.assertEqual(c.chat([]).content, "après attente")
        self.assertEqual(waits, [12.5])

    def test_attente_trop_longue_on_abandonne(self):
        waits = []
        transport = FakeTransport({"a": [llm.HTTPStatusError(429, "", retry_after=300)], "b": [TimeoutError()]})
        c = llm.LLMClient(PROVIDERS, transport=transport, clock=Clock(), sleep=waits.append, max_wait_s=60)
        with self.assertRaises(llm.AllProvidersFailed):
            c.chat([])
        self.assertEqual(waits, [])

    def test_delai_lu_dans_la_reponse(self):
        self.assertEqual(llm.retry_delay({"retry-after": "7"}, ""), 7.0)
        self.assertEqual(llm.retry_delay({}, "Please try again in 1m2.5s."), 62.5)
        self.assertIsNone(llm.retry_delay({}, "erreur"))

    def test_reponse_mal_formee_bascule(self):
        c, _ = client({"a": [{"choices": []}], "b": [answer()]})
        self.assertEqual(c.chat([]).provider, "b")


class AppelsOutils(unittest.TestCase):
    def test_outils_envoyes_et_appels_lus(self):
        call = {"id": "c1", "type": "function",
                "function": {"name": "tva_produit", "arguments": json.dumps({"ref": "PVC-FEN-CONF-04"})}}
        c, t = client({"a": [answer(None, [call])]})
        tools = [{"type": "function", "function": {"name": "tva_produit", "parameters": {"type": "object"}}}]
        reply = c.chat([], tools=tools, json_output=True)
        self.assertEqual(t.calls[0][2]["tools"], tools)
        self.assertEqual(t.calls[0][2]["response_format"], {"type": "json_object"})
        self.assertEqual((reply.tool_calls[0].name, reply.tool_calls[0].arguments), ("tva_produit", {"ref": "PVC-FEN-CONF-04"}))
        self.assertEqual(reply.message["tool_calls"], [call])

    def test_arguments_illisibles_bascule(self):
        bad = {"id": "c1", "function": {"name": "x", "arguments": "{pas du json"}}
        c, _ = client({"a": [answer(None, [bad])], "b": [answer()]})
        self.assertEqual(c.chat([]).provider, "b")

    def test_appel_outil_casse_reessaye_plus_chaud(self):
        casse = llm.HTTPStatusError(400, '{"error":{"code":"tool_use_failed"}}')
        c, t = client({"a": [casse, casse, answer("ok")], "b": [answer("b")]})
        reply = c.chat([])
        self.assertEqual((reply.content, reply.provider), ("ok", "a"))
        self.assertEqual([body["temperature"] for _, _, body in t.calls], [0, 0.4, 0.8])

    def test_appel_outil_casse_trop_souvent_bascule(self):
        casse = llm.HTTPStatusError(400, '{"error":{"code":"tool_use_failed"}}')
        c, t = client({"a": [casse, casse, casse], "b": [answer("b")]})
        self.assertEqual(c.chat([]).provider, "b")
        self.assertEqual([name for name, _, _ in t.calls], ["a", "a", "a", "b"])

    def test_autre_erreur_400_pas_reessayee(self):
        c, t = client({"a": [llm.HTTPStatusError(400, "bad")], "b": [answer("b")]})
        self.assertEqual(c.chat([]).provider, "b")
        self.assertEqual([name for name, _, _ in t.calls], ["a", "b"])


class Configuration(unittest.TestCase):
    def test_ordre_et_prereglages(self):
        env = {"LLM_PROVIDERS": "groq, mistral ,ollama", "GROQ_API_KEY": "k1", "GROQ_MODEL": "m1",
               "MISTRAL_API_KEY": "k2", "MISTRAL_MODEL": "m2", "OLLAMA_MODEL": "m3"}
        providers = llm.providers_from_env(env)
        self.assertEqual([p.name for p in providers], ["groq", "mistral", "ollama"])
        self.assertEqual(providers[0].base_url, "https://api.groq.com/openai/v1")
        self.assertIsNone(providers[2].api_key)

    def test_variables_manquantes(self):
        with self.assertRaises(ValueError) as ctx:
            llm.providers_from_env({"LLM_PROVIDERS": "groq,maison"})
        for var in ("GROQ_API_KEY", "GROQ_MODEL", "MAISON_BASE_URL"):
            self.assertIn(var, str(ctx.exception))
        with self.assertRaises(ValueError):
            llm.providers_from_env({})

    def test_cle_jamais_affichee(self):
        self.assertNotIn("secret", repr(llm.Provider("a", "u", "m", "secret")))


if __name__ == "__main__":
    unittest.main()
