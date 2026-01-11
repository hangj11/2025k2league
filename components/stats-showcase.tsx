"use client"

import { Card, CardContent, CardHeader } from "@/components/ui/card"
import { Activity, Award, Target, Users } from "lucide-react"
import { useState, useEffect } from "react"

interface StatsData {
  totalMatches: number
  totalActions: number
  uniquePlayers: number
  uniqueTeams: number
}

export function StatsShowcase() {
  const [stats, setStats] = useState<StatsData | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function fetchStats() {
      try {
        const response = await fetch('/api/stats')
        const data = await response.json()
        setStats(data)
      } catch (error) {
        console.error('Failed to fetch stats:', error)
      } finally {
        setLoading(false)
      }
    }
    fetchStats()
  }, [])

  const statsList = [
    {
      icon: Activity,
      label: "분석된 경기",
      value: stats?.totalMatches?.toString() || "0",
      suffix: "경기",
      color: "text-chart-1",
    },
    {
      icon: Users,
      label: "추적 중인 선수",
      value: stats?.uniquePlayers ? `${stats.uniquePlayers}+` : "0+",
      suffix: "명",
      color: "text-chart-2",
    },
    {
      icon: Target,
      label: "총 액션 수",
      value: stats?.totalActions ? `${(stats.totalActions / 1000).toFixed(1)}K` : "0",
      suffix: "개",
      color: "text-chart-3",
    },
    {
      icon: Award,
      label: "참가 팀",
      value: stats?.uniqueTeams?.toString() || "0",
      suffix: "팀",
      color: "text-chart-4",
    },
  ]
  return (
    <section className="py-12 sm:py-16 md:py-24 bg-primary text-primary-foreground">
      <div className="container px-4">
        <div className="text-center mb-8 sm:mb-12 md:mb-16">
          <h2 className="text-3xl sm:text-4xl md:text-5xl font-bold mb-4 sm:mb-6 px-2">
            K리그의 모든 데이터를
            <br />한 곳에서
          </h2>
          <p className="text-base sm:text-lg md:text-xl opacity-90 max-w-3xl mx-auto leading-relaxed px-4">
            수천 개의 데이터 포인트를 실시간으로 분석하여 의미 있는 인사이트를 제공합니다
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 max-w-6xl mx-auto">
          {loading ? (
            <div className="col-span-4 text-center py-12">
              <p className="opacity-90">통계를 불러오는 중...</p>
            </div>
          ) : (
            statsList.map((stat, index) => (
            <Card key={index} className="bg-primary-foreground text-primary border-0">
              <CardHeader className="pb-3">
                <div className={`inline-flex p-3 rounded-lg bg-accent/10 w-fit ${stat.color}`}>
                  <stat.icon className="w-6 h-6" />
                </div>
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  <div className="flex items-baseline gap-2">
                    <span className="text-5xl font-bold">{stat.value}</span>
                    <span className="text-xl text-muted-foreground">{stat.suffix}</span>
                  </div>
                  <p className="text-muted-foreground font-medium">{stat.label}</p>
                </div>
              </CardContent>
            </Card>
            ))
          )}
        </div>
      </div>
    </section>
  )
}
