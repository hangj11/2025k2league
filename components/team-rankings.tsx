"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { TrendingUp, TrendingDown, Minus } from "lucide-react"
import { useState, useEffect } from "react"

interface TeamStats {
  rank: number
  team_name_ko: string
  played: number
  wins: number
  draws: number
  losses: number
  points: number
  goals_for: number
  goals_against: number
}

export function TeamRankings() {
  const [rankings, setRankings] = useState<TeamStats[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function fetchRankings() {
      try {
        const response = await fetch('/api/rankings')
        const data = await response.json()
        setRankings(data.rankings || [])
      } catch (error) {
        console.error('Failed to fetch rankings:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchRankings()
  }, [])

  const getGoalDifference = (goalsFor: number, goalsAgainst: number) => {
    const diff = goalsFor - goalsAgainst
    return diff > 0 ? `+${diff}` : `${diff}`
  }

  return (
    <section className="py-12 sm:py-16 md:py-24 container px-4">
      <div className="text-center mb-8 sm:mb-12">
        <h2 className="text-3xl sm:text-4xl md:text-5xl font-bold mb-2 sm:mb-4">실시간 순위</h2>
        <p className="text-lg sm:text-xl text-muted-foreground">K리그 2024 시즌 현재 순위</p>
      </div>

      <Card className="max-w-5xl mx-auto border-2">
        <CardHeader className="bg-muted/50">
          <CardTitle className="text-2xl">K LEAGUE 1 - 2024</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-b-2">
                <tr className="text-left">
                  <th className="p-2 sm:p-4 font-semibold text-xs sm:text-base">순위</th>
                  <th className="p-2 sm:p-4 font-semibold text-xs sm:text-base">팀</th>
                  <th className="p-2 sm:p-4 font-semibold text-center text-xs sm:text-base">경기</th>
                  <th className="p-2 sm:p-4 font-semibold text-center hidden sm:table-cell text-xs sm:text-base">승</th>
                  <th className="p-2 sm:p-4 font-semibold text-center hidden sm:table-cell text-xs sm:text-base">무</th>
                  <th className="p-2 sm:p-4 font-semibold text-center hidden sm:table-cell text-xs sm:text-base">패</th>
                  <th className="p-2 sm:p-4 font-semibold text-center text-xs sm:text-base">득실차</th>
                  <th className="p-2 sm:p-4 font-semibold text-center text-xs sm:text-base">승점</th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan={8} className="p-8 text-center text-muted-foreground">
                      순위 데이터를 불러오는 중...
                    </td>
                  </tr>
                ) : rankings.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="p-8 text-center text-muted-foreground">
                      순위 데이터가 없습니다.
                    </td>
                  </tr>
                ) : (
                  rankings.map((team) => (
                    <tr key={team.rank} className="border-b hover:bg-muted/50 transition-colors">
                      <td className="p-2 sm:p-4">
                        <div className="flex items-center gap-1 sm:gap-2">
                          <span className="font-bold text-sm sm:text-lg">{team.rank}</span>
                          {team.rank <= 3 && (
                            <Badge variant="secondary" className="text-[10px] sm:text-xs">
                              {team.rank === 1 ? "우승권" : "AFC"}
                            </Badge>
                          )}
                        </div>
                      </td>
                      <td className="p-2 sm:p-4 font-semibold text-xs sm:text-base truncate max-w-[100px] sm:max-w-none">{team.team_name_ko}</td>
                      <td className="p-2 sm:p-4 text-center text-muted-foreground text-xs sm:text-base">{team.played}</td>
                      <td className="p-2 sm:p-4 text-center text-muted-foreground hidden sm:table-cell text-xs sm:text-base">{team.wins}</td>
                      <td className="p-2 sm:p-4 text-center text-muted-foreground hidden sm:table-cell text-xs sm:text-base">{team.draws}</td>
                      <td className="p-2 sm:p-4 text-center text-muted-foreground hidden sm:table-cell text-xs sm:text-base">{team.losses}</td>
                      <td className="p-2 sm:p-4 text-center text-muted-foreground text-xs sm:text-base">
                        {getGoalDifference(team.goals_for, team.goals_against)}
                      </td>
                      <td className="p-2 sm:p-4 text-center">
                        <span className="font-bold text-sm sm:text-lg">{team.points}</span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </section>
  )
}
