import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { ReactNode } from 'react'
import { ResourceView } from '../components/ResourceView'
import { useApiResource, type ResourceState } from '../lib/useApiResource'
import { useAuth } from '../features/auth/useAuth'
import { practiceApi } from '../features/practice/api'
import { SessionHistory } from '../features/practice/components/SessionHistory'
import { progressApi } from '../features/progress/api'
import { FirstConversationCard } from '../features/progress/components/FirstConversationCard'
import { TrendChart } from '../features/progress/components/TrendChart'
import { TrendSummary } from '../features/progress/components/TrendSummary'
import type { Progress } from '../features/progress/types'
import { scenariosApi } from '../features/scenarios/api'
import { RecommendationCard } from '../features/scenarios/components/RecommendationCard'
import { ScenarioList } from '../features/scenarios/components/ScenarioList'
import type { ScenarioRecommendation } from '../features/scenarios/types'
import { weaknessesApi } from '../features/weaknesses/api'
import { WeaknessList } from '../features/weaknesses/components/WeaknessList'
import type { Weakness } from '../features/weaknesses/types'

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-medium">{title}</h2>
      {children}
    </section>
  )
}

interface OverviewProps {
  recommendation: ResourceState<ScenarioRecommendation>
  weaknesses: ResourceState<Weakness[]>
  progress: ResourceState<Progress>
}

function hasNothingAnalysed({
  weaknesses,
  progress,
}: Pick<OverviewProps, 'weaknesses' | 'progress'>) {
  return (
    weaknesses.status === 'ready' &&
    weaknesses.data.length === 0 &&
    progress.status === 'ready' &&
    progress.data.sessions.length === 0
  )
}

function ProgressPanel({ progress }: { progress: Progress }) {
  return (
    <div className="space-y-4">
      <TrendSummary trend={progress.trend} />
      <Card>
        <CardHeader>
          <CardTitle>Per conversation</CardTitle>
        </CardHeader>
        <CardContent>
          <TrendChart sessions={progress.sessions} />
        </CardContent>
      </Card>
    </div>
  )
}

function Overview({ recommendation, weaknesses, progress }: OverviewProps) {
  if (weaknesses.status === 'loading' || progress.status === 'loading') {
    return <p className="text-sm text-muted-foreground">Loading...</p>
  }

  if (hasNothingAnalysed({ weaknesses, progress })) {
    return <FirstConversationCard />
  }

  return (
    <>
      <Section title="Next up">
        <ResourceView state={recommendation}>
          {(data) => <RecommendationCard recommendation={data} />}
        </ResourceView>
      </Section>

      <div className="grid gap-8 lg:grid-cols-3">
        <Section title="Weak spots">
          <ResourceView state={weaknesses}>
            {(data) => <WeaknessList weaknesses={data} />}
          </ResourceView>
        </Section>

        <div className="lg:col-span-2">
          <Section title="Your progress">
            <ResourceView state={progress}>
              {(data) => <ProgressPanel progress={data} />}
            </ResourceView>
          </Section>
        </div>
      </div>
    </>
  )
}

export function DashboardPage() {
  const { user, logout } = useAuth()
  const scenarios = useApiResource(scenariosApi.list)
  const recommendation = useApiResource(scenariosApi.recommendation)
  const weaknesses = useApiResource(weaknessesApi.list)
  const progress = useApiResource(progressApi.get)
  const sessions = useApiResource(practiceApi.listSessions)
  const hasNoSessions =
    sessions.status === 'ready' && sessions.data.length === 0

  return (
    <main className="mx-auto max-w-5xl space-y-8 p-4 sm:p-8">
      <header className="flex items-center justify-between gap-4">
        <h1 className="text-2xl font-medium">Welcome, {user?.nickname}</h1>
        <Button variant="outline" onClick={() => logout()}>
          Log out
        </Button>
      </header>

      <Overview
        recommendation={recommendation}
        weaknesses={weaknesses}
        progress={progress}
      />

      <Section title="Choose a scenario">
        <ResourceView state={scenarios}>
          {(data) => <ScenarioList scenarios={data} />}
        </ResourceView>
      </Section>

      {!hasNoSessions && (
        <Section title="Recent conversations">
          <ResourceView state={sessions}>
            {(sessionList) => (
              <ResourceView state={scenarios}>
                {(scenarioList) => (
                  <SessionHistory
                    sessions={sessionList}
                    scenarios={scenarioList}
                  />
                )}
              </ResourceView>
            )}
          </ResourceView>
        </Section>
      )}
    </main>
  )
}
