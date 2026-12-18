import { beforeEach, expect, test, vi } from 'vitest'
import { ApiError, type Email } from '@/api'
import * as api from '@/api'
import { useEmailReview } from './useEmailReview'

vi.mock('@/api', async (original) => ({
  ...(await original<typeof import('@/api')>()),
  getEmail: vi.fn(),
  patchEmail: vi.fn(),
  validateEmail: vi.fn(),
  sendEmail: vi.fn(),
}))

const known = <T>(value: T | null) => ({ value, raw: null, missing: null })
const email = (over: Partial<Email> = {}): Email => ({
  id: 1,
  ticket_id: 7,
  kind: 'envoi_devis',
  status: 'brouillon',
  recipient: 'durand@example.com',
  subject: 'Votre devis',
  body: 'Bonjour',
  sent_at: null,
  simulated: true,
  amount_ht: known(1200),
  tva_pct: known(10),
  sources: [],
  alerts: [],
  version: 1,
  validated_at: null,
  error: null,
  ...over,
})

async function open(e: Email) {
  vi.mocked(api.getEmail).mockResolvedValue(e)
  const review = useEmailReview(1)
  await review.load()
  return review
}

beforeEach(() => vi.resetAllMocks())

test('on ne peut pas valider avec une modification non enregistrée', async () => {
  const r = await open(email())
  expect(r.canValidate.value).toBe(true)
  r.form.body = 'Bonjour Mme Durand'
  expect(r.dirty.value).toBe(true)
  await r.validate()
  expect(api.validateEmail).not.toHaveBeenCalled()
})

test('modifier un email validé annule la validation et le dit', async () => {
  const r = await open(email({ status: 'valide' }))
  r.form.subject = 'Autre objet'
  vi.mocked(api.patchEmail).mockResolvedValue(
    email({ status: 'brouillon', subject: 'Autre objet', version: 2, validation_cancelled: true }),
  )
  await r.save()
  expect(api.patchEmail).toHaveBeenCalledWith(1, { version: 1, subject: 'Autre objet' })
  expect(r.validationCancelled.value).toBe(true)
  expect(r.canSend.value).toBe(false)
})

test('une version périmée garde ce que Bruno a tapé jusqu’à son choix', async () => {
  const r = await open(email())
  r.form.body = 'Mon texte'
  vi.mocked(api.patchEmail).mockRejectedValue(new ApiError(409, 'version_perimee', 'Périmée'))
  await r.save()
  expect(r.stale.value).toBe(true)
  expect(r.form.body).toBe('Mon texte')

  vi.mocked(api.getEmail).mockResolvedValue(
    email({ version: 5, body: 'Texte du serveur', subject: 'Objet du serveur' }),
  )
  await r.reload(true)
  expect(r.form.body).toBe('Mon texte')
  expect(r.form.subject).toBe('Objet du serveur') // champ non touché : version du serveur
  expect(r.email.value?.version).toBe(5)
  expect(r.stale.value).toBe(false)

  await r.reload(false)
  expect(r.form.body).toBe('Texte du serveur')
})

test('un double clic sur envoyer n’appelle l’envoi qu’une fois', async () => {
  const r = await open(email({ status: 'valide', version: 2 }))
  vi.mocked(api.sendEmail).mockResolvedValue(email({ status: 'envoye', version: 3 }))
  await Promise.all([r.send(), r.send()])
  expect(api.sendEmail).toHaveBeenCalledTimes(1)
  expect(api.sendEmail).toHaveBeenCalledWith(1, {
    version: 2,
    recipient: 'durand@example.com',
    amount_ht: 1200,
  })
})

test('already_sent s’affiche comme un envoi normal', async () => {
  const r = await open(email({ status: 'valide' }))
  vi.mocked(api.sendEmail).mockResolvedValue(email({ status: 'envoye', already_sent: true }))
  await r.send()
  expect(r.email.value?.status).toBe('envoye')
  expect(r.actionError.value).toBeNull()
})

test('une alerte bloquante empêche de valider', async () => {
  const r = await open(
    email({ alerts: [{ level: 'bloquant', code: 'x', text: 'Pas de destinataire' }] }),
  )
  expect(r.canValidate.value).toBe(false)
})

test('un seul bouton principal à la fois : enregistrer, valider, puis envoyer', async () => {
  const r = await open(email())
  expect(r.primary.value).toBe('validate')
  r.form.body = 'Autre texte'
  expect(r.primary.value).toBe('save')
  r.form.body = 'Bonjour'
  expect(r.primary.value).toBe('validate')

  const sent = await open(email({ status: 'valide' }))
  expect(sent.primary.value).toBe('send')
  sent.form.subject = 'Modifié'
  expect(sent.primary.value).toBe('save')
})

test('un email envoyé n’a aucun bouton principal', async () => {
  const r = await open(email({ status: 'envoye' }))
  expect(r.primary.value).toBeNull()
  expect(r.canCancel.value).toBe(false)
})
