import { NextResponse } from 'next/server'
import { getRecentMatches } from '@/lib/data-loader'

export async function GET(request: Request) {
  try {
    const { searchParams } = new URL(request.url)
    const limit = parseInt(searchParams.get('limit') || '10')
    
    const matches = getRecentMatches(limit)
    return NextResponse.json({ matches })
  } catch (error) {
    console.error('Error loading matches:', error)
    return NextResponse.json({ error: 'Failed to load matches' }, { status: 500 })
  }
}


