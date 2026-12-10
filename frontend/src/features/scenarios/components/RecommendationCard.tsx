import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { skillLabel } from '../../../lib/format'
import { WeaknessStateBadge } from '../../weaknesses/components/WeaknessStateBadge'
import type { ScenarioRecommendation } from '../types'

export function RecommendationCard({
  recommendation,
}: {
  recommendation: ScenarioRecommendation
}) {
  const { scenario, reasons } = recommendation

  if (!scenario) {
    return (
      <p className="text-sm text-muted-foreground">
        No recommendation yet. Pick any scenario below to start; once you have
        practised, we will suggest what to work on next.
      </p>
    )
  }

  return (
    <Card className="border-primary/40">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <span className="first-letter:uppercase">{scenario.role}</span>
          <Badge>Recommended</Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-muted-foreground">{scenario.persona}</p>
        {reasons.length > 0 && (
          <>
            <p className="text-sm font-medium">Why this one</p>
            <ul className="space-y-2">
              {reasons.map((reason) => (
                <li key={reason.skill_key} className="space-y-1">
                  <div className="flex items-center gap-2 text-sm">
                    {skillLabel(reason.skill_key)}
                    <WeaknessStateBadge state={reason.state} />
                  </div>
                  {reason.evidence && (
                    <blockquote className="border-l-2 pl-3 text-sm text-muted-foreground italic">
                      “{reason.evidence}”
                    </blockquote>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </CardContent>
    </Card>
  )
}
