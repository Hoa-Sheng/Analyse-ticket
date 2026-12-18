"""Classement des produits candidats d'un pré-devis (pre_devis.classer) : score, atouts, écarts."""

import pytest
from app.schemas.pre_devis import Item
from app.services.pre_devis import classer, comparer_dimensions


def product(name: str, category="Fenêtres Alu", width=240, height=215) -> dict:
    return {
        "produit": {"designation": name, "largeur_cm": width, "hauteur_cm": height},
        "categorie": category,
        "fournisseur": {"nom": "Kline"},
    }


def item(**fields) -> Item:
    return Item.model_validate(fields)


def test_everything_asked_adds_up():
    score, pros, cons = classer(
        item(type="porte_fenetre", material="alu", leaves=2),
        product("Porte-fenêtre alu 2 vantaux"),
    )
    assert (score, cons) == (3 + 2 + 1, [])
    assert pros == [
        "Matériau alu comme demandé",
        "Porte-fenêtre comme demandé",
        "2 vantail(aux) comme demandé",
    ]


def test_wrong_material_is_a_penalty():
    score, _, cons = classer(item(material="bois"), product("Fenêtre alu"))
    assert (score, cons) == (-3, ["alu au lieu de bois demandé"])


@pytest.mark.parametrize(
    ("asked", "name", "con"),
    [
        ("porte_fenetre", "Fenêtre alu", "Fenêtre, pas une porte-fenêtre"),
        ("fenetre", "Porte-fenêtre alu", "Porte-fenêtre, pas une fenêtre"),
    ],
)
def test_window_and_french_window_are_not_mixed_up(asked, name, con):
    score, _, cons = classer(item(type=asked), product(name))
    assert (score, cons) == (-2, [con])


def test_wrong_number_of_leaves():
    score, _, cons = classer(item(leaves=3), product("Fenêtre alu 2 vantaux"))
    assert (score, cons) == (-1, ["2 vantail(aux) au lieu de 3"])


def test_motorisation_asked():
    shutter = product("Volet roulant motorisé", category="Volets Roulants")
    assert classer(item(motorisation="electrique"), shutter)[0] == 2
    score, _, cons = classer(item(motorisation="solaire"), shutter)
    assert (score, cons) == (-2, ["Motorisation electrique au lieu de solaire"])
    assert classer(item(motorisation="manuelle"), shutter)[0] == 0


def test_brand_named_in_the_notes():
    score, pros, _ = classer(item(details=["marque Kline"]), product("Fenêtre"))
    assert (score, pros) == (1, ["Marque demandée (Kline)"])


@pytest.mark.parametrize(
    ("width", "height", "close"),
    [(215, 240, True), (245, 215, True), (246, 215, False)],
)
def test_dimensions_ignore_order_within_5_cm(width, height, close):
    text, near = comparer_dimensions(item(width_cm=width, height_cm=height), product("F")["produit"])
    assert near is close
    assert text.endswith("proches du standard (240 × 215 cm)" if close else ": prix à valider")


def test_one_dimension_is_compared_to_the_closest_side():
    text, near = comparer_dimensions(item(width_cm=217), product("F")["produit"])
    assert near and text.startswith("Dimensions relevées (217 cm)")
    assert comparer_dimensions(item(), product("F")["produit"]) == (None, False)
