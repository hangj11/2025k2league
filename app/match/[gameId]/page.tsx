"use client"

import { useParams, useRouter } from "next/navigation"
import { useState, useEffect } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { ArrowLeft, Calendar, MapPin, Users, Target, TrendingUp } from "lucide-react"
import { format } from "date-fns"
import { ko } from "date-fns/locale"

interface MatchDetail {
  match: {
    game_id: string
    game_date: string
    home_team_name_ko: string
    away_team_name_ko: string
    home_score: number
    away_score: number
    venue: string
  }
  stats: Array<{
    team: string
    passes: number
    successful_passes: number
    shots: number
    goals: number
    pass_accuracy: string
  }>
  players: Array<{
    name: string
    team: string
    position: string
    passes: number
    successful_passes: number
    shots: number
    goals: number
  }>
}

export default function MatchDetailPage() {
  const params = useParams()
  const router = useRouter()
  const gameId = params.gameId as string
  const [data, setData] = useState<MatchDetail | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function fetchMatchDetail() {
      try {
        const response = await fetch(`/api/match/${gameId}`)
        if (!response.ok) {
          throw new Error('Match not found')
        }
        const matchData = await response.json()
        setData(matchData)
      } catch (error) {
        console.error('Failed to fetch match detail:', error)
      } finally {
        setLoading(false)
      }
    }
    if (gameId) {
      fetchMatchDetail()
    }
  }, [gameId])

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-muted-foreground">경기 데이터를 불러오는 중...</p>
      </div>
    )
  }

  if (!data) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <p className="text-muted-foreground mb-4">경기를 찾을 수 없습니다.</p>
          <Button onClick={() => router.push('/')}>홈으로 돌아가기</Button>
        </div>
      </div>
    )
  }

  const { match, stats, players } = data
  const homeStats = stats.find(s => s.team === match.home_team_name_ko)
  const awayStats = stats.find(s => s.team === match.away_team_name_ko)

  return (
    <div className="min-h-screen py-6 sm:py-8 md:py-12 container px-4">
      <Button
        variant="ghost"
        onClick={() => router.push('/')}
        className="mb-4 sm:mb-6 text-sm sm:text-base"
      >
        <ArrowLeft className="mr-2 h-4 w-4" />
        뒤로 가기
      </Button>

      {/* Match Header */}
      <Card className="mb-8 border-2">
        <CardHeader>
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2 text-muted-foreground">
              <Calendar className="w-4 h-4" />
              <span>
                {format(new Date(match.game_date), "yyyy년 M월 d일 EEEE", { locale: ko })}
              </span>
            </div>
            <div className="flex items-center gap-2 text-muted-foreground">
              <MapPin className="w-4 h-4" />
              <span>{match.venue}</span>
            </div>
          </div>
          <CardTitle className="text-2xl sm:text-3xl text-center mb-4 sm:mb-6">경기 결과</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4 sm:space-y-6">
            <div className="flex items-center justify-between gap-2">
              <div className="flex-1 min-w-0">
                <p className="font-bold text-lg sm:text-xl md:text-2xl truncate">{match.home_team_name_ko}</p>
              </div>
              <div className="px-4 sm:px-8 flex-shrink-0">
                <span className="text-4xl sm:text-5xl font-bold">{match.home_score}</span>
              </div>
            </div>

            <div className="h-px bg-border" />

            <div className="flex items-center justify-between gap-2">
              <div className="flex-1 min-w-0">
                <p className="font-bold text-lg sm:text-xl md:text-2xl truncate">{match.away_team_name_ko}</p>
              </div>
              <div className="px-4 sm:px-8 flex-shrink-0">
                <span className="text-4xl sm:text-5xl font-bold">{match.away_score}</span>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Team Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Users className="w-5 h-5" />
              {match.home_team_name_ko} 통계
            </CardTitle>
          </CardHeader>
          <CardContent>
            {homeStats ? (
              <div className="space-y-4">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">패스 성공률</span>
                  <span className="font-bold">{homeStats.pass_accuracy}%</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">총 패스</span>
                  <span className="font-bold">{homeStats.passes}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">성공 패스</span>
                  <span className="font-bold">{homeStats.successful_passes}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">슛</span>
                  <span className="font-bold">{homeStats.shots}</span>
                </div>
              </div>
            ) : (
              <p className="text-muted-foreground">통계 데이터가 없습니다.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Users className="w-5 h-5" />
              {match.away_team_name_ko} 통계
            </CardTitle>
          </CardHeader>
          <CardContent>
            {awayStats ? (
              <div className="space-y-4">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">패스 성공률</span>
                  <span className="font-bold">{awayStats.pass_accuracy}%</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">총 패스</span>
                  <span className="font-bold">{awayStats.passes}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">성공 패스</span>
                  <span className="font-bold">{awayStats.successful_passes}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">슛</span>
                  <span className="font-bold">{awayStats.shots}</span>
                </div>
              </div>
            ) : (
              <p className="text-muted-foreground">통계 데이터가 없습니다.</p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Top Players */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Target className="w-5 h-5" />
            주요 선수 퍼포먼스
          </CardTitle>
        </CardHeader>
        <CardContent>
          {players.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="border-b-2">
                  <tr className="text-left">
                    <th className="p-4 font-semibold">선수명</th>
                    <th className="p-4 font-semibold">팀</th>
                    <th className="p-4 font-semibold">포지션</th>
                    <th className="p-4 font-semibold text-center">패스</th>
                    <th className="p-4 font-semibold text-center">성공 패스</th>
                    <th className="p-4 font-semibold text-center">슛</th>
                    <th className="p-4 font-semibold text-center">골</th>
                  </tr>
                </thead>
                <tbody>
                  {players.map((player, index) => (
                    <tr key={index} className="border-b hover:bg-muted/50 transition-colors">
                      <td className="p-4 font-semibold">{player.name}</td>
                      <td className="p-4 text-muted-foreground">{player.team}</td>
                      <td className="p-4 text-muted-foreground">{player.position}</td>
                      <td className="p-4 text-center">{player.passes}</td>
                      <td className="p-4 text-center">{player.successful_passes}</td>
                      <td className="p-4 text-center">{player.shots}</td>
                      <td className="p-4 text-center">
                        {player.goals > 0 && (
                          <Badge variant="default" className="font-bold">
                            {player.goals}
                          </Badge>
                        )}
                        {player.goals === 0 && <span className="text-muted-foreground">0</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-muted-foreground">선수 데이터가 없습니다.</p>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

