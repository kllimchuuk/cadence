import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

export function FirstConversationCard() {
  return (
    <Card className="border-primary/40">
      <CardHeader>
        <CardTitle>Your progress will appear here</CardTitle>
      </CardHeader>
      <CardContent className="space-y-2 text-muted-foreground">
        <p>
          After your first analysed conversation you will see your weak spots
          and what to practise next. The charts follow after the second.
        </p>
        <p>Every scenario below will be open to you, in any order.</p>
      </CardContent>
    </Card>
  )
}
