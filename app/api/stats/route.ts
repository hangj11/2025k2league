import { NextResponse } from 'next/server'
import { loadMatchInfo, loadRawData } from '@/lib/data-loader'

export async function GET() {
  try {
    const matches = loadMatchInfo()
    const rawData = loadRawData()
    
    const totalMatches = matches.length
    const totalActions = rawData.length
    const uniquePlayers = new Set(rawData.map(r => r.player_id).filter(Boolean)).size
    const uniqueTeams = new Set([
      ...matches.map(m => m.home_team_name_ko),
      ...matches.map(m => m.away_team_name_ko)
    ]).size

    return NextResponse.json({
      totalMatches,
      totalActions,
      uniquePlayers,
      uniqueTeams
    })
  } catch (error) {
    console.error('Error loading stats:', error)
    return NextResponse.json({ error: 'Failed to load stats' }, { status: 500 })
  }
}


