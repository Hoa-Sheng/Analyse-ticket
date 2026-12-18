"""Informations manquantes : questions posées à Bruno, au format `missing` du contrat."""

from typing import Any

YES_NO = [{"label": "Oui", "value": True}, {"label": "Non", "value": False}]

# Chaque question n'est écrite qu'ici : pré-devis, tickets et emails la reprennent.
# information -> (raison, question, type de saisie, choix)
QUESTIONS: dict[str, tuple[str, str, str, list[dict[str, Any]]]] = {
    "age_logement_ans": (
        "L'âge du logement n'est pas connu.",
        "Quel est l'âge du logement, en années ?",
        "nombre",
        [],
    ),
    "local_professionnel": (
        "On ne sait pas si c'est un logement ou un local professionnel.",
        "S'agit-il d'un logement ou d'un local professionnel ?",
        "choix",
        [
            {"label": "Logement (habitation)", "value": False},
            {"label": "Local professionnel", "value": True},
        ],
    ),
    "agencement_mobilier_pur": (
        "On ne sait pas s'il s'agit d'un agencement mobilier pur.",
        "S'agit-il d'un agencement mobilier pur (dressing, meuble sur mesure) ?",
        "choix",
        YES_NO,
    ),
    "depose_integrale": (
        "La majoration de dépose dépend de cette information.",
        "Faut-il déposer intégralement l'ancien dormant ?",
        "choix",
        YES_NO,
    ),
    "etage_sans_ascenseur": (
        "La majoration d'accès dépend de cette information.",
        "Le chantier est-il au 2e étage ou plus, sans ascenseur ?",
        "choix",
        YES_NO,
    ),
    "hyper_centre_abf": (
        "La majoration hyper-centre / ABF dépend de cette information.",
        "Le chantier est-il en hyper-centre piéton ou en zone ABF ?",
        "choix",
        YES_NO,
    ),
    "client": (
        "Le nom du client n'est pas dans les notes.",
        "Quel est le nom du client ?",
        "texte",
        [],
    ),
    "quantite": (
        "La quantité n'est pas précisée dans les notes ; 1 est retenu en attendant.",
        "Combien d'ouvrages identiques faut-il prévoir ?",
        "nombre",
        [],
    ),
    "sw": (
        "Le facteur solaire Sw du produit n'est pas dans le catalogue ; la TVA à 5,5 % en dépend.",
        "Quel est le facteur solaire Sw du produit, entre 0 et 1 (fiche technique du fournisseur) ?",
        "nombre",
        [],
    ),
}
# Informations du chantier, colonnes du ticket : l'âge (un nombre), puis des oui/non.
CHANTIER_FIELDS = (
    "age_logement_ans",
    "local_professionnel",
    "agencement_mobilier_pur",
    "depose_integrale",
    "etage_sans_ascenseur",
    "hyper_centre_abf",
)
CHANTIER_LABELS = {
    "age_logement_ans": "Âge du logement (ans)",
    "local_professionnel": "Local professionnel",
    "agencement_mobilier_pur": "Agencement de mobilier pur",
    "depose_integrale": "Dépose intégrale",
    "etage_sans_ascenseur": "Étage sans ascenseur",
    "hyper_centre_abf": "Hyper-centre ou zone ABF",
}
# Informations du chantier qui décident du taux de TVA (graph/ontologie.md, §3.6).
TVA_FIELDS = ("age_logement_ans", "local_professionnel", "agencement_mobilier_pur")


def manque(information: str) -> dict[str, Any]:
    """Question à poser à Bruno pour une information inconnue, au format `missing` du contrat."""
    reason, question, kind, choices = QUESTIONS.get(
        information, (f"{information} n'est pas connu.", information, "texte", [])
    )
    return {
        "information": information,
        "reason": reason,
        "question": question,
        "input": kind,
        "choices": choices,
    }


def client_questions(ticket: Any) -> list[dict[str, Any]]:
    """Ce que le client peut dire : son logement et ses travaux. Ni le prix, ni une caractéristique de produit."""
    if ticket["tva_known"]:
        return []
    return [manque(f) for f in TVA_FIELDS if ticket[f] is None]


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
