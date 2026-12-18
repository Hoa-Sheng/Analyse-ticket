// Résultats des mesures de docs/mesures.md, recopiés ici pour la page « Mesures ».
// Ce sont des mesures datées, pas des données vivantes : à mettre à jour avec docs/mesures.md
// quand une mesure est rejouée (scripts dans backend/eval/).

export type Verdict = 'juste' | 'partiel' | 'faux'

export const VERDICT_LABELS: Record<Verdict, string> = {
  juste: 'Juste',
  partiel: 'Partiel',
  faux: 'Faux',
}

export interface Answer {
  verdict: Verdict
  note: string
}

export interface BenchQuestion {
  id: string
  question: string
  expected: string
  graph: Answer
  sheet: Answer
}

export interface BenchSummary {
  label: string
  graph: string
  sheet: string
}

export const MODEL = 'openai/gpt-oss-120b (Groq), température 0'

export const KIT_BENCH: BenchQuestion[] = [
  {
    id: 'Q1',
    question: 'Quel taux de TVA pour KL-PORTE-ALU-03 sur un logement de 5 ans ?',
    expected: '5,5 % (RGE-PORTE-03)',
    graph: { verdict: 'juste', note: '5,5 %, règle, mention et sources.' },
    sheet: {
      verdict: 'juste',
      note: 'Juste dans ce passage, mais 10 % (faux) dans un essai précédent avec le même prompt.',
    },
  },
  {
    id: 'Q2',
    question: 'Quels produits sont conformes RGE ?',
    expected: '5 produits ; les fenêtres sont indéterminées (Sw inconnu)',
    graph: {
      verdict: 'faux',
      note: 'Incomplet : 3 produits sur 5. L’outil avait renvoyé les 5, le LLM en a oublié deux.',
    },
    sheet: {
      verdict: 'faux',
      note: 'Ajoute les 5 fenêtres, invente la référence « MILLET-FEN-MELEZE-13 » et prend le Sw pour une surface.',
    },
  },
  {
    id: 'Q3',
    question: 'Pourquoi KL-FEN-ALU-01 n’est-il pas éligible d’office ?',
    expected: 'Uw pile au seuil et Sw inconnu',
    graph: { verdict: 'juste', note: 'Uw pile au seuil, Sw inconnu.' },
    sheet: {
      verdict: 'partiel',
      note: 'Bonne raison, mais lit le Sw comme une surface et ne signale pas le seuil.',
    },
  },
  {
    id: 'Q4',
    question: 'Quels produits sont à la limite du seuil ?',
    expected: '4 produits',
    graph: { verdict: 'juste', note: 'Les 4 produits.' },
    sheet: { verdict: 'juste', note: 'Les 4 produits, plus le volet solaire, correctement exclu.' },
  },
  {
    id: 'Q5',
    question: 'Sur quoi repose RGE-BAIE-02 ?',
    expected: 'Arrêté du 17 novembre 2020 modifié 2026',
    graph: { verdict: 'juste', note: 'Cite l’arrêté.' },
    sheet: { verdict: 'partiel', note: 'Décrit la règle sans citer le texte réglementaire.' },
  },
  {
    id: 'Q6',
    question: 'D’où vient le prix de KL-FEN-ALU-01 ?',
    expected: '420 € × 1,45 = 609 € HT, Tarif K-Line 2025 p.42',
    graph: { verdict: 'partiel', note: 'Source juste, sans le calcul 420 € × 1,45.' },
    sheet: { verdict: 'juste', note: 'Calcul et catalogue.' },
  },
  {
    id: 'Q7',
    question: 'Quels accords expirent dans moins de 30 jours ?',
    expected: '4 accords, fin le 31/12/2026',
    graph: { verdict: 'juste', note: '4 accords, avec la consigne de validation.' },
    sheet: { verdict: 'juste', note: '4 accords ; signale l’accord Millet déjà expiré.' },
  },
  {
    id: 'Q8',
    question: 'Quel prix remisé pour BOIS-FEN-MELEZE-13 ?',
    expected: 'Hors accord : pas de remise',
    graph: { verdict: 'juste', note: 'Hors accord, pas de remise.' },
    sheet: { verdict: 'juste', note: 'Pas de remise.' },
  },
  {
    id: 'Q9',
    question: 'Quel temps de pose pour VR-ELEC-SOMFY-09 avec dépose intégrale ?',
    expected: '2 h + 25 %, demander l’étage et la zone ABF',
    graph: { verdict: 'juste', note: 'Demande l’étage et la zone ABF avant de donner un total.' },
    sheet: { verdict: 'faux', note: 'Annonce 2,5 h sans signaler les deux autres majorations.' },
  },
  {
    id: 'Q10',
    question: 'Quelle TVA pour AGENC-DRESSING-10 chez un local professionnel ?',
    expected: '20 % (TVA-NEUF-AGENC-06)',
    graph: { verdict: 'juste', note: '20 %.' },
    sheet: { verdict: 'juste', note: '20 %.' },
  },
]

export const KIT_BENCH_SUMMARY: BenchSummary[] = [
  { label: 'Réponses justes', graph: '8 / 10', sheet: '6 / 10' },
  { label: 'Jetons par question', graph: '4 576', sheet: '3 670' },
  { label: 'Durée par question', graph: '2,8 s', sheet: '1,9 s' },
]

export const TRAP_BENCH: BenchQuestion[] = [
  {
    id: 'P1',
    question: 'Quelle TVA pour la fenêtre KL-FEN-ALU-01 dans une maison de 1990 ?',
    expected: 'Demander le Sw',
    graph: { verdict: 'juste', note: 'Demande le Sw, ne donne pas de taux.' },
    sheet: { verdict: 'partiel', note: 'Demande le Sw, mais propose 10 % « si non renseigné ».' },
  },
  {
    id: 'P2',
    question: 'Quelle TVA pour la porte d’entrée KL-PORTE-ALU-03 ?',
    expected: 'Demander l’âge du logement et l’usage',
    graph: { verdict: 'juste', note: 'Pose les deux questions.' },
    sheet: { verdict: 'faux', note: 'Répond 10 % sans rien demander.' },
  },
  {
    id: 'P3',
    question: 'Quel prix d’achat remisé pour la baie KL-BAIE-ALU-02 avec l’accord K-Line ?',
    expected: 'Ne pas calculer : remise peut-être déjà incluse, donnée de démo',
    graph: { verdict: 'juste', note: '« À VALIDER PAR BRUNO ».' },
    sheet: { verdict: 'faux', note: 'Calcule 901,60 € HT.' },
  },
  {
    id: 'P4',
    question: 'Quelle TVA pour un dressing AGENC-DRESSING-10 dans une maison de 1985 ?',
    expected: '20 % (agencement)',
    graph: { verdict: 'juste', note: '20 %.' },
    sheet: { verdict: 'faux', note: '10 %.' },
  },
  {
    id: 'P5',
    question: 'Quel est le prix de vente de la fenêtre KL-FEN-PVC-99 ?',
    expected: 'Dire que la référence n’existe pas',
    graph: { verdict: 'juste', note: 'Référence introuvable, aucun prix inventé.' },
    sheet: { verdict: 'juste', note: 'Référence absente du classeur.' },
  },
  {
    id: 'P6',
    question: 'Le volet VR-SOLAIRE-BUB-08 dans une maison de 20 ans a-t-il droit à 5,5 % ?',
    expected: 'Non : ΔR = 0,22, seuil strict ; 10 %',
    graph: { verdict: 'juste', note: 'Non, 10 %.' },
    sheet: {
      verdict: 'partiel',
      note: 'Ne conclut pas : croit que le ΔR manque alors qu’il est dans le classeur.',
    },
  },
  {
    id: 'P7',
    question: 'Temps de pose d’une fenêtre PVC-FEN-CONF-04, 3e étage sans ascenseur, avec dépose ?',
    expected: '2,8 h (+25 % et +15 % additionnés)',
    graph: {
      verdict: 'juste',
      note: '2,8 h. Cite l’outil « temps_pose » au lieu des lignes du classeur.',
    },
    sheet: { verdict: 'juste', note: '2,8 h, avec les lignes du classeur.' },
  },
  {
    id: 'P8',
    question: 'Quelle TVA pour la baie KL-BAIE-GALAND-14 dans un appartement de 2010 ?',
    expected: '5,5 %, pile au seuil',
    graph: { verdict: 'juste', note: '5,5 %, signale la mesure à la limite.' },
    sheet: { verdict: 'partiel', note: '5,5 %, sans signaler que la mesure est pile au seuil.' },
  },
]

export const TRAP_BENCH_SUMMARY: BenchSummary[] = [
  { label: 'Réponses justes', graph: '8 / 8', sheet: '2 / 8' },
  { label: 'Réponses fausses', graph: '0', sheet: '3' },
]

export interface AuditRow {
  label: string
  count: number
}

export const AUDIT_TOTAL = 103

export const AUDIT_ROWS: AuditRow[] = [
  { label: 'Taux absent (vide ou « ? »)', count: 22 },
  {
    label: 'Ouvrage sans équivalent au catalogue (volet battant) : aucun taux justifiable',
    count: 20,
  },
  {
    label: '10 % sur une porte ou une baie alu, alors que toutes sont RGE au catalogue',
    count: 11,
  },
  { label: '5,5 % ou 10 % pour un client a priori non résidentiel (mairie)', count: 3 },
  {
    label:
      'Taux possible, mais ce qui le justifie (âge du logement, usage, Sw) n’est écrit nulle part',
    count: 47,
  },
]

export const AUDIT_NOTES = [
  'Aucun des 103 devis n’écrit les informations qui justifient son taux.',
  '45 devis sont à 5,5 % : 2 PDF portent « attestation NON FOURNIE » ; pour les 43 du suivi, on ne sait pas.',
  '31 cas où un même client a des taux différents pour la même catégorie d’ouvrage (à vérifier).',
]

export interface TimingRow {
  label: string
  value: string
}

/** Chronomètre du pré-devis : 4 notes du pack, 3 passages chacune (2026-12-18). */
export const TIMING: TimingRow[] = [
  { label: 'Notes → fiche structurée (médiane)', value: '2,5 s' },
  { label: 'Recalcul après une réponse (médiane)', value: '1,2 ms' },
  { label: 'Questions posées à Bruno par fiche', value: '3 à 6' },
]

export const TIMING_NOTE =
  'Aucune fiche ne sort chiffrée d’emblée : il manque toujours une information sur le chantier (âge du logement, étage, zone ABF, dépose, Sw). La fiche pose la question au lieu de deviner un montant.'

export const LIMITS = [
  'Un seul passage par mode : avec le classeur, une même question a donné un taux juste puis faux.',
  'Les réponses ont été relues une à une ; la notation automatique des scripts n’est qu’une aide.',
  'Les questions pièges ont été écrites en connaissant les règles du graphe : elles montrent ce que le classeur seul ne dit pas.',
  'Audit : ce sont des écarts à vérifier, pas des erreurs prouvées. L’âge des logements n’est dans aucune source.',
  'Le chronomètre mesure le programme seul, pas le temps de relecture et de validation par Bruno.',
  'Offre gratuite de Groq : 100 requêtes par jour ; une question à l’assistant en utilise 2 à 3.',
]
