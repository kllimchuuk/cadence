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
        <CardDescription className="capitalize">
          {scenario.difficulty}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex-1">
        <details>
          <summary className="cursor-pointer text-sm font-medium">
            Persona and goals
          </summary>
          <div className="mt-3 space-y-3 text-muted-foreground">
            <p>{scenario.persona}</p>
            <ul className="list-disc space-y-1 pl-4">
              {scenario.goal_checklist.map((goal) => (
                <li key={goal}>{goal}</li>
              ))}
            </ul>
          </div>
        </details>
      </CardContent>
      <CardFooter>
        <Button disabled>Start</Button>
        <p className="ml-3 text-xs text-muted-foreground">
          Practice opens in the next update
        </p>
      </CardFooter>
    </Card>
  )
}
