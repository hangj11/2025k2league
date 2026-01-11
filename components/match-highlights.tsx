"use client"

import { Card, CardContent } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Calendar, MapPin, TrendingUp } from "lucide-react"
import { useState, useEffect } from "react"
import { useRouter } from "next/navigation"

interface Match {
  game_id: string
  game_date: string
  home_team_name_ko: string
  away_team_name_ko: string
  home_score: number
  away_score: number
  venue: string
}

export function MatchHighlights() {
  const [matches, setMatches] = useState<Match[]>([])
  const [loading, setLoading] = useState(true)
  const router = useRouter()

  useEffect(() => {
    async function fetchMatches() {
      try {
        const response = await fetch('/api/matches?limit=9')
        const data = await response.json()
        setMatches(data.matches || [])
      } catch (error) {
        console.error('Failed to fetch matches:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchMatches()
  }, [])

  return (
    <section className="py-24 container px-4">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between mb-8 sm:mb-12 gap-4">
        <div>
          <h2 className="text-3xl sm:text-4xl md:text-5xl font-bold mb-2 sm:mb-4">최근 경기</h2>
          <p className="text-lg sm:text-xl text-muted-foreground">K리그 2024 시즌의 하이라이트</p>
        </div>
        <Button variant="outline" className="hidden sm:flex bg-transparent">
          전체 일정 보기
        </Button>
      </div>

      {loading ? (
        <div className="text-center py-12">
          <p className="text-muted-foreground">경기 데이터를 불러오는 중...</p>
        </div>
      ) : matches.length === 0 ? (
        <div className="text-center py-12">
          <p className="text-muted-foreground">경기 데이터가 없습니다.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {matches.map((match) => (
          <Card
            key={match.game_id}
            className="group hover:shadow-xl transition-all duration-300 border-2 hover:border-primary/50 cursor-pointer"
          >
            <CardContent className="p-4 sm:p-6">
              <div className="flex items-center gap-2 mb-3 sm:mb-4">
                <Calendar className="w-4 h-4 text-muted-foreground flex-shrink-0" />
                <span className="text-xs sm:text-sm text-muted-foreground">
                  {new Date(match.game_date).toLocaleDateString("ko-KR")}
                </span>
              </div>

              <div className="space-y-3 sm:space-y-4 mb-4 sm:mb-6">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex-1 min-w-0">
                    <p className="font-bold text-base sm:text-lg truncate">{match.home_team_name_ko}</p>
                  </div>
                  <div className="px-2 sm:px-4 flex-shrink-0">
                    <span className="text-2xl sm:text-3xl font-bold">{match.home_score}</span>
                  </div>
                </div>

                <div className="h-px bg-border" />

                <div className="flex items-center justify-between gap-2">
                  <div className="flex-1 min-w-0">
                    <p className="font-bold text-base sm:text-lg truncate">{match.away_team_name_ko}</p>
                  </div>
                  <div className="px-2 sm:px-4 flex-shrink-0">
                    <span className="text-2xl sm:text-3xl font-bold">{match.away_score}</span>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 text-xs sm:text-sm text-muted-foreground mb-3 sm:mb-4">
                <MapPin className="w-4 h-4 flex-shrink-0" />
                <span className="truncate">{match.venue}</span>
              </div>

              <Button
                variant="secondary"
                className="w-full group-hover:bg-primary group-hover:text-primary-foreground transition-colors"
                onClick={() => router.push(`/match/${match.game_id}`)}
              >
                <TrendingUp className="mr-2 h-4 w-4" />
                AI 분석 보기
              </Button>
            </CardContent>
          </Card>
          ))}
        </div>
      )}
    </section>
  )
}
