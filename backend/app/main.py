"""API du copilote des Ateliers Michel.

Lancement (depuis la racine du dépôt) :
    python -m uvicorn app.main:app --app-dir backend --reload
Documentation interactive : http://127.0.0.1:8000/docs
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from app.schemas.pre_devis import DemandeChiffrage, DemandePreDevis, Question
from app.services import llm
from app.services.agent import repondre
from app.services.graph import Graphe
from app.services.pre_devis import ExtractionInvalide, chiffrer, extraire

log = logging.getLogger(__name__)
etat: dict = {}


@asynccontextmanager
async def cycle_de_vie(app: FastAPI):
    etat["llm"] = llm.client_from_env()
    etat["graphe"] = Graphe.depuis_env()
    yield
    etat["graphe"].close()


app = FastAPI(title="Copilote Ateliers Michel", version="0.1.0", lifespan=cycle_de_vie,
              description="Pré-devis et questions au référentiel. Toutes les données sont fictives.")


def indisponible(error: Exception) -> HTTPException:
    log.warning("Service indisponible : %s", error)
    return HTTPException(503, f"Service indisponible : {error}")


@app.get("/sante", summary="Vérifie que l'API et le graphe répondent")
def sante() -> dict:
    try:
        etat["graphe"].driver.verify_connectivity()
    except Exception as error:   # noqa: BLE001 - toute erreur de connexion rend le service indisponible
        raise indisponible(error) from None
    return {"api": "ok", "graphe": "ok"}


@app.post("/pre-devis", summary="Notes de chantier → pré-devis chiffré en brouillon")
def creer_pre_devis(demande: DemandePreDevis) -> dict:
    """Le LLM structure les notes ; le code trouve les produits candidats et chiffre chaque ligne.
    La fiche renvoyée est un brouillon : Bruno choisit les produits, répond aux questions et valide."""
    graphe = etat["graphe"]
    try:
        extraction = extraire(demande.notes, etat["llm"])
    except llm.AllProvidersFailed as error:
        raise indisponible(error) from None
    except ExtractionInvalide as error:
        raise HTTPException(502, str(error)) from None
    return chiffrer(extraction, graphe.referentiel(), graphe.aujourd_hui())


@app.post("/pre-devis/chiffrer", summary="Recalcule un pré-devis après les corrections de Bruno (sans LLM)")
def rechiffrer(demande: DemandeChiffrage) -> dict:
    """À appeler quand Bruno choisit un autre produit, répond à une question ou corrige l'extraction :
    renvoyer l'`extraction` de la fiche (modifiée si besoin) avec ses `choix`."""
    graphe = etat["graphe"]
    return chiffrer(demande.extraction, graphe.referentiel(), graphe.aujourd_hui(),
                    demande.choix, demande.depose_integrale, demande.sw)


@app.post("/question", summary="Question au référentiel, réponse sourcée")
def poser_question(demande: Question) -> dict:
    try:
        reponse = repondre(demande.question, etat["llm"], etat["graphe"], demande.historique)
    except llm.AllProvidersFailed as error:
        raise indisponible(error) from None
    return {"reponse": reponse.texte, "fournisseur_llm": reponse.fournisseur,
            "outils": reponse.outils, "historique": reponse.historique}
