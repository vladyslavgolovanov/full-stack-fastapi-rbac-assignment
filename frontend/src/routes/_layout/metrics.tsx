import { useQuery } from "@tanstack/react-query"
import { createFileRoute, redirect } from "@tanstack/react-router"
import { MetricsService } from "@/client"
import useAuth from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout/metrics")({
  component: Metrics,
  beforeLoad: ({ context }) => {
    const { user } = context
    if (user.role === "member") throw redirect({ to: "/" })
  },
})

function Metrics() {
  const { user } = useAuth()
  const allowed = !!user && user.role !== "member"
  const { data } = useQuery({
    queryKey: ["metrics"],
    queryFn: async () => (await MetricsService.readMetrics()).data,
    enabled: allowed,
  })
  if (!allowed) return <p>You do not have access to this page.</p>
  return (
    <section>
      <h1 className="text-2xl font-bold">Metrics</h1>
      <p>{data?.status ?? "Loading metrics…"}</p>
    </section>
  )
}
