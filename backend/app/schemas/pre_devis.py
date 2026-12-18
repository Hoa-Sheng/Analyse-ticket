"""Schémas du pré-devis (docs/api_contrat.md, section Pré-devis).

L'extraction a des champs en anglais, comme tout le contrat. Le LLM peut répondre avec les
noms français de son prompt (prompts/extraction_notes.md) : les alias acceptent les deux.
Le même schéma valide la sortie du LLM et ce que renvoie le front quand Bruno corrige
l'extraction : une valeur illisible devient « inconnue » (null) plutôt que de tout faire échouer.
"""
import uuid
from typing import Annotated, Literal

from pydantic import AliasChoices, BaseModel, Field, field_validator, model_validator

TypeOuvrage = Literal["fenetre", "porte_fenetre", "baie", "porte_entree", "volet_roulant",
                      "volet_battant", "agencement", "autre"]


def alias(*noms: str) -> AliasChoices:
    return AliasChoices(*noms)


def nombre_ou_none(valeur):
    if valeur in (None, "", "null"):
        return None
    try:
        n = float(str(valeur).replace(",", "."))
    except ValueError:
        return None
    return n if abs(n) < 100_000 else None   # écarte aussi l'infini et NaN, qui feraient échouer le calcul


def booleen_ou_none(valeur):
    if isinstance(valeur, bool) or valeur is None:
        return valeur
    return {"true": True, "vrai": True, "oui": True, "false": False, "faux": False, "non": False}.get(
        str(valeur).strip().lower())


def liste_de_textes(valeur) -> list[str]:
    return [str(x) for x in valeur] if isinstance(valeur, list) else ([str(valeur)] if valeur else [])


class Souple(BaseModel):
    """Ignore les champs inconnus ; les noms anglais et leurs alias français sont acceptés."""
    model_config = {"extra": "ignore", "populate_by_name": True, "coerce_numbers_to_str": True}

    @model_validator(mode="before")
    @classmethod
    def _null_vaut_absent(cls, data):
        """Un champ null prend sa valeur par défaut au lieu de faire échouer toute la lecture."""
        return {k: v for k, v in data.items() if v is not None} if isinstance(data, dict) else data


class Chantier(Souple):
    annee_construction: int | None = None
    age_logement_ans: float | None = None    # réponse directe de Bruno ; sinon calculé depuis l'année
    local_professionnel: bool | None = None
    agencement_mobilier_pur: bool | None = None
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

    @field_validator("local_professionnel", "agencement_mobilier_pur", "etage_sans_ascenseur", "hyper_centre_abf",
                     mode="before")
    @classmethod
    def _bool(cls, v):
        return booleen_ou_none(v)


def nouvel_id() -> str:
    return uuid.uuid4().hex[:8]


class Item(Souple):
    """Un ouvrage relevé dans les notes.

    `id` est attribué par le serveur après l'extraction (le LLM n'en donne pas) et renvoyé tel quel
    par le front : les réponses de Bruno (choix du produit, dépose) restent attachées au bon ouvrage
    même si des lignes sont supprimées ou réordonnées.
    """
    id: str = Field(default_factory=nouvel_id)
    description: str = ""
    room: str | None = Field(default=None, validation_alias=alias("room", "piece"))
    type: TypeOuvrage = "autre"
    material: Literal["alu", "pvc", "bois"] | None = Field(default=None, validation_alias=alias("material", "materiau"))
    quantity: float | None = Field(default=None, validation_alias=alias("quantity", "quantite"))
    width_cm: float | None = Field(default=None, validation_alias=alias("width_cm", "largeur_cm"))
    height_cm: float | None = Field(default=None, validation_alias=alias("height_cm", "hauteur_cm"))
    leaves: int | None = Field(default=None, validation_alias=alias("leaves", "vantaux"))
    motorisation: Literal["electrique", "solaire", "manuelle"] | None = None
    depose_integrale: bool | None = None
    details: list[str] = Field(default_factory=list, validation_alias=alias("details", "precisions"))
    # Conditions propres à cet ouvrage, qui remplacent celles du chantier (null = celles du chantier).
    # Ex. immeuble mixte : les fenêtres des logements en habitation, la vitrine du commerce en local
    # professionnel. Chaque ligne a ainsi sa propre TVA ; les totaux sont ventilés par taux.
    chantier_override: Chantier = Field(default_factory=Chantier,
                                        validation_alias=alias("chantier_override", "chantier_ligne"))

    @field_validator("id", mode="before")
    @classmethod
    def _id(cls, v):
        return str(v).strip() if v not in (None, "") and str(v).strip() else nouvel_id()

    @field_validator("type", mode="before")
    @classmethod
    def _type(cls, v):
        return v if v in TypeOuvrage.__args__ else "autre"

    @field_validator("material", "motorisation", mode="before")
    @classmethod
    def _choix(cls, v):
        v = str(v).strip().lower() if v not in (None, "") else None
        return v if v in ("alu", "pvc", "bois", "electrique", "solaire", "manuelle") else None

    @field_validator("quantity", "width_cm", "height_cm", mode="before")
    @classmethod
    def _nombre(cls, v):
        n = nombre_ou_none(v)
        return n if n and n > 0 else None

    @field_validator("leaves", mode="before")
    @classmethod
    def _vantaux(cls, v):
        n = nombre_ou_none(v)
        return int(n) if n and n > 0 else None

    @field_validator("depose_integrale", mode="before")
    @classmethod
    def _depose(cls, v):
        return booleen_ou_none(v)

    @field_validator("details", mode="before")
    @classmethod
    def _details(cls, v):
        return liste_de_textes(v)

    @field_validator("chantier_override", mode="before")
    @classmethod
    def _override(cls, v):
        return v if isinstance(v, (dict, Chantier)) else {}


class Extraction(Souple):
    client: str | None = None
    chantier: Chantier = Field(default_factory=Chantier)
    items: list[Item] = Field(default_factory=list, validation_alias=alias("items", "ouvrages"))
    to_clarify: list[str] = Field(default_factory=list, validation_alias=alias("to_clarify", "points_a_clarifier"))
    off_quote: list[str] = Field(default_factory=list, validation_alias=alias("off_quote", "infos_hors_devis"))

    @field_validator("to_clarify", "off_quote", mode="before")
    @classmethod
    def _listes(cls, v):
        return liste_de_textes(v)


# ---------- Requêtes de l'API ----------

class DemandePreDevis(BaseModel):
    notes: str = Field(min_length=1, max_length=10_000, description="Notes de chantier collées ou dictées")


class DemandeRecalcul(BaseModel):
    """Recalcul sans LLM, après une correction de Bruno. Les lignes sont désignées par leur `id`."""
    extraction: Extraction
    choices: dict[str, str] = Field(default_factory=dict, description="Produit choisi par ligne : {id: product_ref}")
    depose_integrale: dict[str, bool] = Field(default_factory=dict, description="Réponse sur la dépose : {id: bool}")
    sw: dict[str, Annotated[float, Field(ge=0, le=1)]] = Field(
        default_factory=dict, description="Facteur solaire donné par Bruno, entre 0 et 1 : {product_ref: Sw}")
