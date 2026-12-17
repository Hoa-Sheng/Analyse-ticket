import { expect, test } from 'vitest'
import { filterToRouteQuery, parseFilters, toApiFilter, toRouteQuery } from './ticketFilters'

test('l’URL donne les filtres, et les filtres redonnent la même URL', () => {
  const query = {
    step: ['envoye', 'a_faire'],
    q: 'durand',
    overdue: 'true',
    sort: 'date',
    page: '3',
  }
  const filters = parseFilters(query)
  expect(filters).toMatchObject({
    step: ['envoye', 'a_faire'],
    overdue: true,
    sort: 'date',
    page: 3,
  })
  expect(toRouteQuery(filters)).toEqual(query)
})

test('une URL sans filtre donne les valeurs par défaut, et une URL abîmée est ignorée', () => {
  expect(parseFilters({})).toEqual({
    step: [],
    client: '',
    q: '',
    overdue: false,
    issue: '',
    sort: 'urgence',
    page: 1,
  })
  expect(parseFilters({ step: 'nimportequoi', page: '-4', sort: 'x' })).toMatchObject({
    step: [],
    page: 1,
    sort: 'urgence',
  })
})

test('les filtres de l’accueil (overdue, issue) deviennent des filtres de l’URL', () => {
  expect(filterToRouteQuery({ overdue: true, issue: 'tva', step: 'envoye' })).toEqual({
    overdue: 'true',
    issue: 'tva',
    step: ['envoye'],
  })
})

test('la requête à l’API reprend les filtres et la page', () => {
  expect(toApiFilter(parseFilters({ q: 'x', page: '2' }))).toMatchObject({
    q: 'x',
    page: 2,
    page_size: 20,
  })
})
