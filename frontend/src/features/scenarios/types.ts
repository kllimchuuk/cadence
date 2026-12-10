import type { WeaknessState } from '../weaknesses/types'

export interface Scenario {
  id: string
  role: string
  persona: string
  goal_checklist: string[]
  difficulty: string
}

export interface RecommendationReason {
  skill_key: string
  state: WeaknessState
  evidence: string | null
}

export interface ScenarioRecommendation {
  scenario: Scenario | null
  reasons: RecommendationReason[]
}
