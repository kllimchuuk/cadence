import { httpClient } from '../../lib/httpClient'
import type { Weakness } from './types'

export const weaknessesApi = {
  list: () => httpClient.get<Weakness[]>('/weaknesses'),
}
