import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { ReactNode } from 'react'
import { ResourceView } from '../components/ResourceView'
import { useApiResource } from '../lib/useApiResource'
import { useAuth } from '../features/auth/useAuth'
import { practiceApi } from '../features/practice/api'
import { SessionHistory } from '../features/practice/components/SessionHistory'
import { progressApi } from '../features/progress/api'
import { TrendChart } from '../features/progress/components/TrendChart'
import { TrendSummary } from '../features/progress/components/TrendSummary'
import { scenariosApi } from '../features/scenarios/api'
import { RecommendationCard } from '../features/scenarios/components/RecommendationCard'
import { ScenarioList } from '../features/scenarios/components/ScenarioList'
import { weaknessesApi } from '../features/weaknesses/api'
import { WeaknessList } from '../features/weaknesses/components/WeaknessList'

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-medium">{title}</h2>
      {children}
    </section>
  )
}

export function DashboardPage() {
  const { user, logout } = useAuth()
  const scenarios = useApiResource(scenariosApi.list)
  const recommendation = useApiResource(scenariosApi.recommendation)
  const weaknesses = useApiResource(weaknessesApi.list)
  const progress = useApiResource(progressApi.get)
  const sessions = useApiResource(practiceApi.listSessions)

  return (
    <main className="mx-auto max-w-5xl space-y-8 p-4 sm:p-8">
      <header className="flex items-center justify-between gap-4">
        <h1 className="text-2xl font-medium">Welcome, {user?.nickname}</h1>
        <Button variant="outline" onClick={() => logout()}>
          Log out
        </Button>
      </header>

      <Section title="Next up">
        <ResourceView state={recommendation}>
          {(data) => <RecommendationCard recommendation={data} />}
        </ResourceView>
      </Section>

      <Section title="Choose a scenario">
        <ResourceView state={scenarios}>
          {(data) => <ScenarioList scenarios={data} />}
        </ResourceView>
      </Section>

      <Section title="Your progress">
        <ResourceView state={progress}>
          {(data) => (
            <div className="space-y-4">
              <TrendSummary trend={data.trend} />
              <Card>
                <CardHeader>
                  <CardTitle>Per conversation</CardTitle>
                </CardHeader>
                <CardContent>
                  <TrendChart sessions={data.sessions} />
                </CardContent>
              </Card>
            </div>
          )}
        </ResourceView>
      </Section>

      <div className="grid gap-8 lg:grid-cols-2">
        <Section title="Weak spots">
          <ResourceView state={weaknesses}>
            {(data) => <WeaknessList weaknesses={data} />}
          </ResourceView>
        </Section>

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
      </div>
    </main>
  )
}
