"use client"

import { Button } from "@/components/ui/button"
import { Sparkles, TrendingUp } from "lucide-react"

export function Hero() {
  return (
    <section className="relative min-h-[90vh] flex items-center justify-center overflow-hidden bg-hero">
      <div className="absolute inset-0 bg-[url('/placeholder.svg?height=1080&width=1920')] bg-cover bg-center opacity-20" />

      <div className="relative z-10 container px-4 text-center">
        <div className="inline-flex items-center gap-2 px-4 py-2 bg-accent/80 backdrop-blur-sm rounded-full mb-8 border border-accent-foreground/10">
          <Sparkles className="w-4 h-4 text-accent-foreground" />
          <span className="text-sm font-medium text-accent-foreground">AI 기반 축구 인사이트</span>
        </div>

        <h1 className="text-4xl sm:text-5xl md:text-6xl lg:text-7xl xl:text-8xl font-bold mb-6 text-balance leading-tight px-2">
          K리그의 모든 순간을
          <br />
          <span className="text-primary">데이터로 경험하다</span>
        </h1>

        <p className="text-base sm:text-lg md:text-xl lg:text-2xl text-muted-foreground max-w-3xl mx-auto mb-8 sm:mb-12 leading-relaxed px-4">
          AI가 분석하는 실시간 경기 데이터, 전술 인사이트, 그리고 당신만을 위한 맞춤형 콘텐츠
        </p>

        <div className="flex flex-col sm:flex-row gap-4 justify-center">
          <Button size="lg" className="text-lg px-8 py-6">
            경기 분석 시작하기
          </Button>
          <Button size="lg" variant="outline" className="text-lg px-8 py-6 bg-transparent">
            <TrendingUp className="mr-2 h-5 w-5" />
            시즌 통계 보기
          </Button>
        </div>
      </div>

      <div className="absolute bottom-0 left-0 right-0 h-32 bg-gradient-to-t from-background to-transparent" />
    </section>
  )
}
