export type SessionStatus = 'in_progress' | 'completed' | 'incomplete'

export type AnalysisStatus = 'pending' | 'completed' | 'failed'

export interface SessionSummary {
  id: string
  scenario_id: string
  status: SessionStatus
  analysis_status: AnalysisStatus | null
  started_at: string
  ended_at: string | null
}
