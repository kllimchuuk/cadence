export type Direction = 'improving' | 'steady' | 'declining'

export interface SessionProgress {
  session_id: string
  created_at: string
  grammar_issue_count: number
  vocabulary_issue_count: number
  goals_achieved: number
  goals_total: number
  learner_word_count: number
  total_word_count: number
  grammar_issue_rate: number
  vocabulary_issue_rate: number
  goal_completion_rate: number
  learner_word_share: number
}

export interface MetricTrend {
  baseline: number
  latest: number
  direction: Direction
}

export interface ProgressTrend {
  grammar_issue_rate: MetricTrend | null
  vocabulary_issue_rate: MetricTrend | null
  goal_completion_rate: MetricTrend | null
  learner_word_share: MetricTrend | null
}

export interface Progress {
  sessions: SessionProgress[]
  trend: ProgressTrend
}
