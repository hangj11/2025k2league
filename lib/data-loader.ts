import fs from 'fs'
import path from 'path'
import Papa from 'papaparse'

export interface MatchInfo {
  game_id: string
  season_id: string
  competition_id: string
  game_day: number
  game_date: string
  home_team_id: string
  away_team_id: string
  home_score: number
  away_score: number
  venue: string
  competition_name: string
  country_name: string
  season_name: string
  home_team_name: string
  home_team_name_ko: string
  away_team_name: string
  away_team_name_ko: string
}

export interface RawData {
  game_id: string
  action_id: number
  period_id: number
  time_seconds: number
  team_id: string
  player_id: string
  result_name: string
  start_x: number
  start_y: number
  end_x: number
  end_y: number
  dx: number
  dy: number
  type_name: string
  player_name_ko: string
  team_name_ko: string
  position_name: string
  main_position: string
}

let matchInfoCache: MatchInfo[] | null = null
let rawDataCache: RawData[] | null = null

export function loadMatchInfo(): MatchInfo[] {
  if (matchInfoCache) {
    return matchInfoCache
  }

  const filePath = path.join(process.cwd(), 'lib', 'match_info.csv')
  const fileContent = fs.readFileSync(filePath, 'utf-8')
  
  const result = Papa.parse<MatchInfo>(fileContent, {
    header: true,
    skipEmptyLines: true,
    transform: (value, field) => {
      if (field === 'game_day' || field === 'home_score' || field === 'away_score') {
        return parseInt(value) || 0
      }
      return value
    }
  })

  matchInfoCache = result.data
  return matchInfoCache
}

export function loadRawData(): RawData[] {
  if (rawDataCache) {
    return rawDataCache
  }

  const filePath = path.join(process.cwd(), 'lib', 'raw_data.csv')
  const fileContent = fs.readFileSync(filePath, 'utf-8')
  
  const result = Papa.parse<RawData>(fileContent, {
    header: true,
    skipEmptyLines: true,
    transform: (value, field) => {
      if (field === 'action_id' || field === 'period_id' || field === 'time_seconds') {
        return parseInt(value) || 0
      }
      if (field === 'start_x' || field === 'start_y' || field === 'end_x' || field === 'end_y' || 
          field === 'dx' || field === 'dy') {
        return parseFloat(value) || 0
      }
      return value
    }
  })

  rawDataCache = result.data
  return rawDataCache
}

export function getRecentMatches(limit: number = 10): MatchInfo[] {
  const matches = loadMatchInfo()
  return matches
    .sort((a, b) => new Date(b.game_date).getTime() - new Date(a.game_date).getTime())
    .slice(0, limit)
}

export function getTeamStats(): Array<{
  team_name_ko: string
  played: number
  wins: number
  draws: number
  losses: number
  goals_for: number
  goals_against: number
  points: number
}> {
  const matches = loadMatchInfo()
  const teamStatsMap = new Map<string, {
    played: number
    wins: number
    draws: number
    losses: number
    goals_for: number
    goals_against: number
  }>()

  matches.forEach(match => {
    // Home team stats
    const homeTeam = match.home_team_name_ko
    if (!teamStatsMap.has(homeTeam)) {
      teamStatsMap.set(homeTeam, { played: 0, wins: 0, draws: 0, losses: 0, goals_for: 0, goals_against: 0 })
    }
    const homeStats = teamStatsMap.get(homeTeam)!
    homeStats.played++
    homeStats.goals_for += match.home_score
    homeStats.goals_against += match.away_score
    if (match.home_score > match.away_score) {
      homeStats.wins++
    } else if (match.home_score === match.away_score) {
      homeStats.draws++
    } else {
      homeStats.losses++
    }

    // Away team stats
    const awayTeam = match.away_team_name_ko
    if (!teamStatsMap.has(awayTeam)) {
      teamStatsMap.set(awayTeam, { played: 0, wins: 0, draws: 0, losses: 0, goals_for: 0, goals_against: 0 })
    }
    const awayStats = teamStatsMap.get(awayTeam)!
    awayStats.played++
    awayStats.goals_for += match.away_score
    awayStats.goals_against += match.home_score
    if (match.away_score > match.home_score) {
      awayStats.wins++
    } else if (match.home_score === match.away_score) {
      awayStats.draws++
    } else {
      awayStats.losses++
    }
  })

  return Array.from(teamStatsMap.entries())
    .map(([team_name_ko, stats]) => ({
      team_name_ko,
      ...stats,
      points: stats.wins * 3 + stats.draws
    }))
    .sort((a, b) => {
      if (b.points !== a.points) return b.points - a.points
      const aGD = a.goals_for - a.goals_against
      const bGD = b.goals_for - b.goals_against
      if (bGD !== aGD) return bGD - aGD
      return b.goals_for - a.goals_for
    })
    .map((team, index) => ({
      ...team,
      rank: index + 1
    }))
}

export function getMatchStats(gameId: string) {
  const rawData = loadRawData()
  const matchData = rawData.filter(row => row.game_id === gameId && row.team_name_ko)
  
  const teamStats = new Map<string, {
    passes: number
    successful_passes: number
    shots: number
    goals: number
    possession: number
  }>()

  matchData.forEach(action => {
    const team = action.team_name_ko
    if (!team || !teamStats.has(team)) {
      if (team) {
        teamStats.set(team, { passes: 0, successful_passes: 0, shots: 0, goals: 0, possession: 0 })
      }
    }
    if (!team) return
    
    const stats = teamStats.get(team)!
    if (!stats) return

    if (action.type_name === 'Pass') {
      stats.passes++
      if (action.result_name === 'Successful') {
        stats.successful_passes++
      }
    } else if (action.type_name === 'Shot' || action.type_name === 'Shot on target') {
      stats.shots++
    } else if (action.type_name === 'Goal') {
      stats.goals++
    }
  })

  return Array.from(teamStats.entries()).map(([team, stats]) => ({
    team,
    ...stats,
    pass_accuracy: stats.passes > 0 ? (stats.successful_passes / stats.passes * 100).toFixed(1) : '0'
  }))
}

export function getPlayerStats(gameId: string) {
  const rawData = loadRawData()
  const matchData = rawData.filter(row => row.game_id === gameId && row.player_name_ko && row.team_name_ko)
  
  const playerStats = new Map<string, {
    name: string
    team: string
    position: string
    passes: number
    successful_passes: number
    shots: number
    goals: number
  }>()

  matchData.forEach(action => {
    if (!action.player_name_ko || !action.team_name_ko) return
    
    const key = `${action.player_name_ko}_${action.team_name_ko}`
    if (!playerStats.has(key)) {
      playerStats.set(key, {
        name: action.player_name_ko,
        team: action.team_name_ko,
        position: action.position_name || action.main_position || 'N/A',
        passes: 0,
        successful_passes: 0,
        shots: 0,
        goals: 0
      })
    }
    const stats = playerStats.get(key)!
    if (!stats) return

    if (action.type_name === 'Pass') {
      stats.passes++
      if (action.result_name === 'Successful') {
        stats.successful_passes++
      }
    } else if (action.type_name === 'Shot' || action.type_name === 'Shot on target') {
      stats.shots++
    } else if (action.type_name === 'Goal') {
      stats.goals++
    }
  })

  return Array.from(playerStats.values())
    .filter(p => p.passes > 0 || p.shots > 0 || p.goals > 0)
    .sort((a, b) => {
      if (b.goals !== a.goals) return b.goals - a.goals
      if (b.shots !== a.shots) return b.shots - a.shots
      return b.successful_passes - a.successful_passes
    })
    .slice(0, 10)
}

