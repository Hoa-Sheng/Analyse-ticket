"""Textes des emails : un modèle simple par type, signé « Ateliers Michel »."""

import re
from datetime import date

SIGNATURE = "Cordialement,\nAteliers Michel"
MAX_SUBJECT = 80
# Bruno doit remplacer ce repère : tant qu'il reste dans le texte, l'email ne peut pas être validé.
PLACEHOLDER = "[à compléter]"


def fmt_eur(amount: float | None) -> str:
    """1548.72 -> « 1 548,72 € ». Un montant inconnu ne donne jamais « 0,00 € »."""
    if amount is None:
        return "à confirmer"
    return f"{amount:,.2f}".replace(",", " ").replace(".", ",") + " €"


def fmt_pct(rate: float | None) -> str:
    if rate is None:
        return "à confirmer"
    return f"{rate:g}".replace(".", ",") + " %"


# « 2 150,00 € », « 2.150 € », « 150,5 euros ». Le nombre entier est lu, jamais sa fin seulement.
AMOUNT_RE = re.compile(
    r"(?<![\d.,])(\d{1,3}(?:[ \u00a0\u202f.]\d{3})+|\d+)(?:[.,](\d{1,2}))?\s*(?:€|euros?\b|EUR\b)",
    re.IGNORECASE,
)
RATE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")


def amounts_in(body: str) -> list[float]:
    """Montants en euros écrits dans un texte."""
    return [
        float(f"{re.sub(r'[^0-9]', '', units)}.{cents or 0}")
        for units, cents in AMOUNT_RE.findall(body)
    ]


def rates_in(body: str) -> list[float]:
    return [float(r.replace(",", ".")) for r in RATE_RE.findall(body)]


def fmt_date(iso: str | None) -> str | None:
    return date.fromisoformat(iso).strftime("%d/%m/%Y") if iso else None


def short(text: str) -> str:
    return text if len(text) <= MAX_SUBJECT else text[: MAX_SUBJECT - 1].rstrip() + "…"


def build_email(
    kind: str,
    *,
    reference: str,
    client: str,
    subject: str,
    city: str | None,
    amount_ht: float | None,
    tva_pct: float | None,
    mention: str | None,
    quote_date: str | None,
    questions: list[str],
) -> tuple[str, str]:
    """Renvoie (objet, corps). Les valeurs inconnues s'écrivent « à confirmer »."""
    where = f" ({city})" if city else ""
    hello = f"Bonjour {client},"
    if kind == "envoi_devis":
        lines = [
            hello,
            "",
            f"Veuillez trouver notre devis {reference} pour : {subject}{where}.",
            "",
            f"Montant HT : {fmt_eur(amount_ht)}",
            f"TVA : {fmt_pct(tva_pct)}",
        ]
        if mention:
            lines.append(f"Mention : {mention}")
        lines += [
            "",
            "Nous restons à votre disposition pour toute question.",
            "",
            SIGNATURE,
        ]
        return f"Devis {reference} - {short(subject)}", "\n".join(lines)
    if kind == "relance":
        when = f" du {fmt_date(quote_date)}" if quote_date else ""
        lines = [
            hello,
            "",
            (
                f"Sauf erreur de notre part, nous n'avons pas eu de retour sur notre devis {reference}{when} "
                f"pour : {subject}{where}."
            ),
            f"Montant HT : {fmt_eur(amount_ht)}",
            "",
            "Pouvez-vous nous dire si ce devis vous convient ? Nous restons à votre disposition.",
            "",
            SIGNATURE,
        ]
        return f"Relance : devis {reference} - {short(subject)}", "\n".join(lines)
    lines = [
        hello,
        "",
        f"Pour avancer sur votre devis {reference} ({subject}), il nous manque quelques informations :",
        "",
    ]
    lines += [f"- {q}" for q in questions] or [f"- {PLACEHOLDER}"]
    lines += ["", "Merci de nous répondre à ce message.", "", SIGNATURE]
    return f"Informations pour le devis {reference} - {short(subject)}", "\n".join(
        lines
    )
