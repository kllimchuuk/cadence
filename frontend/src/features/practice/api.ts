import { httpClient } from '../../lib/httpClient'
import type { SessionSummary } from './types'

export const practiceApi = {
  listSessions: () => httpClient.get<SessionSummary[]>('/sessions'),
}
