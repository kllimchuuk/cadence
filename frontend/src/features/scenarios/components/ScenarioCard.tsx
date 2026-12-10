import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import type { Scenario } from '../types'

export function ScenarioCard({ scenario }: { scenario: Scenario }) {
  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="first-letter:uppercase">{scenario.role}</CardTitle>
        <CardDescription>{scenario.persona}</CardDescription>
      </CardHeader>
      <CardContent className="flex-1 space-y-3">
        <Badge variant="outline" className="capitalize">
          {scenario.difficulty}
        </Badge>
        <ul className="list-disc space-y-1 pl-4 text-sm text-muted-foreground">
          {scenario.goal_checklist.map((goal) => (
            <li key={goal}>{goal}</li>
          ))}
        </ul>
      </CardContent>
      <CardFooter>
        <Button disabled title="The practice screen arrives in the next update">
          Start
        </Button>
      </CardFooter>
    </Card>
  )
}
