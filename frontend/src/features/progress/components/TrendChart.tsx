import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  formatDate,
  formatPercent,
  formatPerHundredWords,
} from '../../../lib/format'
import type { SessionProgress } from '../types'

interface Series {
  key: keyof SessionProgress
  name: string
  color: string
}

interface ChartProps {
  title: string
  points: (SessionProgress & { date: string })[]
  series: Series[]
  format: (value: number) => string
}

function MetricChart({ title, points, series, format }: ChartProps) {
  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">{title}</p>
      <div className="h-56 w-full">
        <ResponsiveContainer>
          <LineChart data={points}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
            <XAxis dataKey="date" tick={{ fontSize: 12 }} />
            <YAxis tickFormatter={format} tick={{ fontSize: 12 }} width={48} />
            <Tooltip formatter={(value) => format(Number(value))} />
            <Legend />
            {series.map(({ key, name, color }) => (
              <Line
                key={key}
                type="monotone"
                dataKey={key}
                name={name}
                stroke={color}
                strokeWidth={2}
                dot
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

export function TrendChart({ sessions }: { sessions: SessionProgress[] }) {
  if (sessions.length < 2) {
    return (
      <p className="text-sm text-muted-foreground">
        The charts appear after your second finished conversation.
      </p>
    )
  }

  const points = [...sessions]
    .sort((a, b) => a.created_at.localeCompare(b.created_at))
    .map((session) => ({ ...session, date: formatDate(session.created_at) }))

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <MetricChart
        title="Issues per 100 words you said"
        points={points}
        format={formatPerHundredWords}
        series={[
          {
            key: 'grammar_issue_rate',
            name: 'Grammar',
            color: 'var(--primary)',
          },
          {
            key: 'vocabulary_issue_rate',
            name: 'Vocabulary',
            color: 'var(--destructive)',
          },
        ]}
      />
      <MetricChart
        title="Goals reached"
        points={points}
        format={formatPercent}
        series={[
          {
            key: 'goal_completion_rate',
            name: 'Goals reached',
            color: 'var(--primary)',
          },
        ]}
      />
    </div>
  )
}
