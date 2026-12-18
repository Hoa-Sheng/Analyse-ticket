"""Appel du LLM par API, avec bascule sur le fournisseur suivant quand l'un ne répond plus.

Tous les fournisseurs prévus exposent l'API « chat completions » au format OpenAI : un seul
client suffit, seuls l'adresse, la clé et le modèle changent. L'historique des messages et
les appels d'outils gardent le même format d'un fournisseur à l'autre, ce qui permet de
basculer en cours de conversation.

Configuration (variables d'environnement ou .env à la racine, voir .env.example) :
    LLM_PROVIDERS=groq, mistral         ordre d'essai, séparé par des virgules
    GROQ_API_KEY=...  GROQ_MODEL=... une clé et un modèle par fournisseur (préfixe en majuscules)
    GROQ_BASE_URL=...               optionnel : remplace l'adresse du préréglage
    LLM_TIMEOUT_S=30               optionnel : délai d'attente d'une réponse
    LLM_COOLDOWN_S=60              optionnel : durée pendant laquelle un fournisseur en panne est sauté
    LLM_MAX_WAIT_S=60              optionnel : attente maximale quand tous les fournisseurs ont atteint leur quota

Essai rapide : python backend/app/services/llm.py "Bonjour"
Modèles disponibles : python backend/app/services/llm.py --models

Le LLM extrait, reformule et choisit les outils ; il ne calcule ni prix ni TVA
(docs/CONVENTIONS_CODE.md). Ce module ne journalise jamais les clés ni le contenu des messages.
"""
import json
import logging
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]

# Adresse de l'API compatible OpenAI de chaque fournisseur connu.
PRESETS = {
    "groq": "https://api.groq.com/openai/v1",                           # Groq
    "mistral": "https://api.mistral.ai/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "ollama": "http://localhost:11434/v1",                              # local, sans clé
}
NO_KEY = {"ollama"}

# Certains fournisseurs (Groq, derrière Cloudflare) refusent l'identifiant par défaut de Python
# (HTTP 403, code 1010) : on en envoie un générique.
USER_AGENT = "analyse-ticket/0.1"

# Appel d'outil mal formé par le modèle (Groq : HTTP 400 « tool_use_failed ») : le même fournisseur
# est réessayé à ces températures, car à température 0 il referait le même appel cassé.
RETRY_TEMPERATURES = (0.4, 0.8)

# Erreurs qui mettent un fournisseur en pause : il ne répond plus, ou refuse pour un moment.
PAUSE_STATUSES = {408, 409, 429, 500, 502, 503, 504}


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    model: str
    api_key: str | None = field(default=None, repr=False)


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class Reply:
    content: str | None
    tool_calls: list[ToolCall]
    provider: str
    model: str
    message: dict              # message brut, à remettre tel quel dans l'historique
    usage: dict | None = None


class ProviderError(Exception):
    def __init__(self, provider: str, reason: str, pause: bool, retry_after: float | None = None,
                 bad_generation: bool = False):
        super().__init__(f"{provider} : {reason}")
        self.provider, self.reason, self.pause, self.retry_after = provider, reason, pause, retry_after
        self.bad_generation = bad_generation   # le modèle a mal écrit sa réponse : un nouvel essai peut passer


class AllProvidersFailed(Exception):
    def __init__(self, errors: list[ProviderError]):
        detail = "; ".join(str(e) for e in errors) or "aucun fournisseur disponible"
        super().__init__(f"Aucun LLM n'a répondu ({detail})")
        self.errors = errors


class HTTPStatusError(Exception):
    def __init__(self, status: int, body: str, retry_after: float | None = None):
        super().__init__(f"HTTP {status}")
        self.status, self.body, self.retry_after = status, body, retry_after


def retry_delay(headers, body: str) -> float | None:
    """Délai avant de réessayer : en-tête Retry-After, sinon « try again in 1m2.5s » dans le message."""
    try:
        return float(headers.get("retry-after"))
    except (TypeError, ValueError):
        pass
    match = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", body)
    return int(match[1] or 0) * 60 + float(match[2]) if match else None


Transport = Callable[[str, dict, dict, float], dict]


def post_json(url: str, headers: dict, body: dict, timeout: float) -> dict:
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": USER_AGENT} | headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read()[:600].decode("utf-8", "replace")
        raise HTTPStatusError(error.code, body, retry_delay(error.headers, body)) from None


class LLMClient:
    def __init__(self, providers: list[Provider], *, timeout_s: float = 30, cooldown_s: float = 60,
                 max_wait_s: float = 60, transport: Transport = post_json,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep):
        if not providers:
            raise ValueError("Au moins un fournisseur de LLM est nécessaire")
        self.providers = providers
        self.timeout_s, self.cooldown_s, self.max_wait_s = timeout_s, cooldown_s, max_wait_s
        self.transport, self.clock, self.sleep = transport, clock, sleep
        self.paused_until: dict[str, float] = {}

    def chat(self, messages: list[dict], *, tools: list[dict] | None = None,
             temperature: float = 0, json_output: bool = False) -> Reply:
        """Essaie les fournisseurs dans l'ordre et renvoie la première réponse valide.

        Un fournisseur en pause est sauté. Si tous le sont, on les réessaie quand même :
        mieux vaut une tentative de plus qu'un refus sans essai. Si tous ont échoué et que l'un
        d'eux indique quand réessayer (quota par minute dépassé), on attend et on recommence,
        tant que l'attente totale ne dépasse pas max_wait_s secondes.
        """
        waited = 0.0
        while True:
            try:
                return self._try_all(messages, tools, temperature, json_output)
            except AllProvidersFailed as failure:
                delays = [e.retry_after for e in failure.errors if e.retry_after is not None]
                if not delays or waited + min(delays) > self.max_wait_s:
                    raise
                wait = min(delays) + 0.5
                log.warning("Quota atteint chez tous les fournisseurs, nouvel essai dans %.0f s", wait)
                self.sleep(wait)
                waited += wait
                self.paused_until.clear()

    def _try_all(self, messages, tools, temperature, json_output) -> Reply:
        now = self.clock()
        ready = [p for p in self.providers if self.paused_until.get(p.name, 0) <= now]
        errors = []
        for provider in ready or self.providers:
            try:
                reply = self._call_with_retries(provider, messages, tools, temperature, json_output)
            except ProviderError as error:
                errors.append(error)
                if error.pause:
                    self.paused_until[provider.name] = self.clock() + self.cooldown_s
                log.warning("LLM %s indisponible (%s), fournisseur suivant", provider.name, error.reason)
                continue
            self.paused_until.pop(provider.name, None)
            return reply
        raise AllProvidersFailed(errors)

    def _call_with_retries(self, provider: Provider, messages, tools, temperature, json_output) -> Reply:
        """Réessaie le même fournisseur quand le modèle a mal formé sa réponse (appel d'outil cassé)."""
        temperatures = [temperature] + [t for t in RETRY_TEMPERATURES if t > temperature]
        for i, temp in enumerate(temperatures):
            try:
                return self._call(provider, messages, tools, temp, json_output)
            except ProviderError as error:
                if not error.bad_generation or i == len(temperatures) - 1:
                    raise
                log.warning("LLM %s : réponse mal formée, nouvel essai à température %g", provider.name,
                            temperatures[i + 1])
        raise AssertionError("inaccessible")

    def _call(self, provider: Provider, messages, tools, temperature, json_output) -> Reply:
        body = {"model": provider.model, "messages": messages, "temperature": temperature}
        if tools:
            body["tools"] = tools
        if json_output:
            body["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {provider.api_key}"} if provider.api_key else {}
        started = self.clock()
        try:
            data = self.transport(f"{provider.base_url.rstrip('/')}/chat/completions", headers, body, self.timeout_s)
        except HTTPStatusError as error:
            detail = re.sub(r"org_\w+", "org_***", error.body)   # identifiant de compte masqué dans les journaux
            raise ProviderError(provider.name, f"HTTP {error.status} {detail[:120]}",
                                pause=error.status in PAUSE_STATUSES or error.status in (401, 403),
                                retry_after=error.retry_after,
                                bad_generation=error.status == 400 and "tool_use_failed" in error.body) from None
        except (TimeoutError, socket.timeout):
            raise ProviderError(provider.name, f"pas de réponse en {self.timeout_s:g} s", pause=True) from None
        except (urllib.error.URLError, OSError) as error:
            raise ProviderError(provider.name, f"injoignable ({error})", pause=True) from None
        except ValueError:
            raise ProviderError(provider.name, "réponse qui n'est pas du JSON", pause=True) from None

        reply = parse_reply(provider, data)
        log.info("LLM %s (%s) a répondu en %.1f s", provider.name, reply.model, self.clock() - started)
        return reply


def parse_reply(provider: Provider, data: dict) -> Reply:
    try:
        message = data["choices"][0]["message"]
        calls = [ToolCall(c["id"], c["function"]["name"], json.loads(c["function"].get("arguments") or "{}"))
                 for c in message.get("tool_calls") or []]
        for call in calls:   # « null » ou une liste : l'outil dira au LLM ce qui manque
            call.arguments = call.arguments if isinstance(call.arguments, dict) else {}
    except (KeyError, IndexError, TypeError) as error:
        raise ProviderError(provider.name, f"réponse mal formée ({error!r})", pause=False) from None
    except json.JSONDecodeError:
        raise ProviderError(provider.name, "arguments d'outil illisibles", pause=False) from None
    return Reply(message.get("content"), calls, provider.name, data.get("model", provider.model),
                 message, data.get("usage"))


# ---------- Configuration ----------

def read_env(env_file: Path = ROOT / ".env") -> dict[str, str]:
    """Environnement d'abord, puis fichier .env (jamais versionné)."""
    values = {}
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.partition("=")
            if sep and not line.lstrip().startswith("#"):
                values[name.strip()] = value.strip().strip('"').strip("'")
    return values | dict(os.environ)


def providers_from_env(env: dict[str, str]) -> list[Provider]:
    names = [n.strip().lower() for n in env.get("LLM_PROVIDERS", "").split(",") if n.strip()]
    if not names:
        raise ValueError("LLM_PROVIDERS est vide : indiquer au moins un fournisseur (voir .env.example)")
    providers, missing = [], []
    for name in names:
        prefix = name.upper()
        base_url = env.get(f"{prefix}_BASE_URL") or PRESETS.get(name)
        model = env.get(f"{prefix}_MODEL")
        api_key = env.get(f"{prefix}_API_KEY") or None
        missing += [var for var, ok in ((f"{prefix}_BASE_URL", base_url), (f"{prefix}_MODEL", model),
                                        (f"{prefix}_API_KEY", api_key or name in NO_KEY)) if not ok]
        providers.append(Provider(name, base_url or "", model or "", api_key))
    if missing:
        raise ValueError(f"Variables manquantes : {', '.join(missing)} (voir .env.example)")
    return providers


def client_from_env(env: dict[str, str] | None = None) -> LLMClient:
    env = read_env() if env is None else env
    return LLMClient(providers_from_env(env), timeout_s=float(env.get("LLM_TIMEOUT_S") or 30),
                     cooldown_s=float(env.get("LLM_COOLDOWN_S") or 60),
                     max_wait_s=float(env.get("LLM_MAX_WAIT_S") or 60))


def list_models(provider: Provider, timeout_s: float = 30) -> list[str]:
    """Modèles proposés par un fournisseur (route /models de l'API compatible OpenAI)."""
    headers = {"User-Agent": USER_AGENT} | ({"Authorization": f"Bearer {provider.api_key}"} if provider.api_key else {})
    request = urllib.request.Request(f"{provider.base_url.rstrip('/')}/models", headers=headers)
    with urllib.request.urlopen(request, timeout=timeout_s) as response:
        return sorted(m["id"] for m in json.loads(response.read().decode("utf-8"))["data"])


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if sys.argv[1:2] == ["--models"]:
        # Le modèle n'est pas encore connu : on ne vérifie que l'adresse et la clé.
        env = read_env()
        for name in [n.strip().lower() for n in env.get("LLM_PROVIDERS", "").split(",") if n.strip()]:
            prefix = name.upper()
            provider = Provider(name, env.get(f"{prefix}_BASE_URL") or PRESETS.get(name, ""), "",
                                env.get(f"{prefix}_API_KEY") or None)
            if not provider.api_key and name not in NO_KEY:
                print(f"{name} : {prefix}_API_KEY est vide dans .env")
                continue
            try:
                print(f"{name} :", ", ".join(list_models(provider)))
            except urllib.error.HTTPError as error:
                hint = " (clé refusée)" if error.code == 401 else " (accès refusé)" if error.code == 403 else ""
                print(f"{name} : HTTP {error.code}{hint}")
            except (urllib.error.URLError, OSError) as error:
                print(f"{name} : injoignable ({error})")
        sys.exit(0)
    question = " ".join(sys.argv[1:]) or "Réponds en une phrase : à quoi sert un dormant de fenêtre ?"
    answer = client_from_env().chat([{"role": "user", "content": question}])
    print(f"[{answer.provider} · {answer.model}] {answer.content}")
