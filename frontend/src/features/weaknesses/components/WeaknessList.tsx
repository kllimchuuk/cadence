import { skillLabel } from '../../../lib/format'
import type { Weakness } from '../types'
import { WeaknessStateBadge } from './WeaknessStateBadge'

export function WeaknessList({ weaknesses }: { weaknesses: Weakness[] }) {
  if (weaknesses.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        Nothing is tracked yet. Finish a conversation and your weak spots will
        appear here.
      </p>
    )
  }

  return (
    <ul className="divide-y">
      {weaknesses.map((weakness) => (
        <li
          key={weakness.id}
          className="flex items-center justify-between gap-3 py-2"
        >
          <div>
            <p className="text-sm font-medium">
              {skillLabel(weakness.skill_key)}
            </p>
            <p className="text-xs text-muted-foreground">
              <span className="capitalize">
                {weakness.category.replaceAll('_', ' ')}
              </span>{' '}
              · clean streak {weakness.clean_streak}
            </p>
          </div>
          <WeaknessStateBadge state={weakness.state} />
        </li>
      ))}
    </ul>
  )
}
