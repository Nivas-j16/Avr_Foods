import { PageHeader, Card } from '../components/ui'

export function ComingSoon({ title, phase }: { title: string; phase: number }) {
  return (
    <>
      <PageHeader title={title} />
      <Card className="p-8 text-center">
        <p className="text-sm text-stone-600">
          This module is scheduled for <span className="font-semibold text-forest">Phase {phase}</span> of the AVR Foods
          development plan.
        </p>
      </Card>
    </>
  )
}
