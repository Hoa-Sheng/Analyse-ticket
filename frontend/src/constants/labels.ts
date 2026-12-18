// Seul endroit où vivent les libellés français des étapes et des emails.
import type { EmailKind, EmailStatus, Step } from '@/api/types'

export const STEP_LABELS: Record<Step, string> = {
  a_clarifier: 'À clarifier',
  a_faire: 'À faire',
  en_cours: 'En cours',
  info_manquante: 'Info manquante',
  a_valider: 'À valider',
  envoye: 'Envoyé',
  accepte: 'Accepté',
  refuse: 'Refusé',
}

/** Le parcours d'un devis, dans l'ordre. Les autres étapes sont hors parcours ou le terminent. */
export const JOURNEY_STEPS: readonly Step[] = [
  'a_faire',
  'en_cours',
  'a_valider',
  'envoye',
  'accepte',
]

export const EMAIL_STATUS_LABELS: Record<EmailStatus, string> = {
  brouillon: 'Brouillon',
  valide: 'Validé',
  envoye: 'Envoyé',
  echec: 'Échec de l’envoi',
  annule: 'Annulé',
}

export const EMAIL_KIND_LABELS: Record<EmailKind, string> = {
  envoi_devis: 'Envoi de devis',
  relance: 'Relance',
  demande_info: 'Demande d’information',
}

/** Texte du bouton qui fait passer un ticket à cette étape. */
export const STEP_ACTION_LABELS: Record<Step, string> = {
  a_clarifier: 'Remettre à clarifier',
  a_faire: 'Remettre à faire',
  en_cours: 'Passer en cours',
  info_manquante: 'Il manque une info',
  a_valider: 'Mettre à valider',
  envoye: 'Marquer comme envoyé',
  accepte: 'Le client a accepté',
  refuse: 'Marquer comme refusé',
}

/** Bouton qui crée un brouillon d'email, par type d'email. */
export const EMAIL_CREATE_LABELS: Record<EmailKind, string> = {
  envoi_devis: 'Préparer l’email du devis',
  relance: 'Préparer une relance',
  demande_info: 'Préparer une demande d’information',
}

export const ACTOR_LABELS = {
  bruno: 'Toi',
  serveur: 'Le système',
  assistant: 'L’assistant',
} as const

export const MAPPING_LABELS = {
  valide: 'Produit confirmé',
  a_valider: 'Produit à confirmer',
  aucun: 'Produit inconnu',
} as const

export const CHANTIER_LABELS = {
  age_logement_ans: 'Âge du logement (ans)',
  local_professionnel: 'Local professionnel',
  agencement_mobilier_pur: 'Agencement ou mobilier seul',
  depose_integrale: 'Dépose intégrale',
  etage_sans_ascenseur: 'Étage sans ascenseur',
  hyper_centre_abf: 'Hyper-centre ou zone ABF',
} as const

export const ISSUE_LABELS = {
  doublon: 'Doublon possible',
  date: 'Date du devis inconnue ou incomplète',
  montant: 'Montant illisible ou absent',
  tva: 'Taux de TVA inconnu',
  statut: 'Statut à clarifier',
} as const

export const APP_NAME = 'Ateliers Michel'
