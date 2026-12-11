export type WeaknessCategory =
  | 'grammar'
  | 'vocabulary'
  | 'fluency'
  | 'task_completion'

export type WeaknessState = 'active' | 'probation' | 'mastered'

export interface Weakness {
  id: string
  category: WeaknessCategory
  skill_key: string
  state: WeaknessState
  clean_streak: number
  last_session_id: string | null
  updated_at: string
}
