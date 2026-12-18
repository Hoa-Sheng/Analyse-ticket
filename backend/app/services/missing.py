"""Informations manquantes : questions posées à Bruno, au format `missing` du contrat."""

from typing import Any

YES_NO = [{"label": "Oui", "value": True}, {"label": "Non", "value": False}]

# champ -> (type de saisie, raison, question)
CHANTIER_FIELDS: dict[str, tuple[str, str, str]] = {
    "age_logement_ans": (
        "nombre",
        "L'âge du logement n'est pas connu.",
        "Quel est l'âge du logement, en années ?",
    ),
    "local_professionnel": (
        "choix",
        "On ne sait pas s'il s'agit d'un local professionnel.",
        "Les travaux concernent-ils un local professionnel ?",
    ),
    "agencement_mobilier_pur": (
        "choix",
        "On ne sait pas s'il s'agit d'un agencement de mobilier pur.",
        "S'agit-il d'un agencement de mobilier pur (dressing, meuble sur mesure) ?",
    ),
    "depose_integrale": (
        "choix",
        "On ne sait pas si la dépose est intégrale.",
        "La dépose est-elle intégrale ?",
    ),
    "etage_sans_ascenseur": (
        "choix",
        "On ne sait pas si le chantier est à l'étage sans ascenseur.",
        "Le chantier est-il à l'étage sans ascenseur ?",
    ),
    "hyper_centre_abf": (
        "choix",
        "On ne sait pas si le chantier est en hyper-centre ou en zone ABF.",
        "Le chantier est-il en hyper-centre ou en zone ABF ?",
    ),
}
CHANTIER_LABELS = {
    "age_logement_ans": "Âge du logement en années",
    "local_professionnel": "Local professionnel",
    "agencement_mobilier_pur": "Agencement de mobilier pur",
    "depose_integrale": "Dépose intégrale",
    "etage_sans_ascenseur": "Étage sans ascenseur",
    "hyper_centre_abf": "Hyper-centre ou zone ABF",
}
# Informations du chantier qui décident du taux de TVA (graph/ontologie.md, §3.6).
TVA_FIELDS = ("age_logement_ans", "local_professionnel", "agencement_mobilier_pur")


def missing_chantier(field: str) -> dict[str, Any]:
    kind, reason, question = CHANTIER_FIELDS[field]
    return {
        "information": field,
        "reason": reason,
        "question": question,
        "input": kind,
        "choices": YES_NO if kind == "choix" else [],
    }


def client_questions(ticket: Any) -> list[dict[str, Any]]:
    """Ce que le client peut dire : son logement et ses travaux. Ni le prix, ni une caractéristique de produit."""
    if ticket["tva_known"]:
        return []
    return [missing_chantier(f) for f in TVA_FIELDS if ticket[f] is None]


MISSING_AMOUNT = {
    "information": "montant_ht",
    "reason": "Le montant du devis n'est pas connu.",
    "question": "Quel est le montant HT du devis ?",
    "input": "nombre",
    "choices": [],
}
MISSING_DATE = {
    "information": "date_devis",
    "reason": "La date du devis n'est pas connue.",
    "question": "Quelle est la date du devis ?",
    "input": "texte",
    "choices": [],
}
MISSING_RECALC = {
    "information": "tva_a_recalculer",
    "reason": "À recalculer : les informations du chantier ont changé et le taux n'a pas pu être recalculé automatiquement.",
    "question": "Quel taux de TVA faut-il appliquer à ce devis ?",
    "input": "texte",
    "choices": [],
}
# Dans un email, la question précise se trouve sur le ticket.
MISSING_EMAIL_TVA = {
    "information": "regle_tva",
    "reason": "Le taux de TVA de ce devis n'est pas encore connu.",
    "question": "Réponds aux questions en attente sur le ticket.",
    "input": "texte",
    "choices": [],
}
MISSING_RULE = {
    "information": "regle_tva",
    "reason": "Le taux n'a pas pu être calculé automatiquement : devis repris du tableur, ouvrage hors catalogue ou plusieurs taux sur le même devis.",
    "question": "Quel taux de TVA faut-il appliquer à ce devis ?",
    "input": "texte",
    "choices": [],
}


def known(
    value: Any, raw: str | None, missing: dict[str, Any] | None
) -> dict[str, Any]:
    return {
        "value": value,
        "raw": raw,
        "missing": None if value is not None else missing,
    }
