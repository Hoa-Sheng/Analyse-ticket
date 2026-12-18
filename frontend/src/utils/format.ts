const euros = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' })
const dateTime = new Intl.DateTimeFormat('fr-FR', {
  dateStyle: 'short',
  timeStyle: 'short',
  timeZone: 'Europe/Paris',
})

export const formatAmount = (value: number) => euros.format(value)
export const formatNumber = (value: number) => value.toLocaleString('fr-FR')
export const formatRate = (value: number) => `${formatNumber(value)} %`

/** « 2026-12-17 » -> « 17/12/2026 », sans passer par Date pour éviter un décalage de fuseau. */
export const formatDate = (iso: string) => iso.slice(0, 10).split('-').reverse().join('/')
export const formatDateTime = (iso: string) => dateTime.format(new Date(iso))

/** Espace insécable avant ? ! : ; pour ne pas renvoyer le signe seul à la ligne. */
export const keepPunctuation = (text: string) => text.replace(/ ([?!:;])/g, '\u00a0$1')

export const formatOverdue = (days: number) =>
  `Sans réponse depuis ${days} ${days > 1 ? 'jours' : 'jour'}`

/** « 1 548,72 € » -> 1548.72. NaN si ce n'est pas un nombre positif. */
export const parseNumber = (text: string) => {
  const clean = text.replace(/[\s€]/g, '').replace(',', '.')
  return /^\d+(\.\d+)?$/.test(clean) ? Number(clean) : NaN
}
