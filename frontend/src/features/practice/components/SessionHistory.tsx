import { Badge } from '@/components/ui/badge'
import { formatDate } from '../../../lib/format'
import type { Scenario } from '../../scenarios/types'
import type { AnalysisStatus, SessionStatus, SessionSummary } from '../types'

const SESSION_LABELS: Record<SessionStatus, string> = {
  in_progress: 'In progress',
  completed: 'Completed',
  incomplete: 'Incomplete',
}

const ANALYSIS_LABELS: Record<AnalysisStatus, string> = {
  pending: 'Analysis pending',
  completed: 'Analysis ready',
  failed: 'Analysis failed',
}

interface SessionHistoryProps {
  sessions: SessionSummary[]
  scenarios: Scenario[]
}

export function SessionHistory({ sessions, scenarios }: SessionHistoryProps) {
  if (sessions.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No conversations yet.
      </p>
    )
  }

  const roles = new Map(scenarios.map((scenario) => [scenario.id, scenario.role]))

  return (
    <ul className="divide-y">
      {sessions.map((session) => (
        <li
          key={session.id}
          className="flex flex-wrap items-center justify-between gap-2 py-2"
        >
          <div>
            <p className="text-sm font-medium first-letter:uppercase">
              {roles.get(session.scenario_id) ?? session.scenario_id}
            </p>
            <p className="text-xs text-muted-foreground">
              {formatDate(session.started_at)}
            </p>
          </div>
          <div className="flex gap-2">
            <Badge variant="outline">{SESSION_LABELS[session.status]}</Badge>
            {session.analysis_status && (
              <Badge variant="secondary">
                {ANALYSIS_LABELS[session.analysis_status]}
              </Badge>
            )}
          </div>
        </li>
      ))}
    </ul>
  )
}
