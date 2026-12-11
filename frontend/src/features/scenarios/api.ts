import { httpClient } from '../../lib/httpClient'
import type { Scenario, ScenarioRecommendation } from './types'

export const scenariosApi = {
  list: () => httpClient.get<Scenario[]>('/scenarios'),
  recommendation: () =>
    httpClient.get<ScenarioRecommendation>('/scenarios/recommendation'),
}
