import { NextResponse } from 'next/server'
import { getTeamStats } from '@/lib/data-loader'

export async function GET() {
  try {
    const rankings = getTeamStats()
    return NextResponse.json({ rankings })
  } catch (error) {
    console.error('Error loading rankings:', error)
    return NextResponse.json({ error: 'Failed to load rankings' }, { status: 500 })
  }
}


