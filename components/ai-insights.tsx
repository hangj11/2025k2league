"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Brain, Target, TrendingUp, Zap } from "lucide-react"
import { useState, useEffect } from "react"
import { useRouter } from "next/navigation"

interface Insight {
  icon: typeof Brain
  title: string
  description: string
  badge: string
  color: string
  gameId?: string
}

export function AIInsights() {
  const router = useRouter()
  const [recentMatchId, setRecentMatchId] = useState<string | null>(null)

  useEffect(() => {
    async function fetchRecentMatch() {
      try {
        const response = await fetch('/api/matches?limit=1')
        const data = await response.json()
        if (data.matches && data.matches.length > 0) {
          setRecentMatchId(data.matches[0].game_id)
        }
      } catch (error) {
        console.error('Failed to fetch recent match:', error)
      }
    }
    fetchRecentMatch()
  }, [])

  const insights: Insight[] = [
    {
      icon: Brain,
      title: "AI 전술 분석",
      description: "실제 경기 데이터를 기반으로 팀의 전술 패턴과 패스 네트워크를 분석합니다",
      badge: "데이터 기반",
      color: "text-chart-1",
    },
    {
      icon: Target,
      title: "선수 퍼포먼스",
      description: "각 경기별 선수의 패스, 슛, 골 등 상세 통계를 제공합니다",
      badge: "실시간",
      color: "text-chart-2",
    },
    {
      icon: TrendingUp,
      title: "팀 통계 분석",
      description: "패스 성공률, 슛 수, 득점 등 팀별 상세 통계를 한눈에 확인하세요",
      badge: "정확한 데이터",
      color: "text-chart-3",
    },
    {
      icon: Zap,
      title: "경기 상세 분석",
      description: "경기별 상세 액션 데이터를 분석하여 인사이트를 제공합니다",
      badge: "상세 분석",
      color: "text-chart-4",
      gameId: recentMatchId || undefined,
    },
  ]
  return (
    <section className="py-12 sm:py-16 md:py-24 bg-muted/30">
      <div className="container px-4">
        <div className="text-center mb-8 sm:mb-12 md:mb-16">
          <Badge className="mb-3 sm:mb-4 text-xs sm:text-sm px-3 sm:px-4 py-1">AI 기술</Badge>
          <h2 className="text-3xl sm:text-4xl md:text-5xl font-bold mb-4 sm:mb-6 px-2">
            데이터를 넘어선
            <br />
            <span className="text-primary">스토리를 발견하세요</span>
          </h2>
          <p className="text-base sm:text-lg md:text-xl text-muted-foreground max-w-3xl mx-auto leading-relaxed px-4">
            단순한 숫자가 아닌, AI가 찾아낸 의미 있는 패턴과 흥미로운 이야기
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {insights.map((insight, index) => (
            <Card
              key={index}
              className="border-2 hover:border-primary/50 transition-all duration-300 hover:shadow-lg group cursor-pointer"
              onClick={() => {
                if (insight.gameId) {
                  router.push(`/match/${insight.gameId}`)
                }
              }}
            >
              <CardHeader>
                <div className="flex items-start justify-between mb-4">
                  <div className={`p-3 rounded-lg bg-accent/50 ${insight.color}`}>
                    <insight.icon className="w-6 h-6" />
                  </div>
                  <Badge variant="secondary" className="text-xs">
                    {insight.badge}
                  </Badge>
                </div>
                <CardTitle className="text-xl group-hover:text-primary transition-colors">{insight.title}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-muted-foreground leading-relaxed">{insight.description}</p>
                {insight.gameId && (
                  <p className="text-sm text-primary mt-2 group-hover:underline">경기 분석 보기 →</p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  )
}
