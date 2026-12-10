import { httpClient } from '../../lib/httpClient'
import type { Progress } from './types'

export const progressApi = {
  get: () => httpClient.get<Progress>('/progress'),
}
