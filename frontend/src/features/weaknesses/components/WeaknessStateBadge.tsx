import { Badge } from '@/components/ui/badge'
import type { WeaknessState } from '../types'

const STATE_BADGES: Record<
  WeaknessState,
  { label: string; variant: 'default' | 'secondary' | 'outline' | 'destructive' }
> = {
  active: { label: 'Active', variant: 'destructive' },
  probation: { label: 'On probation', variant: 'default' },
  mastered: { label: 'Mastered', variant: 'secondary' },
}

export function WeaknessStateBadge({ state }: { state: WeaknessState }) {
  const { label, variant } = STATE_BADGES[state]
  return <Badge variant={variant}>{label}</Badge>
}
