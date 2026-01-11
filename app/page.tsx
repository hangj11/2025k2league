import { Hero } from "@/components/hero"
import { MatchHighlights } from "@/components/match-highlights"
import { TeamRankings } from "@/components/team-rankings"
import { AIInsights } from "@/components/ai-insights"
import { StatsShowcase } from "@/components/stats-showcase"

export default function Home() {
  return (
    <main className="min-h-screen">
      <Hero />
      <MatchHighlights />
      <AIInsights />
      <TeamRankings />
      <StatsShowcase />
    </main>
  )
}
