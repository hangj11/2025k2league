import { NextResponse } from 'next/server'
import { getMatchStats, getPlayerStats } from '@/lib/data-loader'
import { loadMatchInfo } from '@/lib/data-loader'

export async function GET(
  request: Request,
  { params }: { params: { gameId: string } }
) {
  try {
    const gameId = params.gameId
    const matches = loadMatchInfo()
    const match = matches.find(m => m.game_id === gameId)
    
    if (!match) {
      return NextResponse.json({ error: 'Match not found' }, { status: 404 })
    }

    const stats = getMatchStats(gameId)
    const players = getPlayerStats(gameId)

    return NextResponse.json({
      match,
      stats,
      players
    })
  } catch (error) {
    console.error('Error loading match details:', error)
    return NextResponse.json({ error: 'Failed to load match details' }, { status: 500 })
  }
}


