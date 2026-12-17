"""Schémas du pré-devis : extraction des notes de chantier et requêtes de l'API.

Le même schéma valide la sortie du LLM et ce que renvoie le front quand Bruno corrige
l'extraction : une valeur invalide est ramenée à « inconnu » plutôt que de tout faire échouer.
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

TypeOuvrage = Literal["fenetre", "porte_fenetre", "baie", "porte_entree", "volet_roulant",
                      "volet_battant", "agencement", "autre"]


class Souple(BaseModel):
    """Ignore les champs inconnus et remplace les valeurs illisibles par None."""
    model_config = {"extra": "ignore"}


def nombre_ou_none(valeur):
    if valeur in (None, "", "null"):
        return None
    try:
        return float(str(valeur).replace(",", "."))
    except ValueError:
        return None


def booleen_ou_none(valeur):
    if isinstance(valeur, bool) or valeur is None:
        return valeur
    return {"true": True, "vrai": True, "oui": True, "false": False, "faux": False, "non": False}.get(
        str(valeur).strip().lower())


class Chantier(Souple):
    annee_construction: int | None = None
    age_logement_ans: float | None = None    # réponse directe de Bruno ; sinon calculé depuis l'année
    local_professionnel: bool | None = None
    etage_sans_ascenseur: bool | None = None
    hyper_centre_abf: bool | None = None

    @field_validator("annee_construction", mode="before")
    @classmethod
    def _annee(cls, v):
        n = nombre_ou_none(v)
        return int(n) if n and 1000 < n < 2100 else None

    @field_validator("age_logement_ans", mode="before")
    @classmethod
    def _age(cls, v):
        n = nombre_ou_none(v)
        return n if n is not None and 0 <= n < 1000 else None

    @field_validator("local_professionnel", "etage_sans_ascenseur", "hyper_centre_abf", mode="before")
    @classmethod
    def _bool(cls, v):
        return booleen_ou_none(v)


class Ouvrage(Souple):
    description: str = ""
    piece: str | None = None
    type: TypeOuvrage = "autre"
    materiau: Literal["alu", "pvc", "bois"] | None = None
    quantite: float | None = None
    largeur_cm: float | None = None
    hauteur_cm: float | None = None
    vantaux: int | None = None
    motorisation: Literal["electrique", "solaire", "manuelle"] | None = None
    depose_integrale: bool | None = None
    precisions: list[str] = Field(default_factory=list)

    @field_validator("type", mode="before")
    @classmethod
    def _type(cls, v):
        return v if v in TypeOuvrage.__args__ else "autre"

    @field_validator("materiau", "motorisation", mode="before")
    @classmethod
    def _choix(cls, v):
        v = str(v).strip().lower() if v not in (None, "") else None
        return v if v in ("alu", "pvc", "bois", "electrique", "solaire", "manuelle") else None

    @field_validator("quantite", "largeur_cm", "hauteur_cm", mode="before")
    @classmethod
    def _nombre(cls, v):
        n = nombre_ou_none(v)
        return n if n and n > 0 else None

    @field_validator("vantaux", mode="before")
    @classmethod
    def _vantaux(cls, v):
        n = nombre_ou_none(v)
        return int(n) if n and n > 0 else None

    @field_validator("depose_integrale", mode="before")
    @classmethod
    def _depose(cls, v):
        return booleen_ou_none(v)

    @field_validator("precisions", mode="before")
    @classmethod
    def _liste(cls, v):
        return [str(x) for x in v] if isinstance(v, list) else ([str(v)] if v else [])


class Extraction(Souple):
    client: str | None = None
    chantier: Chantier = Field(default_factory=Chantier)
    ouvrages: list[Ouvrage] = Field(default_factory=list)
    points_a_clarifier: list[str] = Field(default_factory=list)
    infos_hors_devis: list[str] = Field(default_factory=list)

    @field_validator("points_a_clarifier", "infos_hors_devis", mode="before")
    @classmethod
    def _liste(cls, v):
        return [str(x) for x in v] if isinstance(v, list) else ([str(v)] if v else [])


# ---------- Requêtes de l'API ----------

class DemandePreDevis(BaseModel):
    notes: str = Field(min_length=1, max_length=10_000, description="Notes de chantier collées ou dictées")


class DemandeChiffrage(BaseModel):
    """Recalcul sans LLM, après une correction de Bruno."""
    extraction: Extraction
    choix: dict[int, str] = Field(default_factory=dict,
                                  description="Produit choisi par ouvrage : {indice de l'ouvrage: référence}")
    depose_integrale: dict[int, bool] = Field(default_factory=dict,
                                              description="Réponse de Bruno sur la dépose, par ouvrage")
    sw: dict[str, float] = Field(default_factory=dict,
                                 description="Facteur solaire Sw donné par Bruno, par référence de produit")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2_000)
    historique: list[dict] = Field(default_factory=list, description="Messages renvoyés par la réponse précédente")
