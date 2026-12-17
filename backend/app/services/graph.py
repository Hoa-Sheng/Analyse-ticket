"""Accès au graphe de connaissances (Neo4j) et outils exposés au LLM.

Chaque outil lit le graphe, applique la logique de regles.py et renvoie un dictionnaire
sérialisable en JSON, avec les sources (feuille et ligne du classeur, texte réglementaire)
pour que la réponse puisse les citer. Modèle du graphe : graph/ontologie.md.
"""
import unicodedata
from datetime import date

from app.services import regles
from app.services.llm import read_env


def natif(valeur):
    """Convertit les dates Neo4j en dates Python, récursivement."""
    if hasattr(valeur, "to_native"):
        return valeur.to_native()
    if isinstance(valeur, dict):
        return {k: natif(v) for k, v in valeur.items()}
    if isinstance(valeur, list):
        return [natif(v) for v in valeur]
    return valeur


def normaliser(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode()
    return sans_accents.lower()


class Graphe:
    def __init__(self, driver, database: str | None = None, aujourd_hui=date.today):
        self.driver, self.database, self.aujourd_hui = driver, database, aujourd_hui

    @classmethod
    def depuis_env(cls, env: dict | None = None) -> "Graphe":
        from neo4j import GraphDatabase

        env = read_env() if env is None else env
        if not env.get("NEO4J_URI") or not env.get("NEO4J_PASSWORD"):
            raise ConnectionError("NEO4J_URI et NEO4J_PASSWORD sont nécessaires dans .env (voir .env.example)")
        from neo4j.exceptions import AuthError, ServiceUnavailable

        # Notifications coupées : « propriété sw inexistante » est normal (Sw vide pour les 14 produits).
        driver = GraphDatabase.driver(env["NEO4J_URI"], auth=(env.get("NEO4J_USER") or "neo4j", env["NEO4J_PASSWORD"]),
                                      notifications_min_severity="OFF")
        try:
            driver.verify_connectivity()
        except ServiceUnavailable:
            driver.close()
            raise ConnectionError(f"Neo4j injoignable à {env['NEO4J_URI']} : l'instance est-elle démarrée ?") from None
        except AuthError:
            driver.close()
            raise ConnectionError("Neo4j refuse les identifiants : vérifier NEO4J_USER et NEO4J_PASSWORD dans .env") from None
        return cls(driver, env.get("NEO4J_DATABASE") or None)

    def close(self) -> None:
        self.driver.close()

    def _lire(self, requete: str, **params) -> list[dict]:
        records, _, _ = self.driver.execute_query(requete, params, database_=self.database, routing_="r")
        return [natif(r.data()) for r in records]

    # ---------- Lectures ----------

    def _produit(self, ref: str) -> dict | None:
        lignes = self._lire("""
            MATCH (p:Produit {ref: $ref})-[:APPARTIENT_A]->(c:Categorie)
            MATCH (p)-[:FOURNI_PAR]->(f:Fournisseur)
            OPTIONAL MATCH (p)-[:DOCUMENTE_PAR]->(sc:SourceCatalogue)
            OPTIONAL MATCH (f)-[:A_NEGOCIE]->(a:AccordCadre)
            OPTIONAL MATCH (p)-[e:EVALUE_POUR]->(r:Regle)
            RETURN p {.*} AS produit, c.nom AS categorie, f {.*} AS fournisseur, sc.texte AS source_catalogue,
                   collect(DISTINCT a {.*}) AS accords, collect(DISTINCT e {.*, regle: r.code}) AS evaluations
            """, ref=ref)
        return lignes[0] if lignes else None

    def _regles_categorie(self, categorie: str) -> list[dict]:
        return self._lire("""
            MATCH (:Categorie {nom: $categorie})<-[:S_APPLIQUE_A]-(r:Regle)
            OPTIONAL MATCH (r)-[:EXIGE]->(k:Condition)
            OPTIONAL MATCH (r)-[:FONDEE_SUR]->(s:SourceReglementaire)
            RETURN r {.*} AS regle, collect(DISTINCT k {.*}) AS conditions, s.texte AS source
            ORDER BY regle.code
            """, categorie=categorie)

    def _introuvable(self, ref: str) -> dict:
        return {"erreur": f"Produit « {ref} » introuvable dans le référentiel.",
                "consigne": "Utiliser chercher_produits pour trouver la bonne référence, ne pas en inventer."}

    def referentiel(self) -> dict:
        """Tout le référentiel en deux requêtes, pour chiffrer un pré-devis sans requête par ligne.

        produits : [{produit, categorie, fournisseur, source_catalogue, accords, evaluations}]
        regles_par_categorie : {categorie: [{regle, conditions, source}]}
        """
        produits = self._lire("""
            MATCH (p:Produit)-[:APPARTIENT_A]->(c:Categorie), (p)-[:FOURNI_PAR]->(f:Fournisseur)
            OPTIONAL MATCH (p)-[:DOCUMENTE_PAR]->(sc:SourceCatalogue)
            OPTIONAL MATCH (f)-[:A_NEGOCIE]->(a:AccordCadre)
            OPTIONAL MATCH (p)-[e:EVALUE_POUR]->(r:Regle)
            RETURN p {.*} AS produit, c.nom AS categorie, f {.*} AS fournisseur, sc.texte AS source_catalogue,
                   collect(DISTINCT a {.*}) AS accords, collect(DISTINCT e {.*, regle: r.code}) AS evaluations
            ORDER BY produit.ref
            """)
        lignes = self._lire("""
            MATCH (c:Categorie)<-[:S_APPLIQUE_A]-(r:Regle)
            OPTIONAL MATCH (r)-[:EXIGE]->(k:Condition)
            OPTIONAL MATCH (r)-[:FONDEE_SUR]->(s:SourceReglementaire)
            RETURN c.nom AS categorie, r {.*} AS regle, collect(DISTINCT k {.*}) AS conditions, s.texte AS source
            ORDER BY categorie, regle.code
            """)
        par_categorie: dict[str, list[dict]] = {}
        for l in lignes:
            par_categorie.setdefault(l.pop("categorie"), []).append(l)
        return {"produits": produits, "regles_par_categorie": par_categorie}

    # ---------- Outils ----------

    def chercher_produits(self, recherche: str) -> dict:
        """Produits dont la référence, la désignation, la catégorie ou le fournisseur contient les mots donnés."""
        produits = self._lire("""
            MATCH (p:Produit)-[:APPARTIENT_A]->(c:Categorie), (p)-[:FOURNI_PAR]->(f:Fournisseur)
            RETURN p.ref AS ref, p.designation AS designation, c.nom AS categorie, f.nom AS fournisseur,
                   p.prix_vente_base_ht AS prix_vente_base_ht, p.type_mesure AS type_mesure,
                   p.mesure_thermique AS mesure_thermique
            ORDER BY p.ref
            """)
        mots = [m for m in normaliser(recherche).replace("-", " ").split() if len(m) > 1]
        scores = []
        for p in produits:
            texte = normaliser(" ".join(str(p[k]) for k in ("ref", "designation", "categorie", "fournisseur")))
            texte = texte.replace("-", " ")
            score = sum(m in texte for m in mots)
            if score:
                scores.append((score, p))
        scores.sort(key=lambda s: -s[0])
        meilleurs = [p for s, p in scores if s == scores[0][0]] if scores else []
        return {"recherche": recherche, "produits": meilleurs or produits,
                "note": None if meilleurs else "Aucun produit ne correspond : voici tout le catalogue."}

    def fiche_produit(self, ref: str) -> dict:
        """Caractéristiques, prix, sources, évaluations RGE et accords du fournisseur."""
        lu = self._produit(ref)
        if not lu:
            return self._introuvable(ref)
        accords = [regles.etat_accord(a, self.aujourd_hui()) for a in lu["accords"]]
        fournisseur = lu["fournisseur"]
        produit = lu["produit"]
        return {"produit": produit, "categorie": lu["categorie"], "fournisseur": fournisseur["nom"],
                "sources": [s for s in (regles.source_classeur(produit["feuille"], produit["ligne"]),
                                        regles.source_texte(lu["source_catalogue"])) if s],
                "fournisseur_interne": fournisseur.get("interne"), "source_catalogue": lu["source_catalogue"],
                "evaluations_rge": lu["evaluations"],
                "accords": accords or ("Fabrication interne : pas d'accord nécessaire." if fournisseur.get("interne")
                                       else "Aucun accord-cadre : hors accord.")}

    def taux_tva(self, ref: str, chantier: dict | None = None, sw: float | None = None) -> dict:
        """Taux de TVA d'un produit selon les informations du chantier données par Bruno."""
        lu = self._produit(ref)
        if not lu:
            return self._introuvable(ref)
        evaluations = {e["regle"]: e for e in lu["evaluations"]}
        return regles.evaluer_tva(lu["produit"], lu["categorie"], self._regles_categorie(lu["categorie"]),
                                  evaluations, chantier or {}, sw)

    def temps_pose(self, ref: str, chantier: dict | None = None) -> dict:
        """Temps de pose et main-d'œuvre, avec les majorations de chantier."""
        lu = self._produit(ref)
        if not lu:
            return self._introuvable(ref)
        return regles.evaluer_majorations(lu["produit"], self._regles_categorie(lu["categorie"]),
                                          chantier or {}, lu["categorie"])

    def evaluations_rge(self, statut: str | None = None, a_la_limite: bool | None = None) -> dict:
        """Évaluations RGE des produits, filtrées par statut ou produits au seuil."""
        lignes = self._lire("""
            MATCH (p:Produit)-[e:EVALUE_POUR]->(r:Regle)
            WHERE ($statut IS NULL OR e.statut = $statut) AND ($limite IS NULL OR e.a_la_limite = $limite)
            RETURN p.ref AS produit, p.designation AS designation, r.code AS regle, e.statut AS statut,
                   p.type_mesure AS grandeur, e.mesure AS mesure, r.operateur + ' ' + toString(e.seuil) AS seuil,
                   e.marge AS marge, e.a_la_limite AS a_la_limite, p.sw AS sw, r.seuil_sw AS seuil_sw
            ORDER BY r.code, p.ref
            """, statut=statut, limite=a_la_limite)
        return {"filtre": {"statut": statut, "a_la_limite": a_la_limite}, "nombre": len(lignes), "evaluations": lignes,
                "sources": [regles.source_texte("Calcul du graphe : mesure de Grille_Tarifs_Fournisseurs "
                                                "comparée au seuil de Regles_RGE_2026")]}

    def fiche_regle(self, code: str) -> dict:
        """Une règle : seuils, taux, conditions, catégories visées et source réglementaire."""
        lignes = self._lire("""
            MATCH (r:Regle {code: $code})
            OPTIONAL MATCH (r)-[:EXIGE]->(k:Condition)
            OPTIONAL MATCH (r)-[:S_APPLIQUE_A]->(c:Categorie)
            OPTIONAL MATCH (r)-[:FONDEE_SUR]->(s:SourceReglementaire)
            RETURN r {.*} AS regle, collect(DISTINCT k {.*}) AS conditions,
                   collect(DISTINCT c.nom) AS categories, s.texte AS source_reglementaire
            """, code=code)
        if not lignes:
            codes = [l["code"] for l in self._lire("MATCH (r:Regle) RETURN r.code AS code ORDER BY code")]
            return {"erreur": f"Règle « {code} » introuvable.", "regles_existantes": codes}
        fiche = lignes[0]
        regle = fiche["regle"]
        return fiche | {"sources": [s for s in (regles.source_classeur(regle["feuille"], regle["ligne"]),
                                                regles.source_texte(fiche["source_reglementaire"])) if s]}

    def accords_fournisseurs(self, expire_sous_jours: int | None = None) -> dict:
        """Accords-cadres avec leur état et les jours restants."""
        lignes = self._lire("MATCH (:Fournisseur)-[:A_NEGOCIE]->(a:AccordCadre) RETURN a {.*} AS a ORDER BY a.date_fin")
        accords = [regles.etat_accord(l["a"], self.aujourd_hui()) for l in lignes]
        if expire_sous_jours is not None:
            accords = [a for a in accords if a["etat"] == "actif" and a["jours_restants"] <= expire_sous_jours]
        return {"date_du_jour": self.aujourd_hui().isoformat(), "accords": accords}


# ---------- Description des outils pour le LLM (format OpenAI) ----------

CHANTIER = {
    "type": "object",
    "description": "Informations du chantier données par Bruno. Ne remplir que ce qu'il a dit ou "
                   "ce qui s'en déduit sans doute possible ; laisser absent ce qui est inconnu.",
    "properties": {
        "age_logement_ans": {"type": "number", "description": "Âge du bâtiment en années"},
        "local_professionnel": {"type": "boolean", "description": "Vrai pour un local professionnel, "
                                "faux pour un logement (habitation)"},
        "agencement_mobilier_pur": {"type": "boolean", "description": "Dressing ou meuble sur mesure"},
        "depose_integrale": {"type": "boolean", "description": "Dépose intégrale de l'ancien dormant"},
        "etage_sans_ascenseur": {"type": "boolean", "description": "2e étage ou plus sans ascenseur"},
        "hyper_centre_abf": {"type": "boolean", "description": "Hyper-centre piéton ou zone ABF"},
    },
}


def outil(nom: str, description: str, proprietes: dict, requis: list[str]) -> dict:
    return {"type": "function", "function": {"name": nom, "description": description, "parameters": {
        "type": "object", "properties": proprietes, "required": requis}}}


OUTILS = [
    outil("chercher_produits", "Trouve des produits du catalogue à partir de mots (type, matériau, "
          "fournisseur, référence partielle). À utiliser dès que Bruno ne donne pas une référence exacte.",
          {"recherche": {"type": "string"}}, ["recherche"]),
    outil("fiche_produit", "Fiche complète d'un produit : dimensions, prix d'achat et de vente, coefficient, "
          "temps de pose, performance thermique, source catalogue, évaluations RGE, accords du fournisseur.",
          {"ref": {"type": "string", "description": "Référence exacte, ex. KL-FEN-ALU-01"}}, ["ref"]),
    outil("taux_tva", "Détermine le taux de TVA d'un produit sur un chantier, règle par règle. "
          "Renvoie le taux, ou les informations à demander à Bruno.",
          {"ref": {"type": "string"}, "chantier": CHANTIER,
           "sw": {"type": "number", "description": "Facteur solaire Sw, seulement si Bruno l'a donné"}}, ["ref"]),
    outil("temps_pose", "Temps de pose et coût de main-d'œuvre d'un produit, avec les majorations de chantier "
          "(dépose intégrale, étage sans ascenseur, hyper-centre/ABF).",
          {"ref": {"type": "string"}, "chantier": CHANTIER}, ["ref"]),
    outil("evaluations_rge", "Liste les évaluations RGE (mesure thermique comparée au seuil). Filtres optionnels.",
          {"statut": {"type": "string", "enum": ["conforme", "non_conforme", "indetermine"]},
           "a_la_limite": {"type": "boolean", "description": "Vrai pour les produits pile au seuil"}}, []),
    outil("fiche_regle", "Détail d'une règle (RGE, TVA ou majoration) : seuil, taux, conditions, catégories, "
          "source réglementaire, ligne du classeur.",
          {"code": {"type": "string", "description": "Code exact, ex. RGE-BAIE-02"}}, ["code"]),
    outil("accords_fournisseurs", "Accords-cadres fournisseurs : état, remise, date de fin, jours restants.",
          {"expire_sous_jours": {"type": "integer", "description": "Ne garder que les accords actifs "
                                 "qui expirent dans ce nombre de jours"}}, []),
]
