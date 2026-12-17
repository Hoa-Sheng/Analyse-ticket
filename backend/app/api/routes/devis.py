"""Routes du pré-devis (docs/api_contrat.md, section Pré-devis)."""
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_graphe, get_llm
from app.api.erreurs import erreur
from app.schemas.pre_devis import DemandePreDevis, DemandeRecalcul
from app.services import llm
from app.services.graph import Graphe
from app.services.pre_devis import ExtractionInvalide, chiffrer, extraire

router = APIRouter(prefix="/pre-devis", tags=["pré-devis"])


@router.post("", summary="Notes de chantier → pré-devis chiffré en brouillon")
def creer_pre_devis(demande: DemandePreDevis, client: Annotated[llm.LLMClient, Depends(get_llm)],
                    graphe: Annotated[Graphe, Depends(get_graphe)]) -> dict:
    """Le LLM structure les notes ; le code trouve les produits candidats et chiffre chaque ligne.
    La fiche renvoyée est un brouillon : Bruno choisit les produits, répond aux questions et valide."""
    try:
        extraction = extraire(demande.notes, client)
    except ExtractionInvalide:
        raise erreur(502, "extraction_illisible",
                     "Les notes n'ont pas pu être lues automatiquement. Réessaie ou reformule-les.") from None
    return chiffrer(extraction, graphe.referentiel(), graphe.aujourd_hui())


@router.post("/recalcul", summary="Recalcule un pré-devis après les corrections de Bruno (sans LLM)")
def recalculer(demande: DemandeRecalcul, graphe: Annotated[Graphe, Depends(get_graphe)]) -> dict:
    """À appeler quand Bruno choisit un autre produit, répond à une question ou corrige l'extraction :
    renvoyer l'`extraction` de la fiche (modifiée si besoin) avec `choices`, `depose_integrale` et `sw`."""
    return chiffrer(demande.extraction, graphe.referentiel(), graphe.aujourd_hui(),
                    demande.choices, demande.depose_integrale, demande.sw)
