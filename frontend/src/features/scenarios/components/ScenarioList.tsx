import type { Scenario } from '../types'
import { ScenarioCard } from './ScenarioCard'

export function ScenarioList({ scenarios }: { scenarios: Scenario[] }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {scenarios.map((scenario) => (
        <ScenarioCard key={scenario.id} scenario={scenario} />
      ))}
    </div>
  )
}
