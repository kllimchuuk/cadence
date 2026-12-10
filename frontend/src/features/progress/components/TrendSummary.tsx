import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatPercent, formatPerHundredWords } from '../../../lib/format'
import type { Direction, MetricTrend, ProgressTrend } from '../types'

interface MetricDefinition {
  key: keyof ProgressTrend
  label: string
  format: (value: number) => string
  unit: string
}

const METRICS: MetricDefinition[] = [
  {
    key: 'grammar_issue_rate',
    label: 'Grammar issues',
    format: formatPerHundredWords,
    unit: 'per 100 words',
  },
  {
    key: 'vocabulary_issue_rate',
    label: 'Vocabulary issues',
    format: formatPerHundredWords,
    unit: 'per 100 words',
  },
  {
    key: 'goal_completion_rate',
    label: 'Goals reached',
    format: formatPercent,
    unit: 'of the scenario goals',
  },
  {
    key: 'learner_word_share',
    label: 'Your share of talk',
    format: formatPercent,
    unit: 'of all words spoken',
  },
]

const DIRECTION_BADGES: Record<
  Direction,
  { label: string; variant: 'default' | 'secondary' | 'destructive' }
> = {
  improving: { label: 'Improving', variant: 'default' },
  steady: { label: 'Steady', variant: 'secondary' },
  declining: { label: 'Declining', variant: 'destructive' },
}

function MetricBody({
  metric,
  definition,
}: {
  metric: MetricTrend | null
  definition: MetricDefinition
}) {
  if (!metric) {
    return (
      <p className="text-sm text-muted-foreground">Not enough sessions yet</p>
    )
  }

  const { label, variant } = DIRECTION_BADGES[metric.direction]
  return (
    <div className="space-y-1">
      <p className="text-2xl font-medium">
        {definition.format(metric.latest)}
      </p>
      <p className="text-xs text-muted-foreground">
        {definition.unit}; previous three sessions averaged {definition.format(metric.baseline)}
      </p>
      <Badge variant={variant}>{label}</Badge>
    </div>
  )
}

export function TrendSummary({ trend }: { trend: ProgressTrend }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {METRICS.map((definition) => (
        <Card key={definition.key}>
          <CardHeader>
            <CardTitle className="text-sm text-muted-foreground">
              {definition.label}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <MetricBody
              metric={trend[definition.key]}
              definition={definition}
            />
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
