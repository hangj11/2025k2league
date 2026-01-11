# K-League 팬 서비스 앱

데이터 기반 K리그 팬 서비스 웹 애플리케이션

## 개요

이 프로젝트는 실제 K리그 경기 데이터(`match_info.csv`, `raw_data.csv`)를 활용하여 팬들에게 경기 정보, 팀 순위, 선수 통계, AI 기반 인사이트를 제공하는 웹 애플리케이션입니다.

## 주요 기능

### 1. 경기 하이라이트
- 최근 경기 결과를 카드 형태로 표시
- 경기 날짜, 장소, 점수 정보 제공
- 각 경기별 상세 분석 페이지로 이동

### 2. 팀 순위표
- 실제 경기 데이터를 기반으로 계산된 팀 순위
- 경기 수, 승/무/패, 득실차, 승점 표시
- 실시간 업데이트

### 3. AI 인사이트
- 데이터 기반 전술 분석
- 선수 퍼포먼스 분석
- 팀 통계 분석
- 경기 상세 분석

### 4. 경기 상세 분석
- 팀별 패스 성공률, 슛 수 등 상세 통계
- 주요 선수 퍼포먼스 (패스, 슛, 골)
- 경기별 액션 데이터 분석

### 5. 통계 대시보드
- 분석된 경기 수
- 추적 중인 선수 수
- 총 액션 수
- 참가 팀 수

## 기술 스택

- **Framework**: Next.js 16 (App Router)
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **UI Components**: Radix UI
- **Data Processing**: PapaParse (CSV 파싱)
- **Charts**: Recharts

## 데이터 구조

### match_info.csv
경기 기본 정보:
- game_id, game_date
- home_team_name_ko, away_team_name_ko
- home_score, away_score
- venue (경기장)

### raw_data.csv
경기 상세 액션 데이터:
- game_id, action_id
- player_name_ko, team_name_ko
- type_name (Pass, Shot, Goal 등)
- result_name (Successful 등)
- 위치 정보 (start_x, start_y, end_x, end_y)

## 설치 및 실행

### 필수 요구사항
- Node.js 18.x 이상
- npm 또는 pnpm

### 설치 방법

```bash
# 프로젝트 클론 (또는 다운로드)
cd v0-k-league-app-development

# 의존성 패키지 설치
npm install
# 또는
pnpm install
```

### 개발 서버 실행

```bash
# 개발 모드로 실행 (핫 리로드 지원)
npm run dev
# 또는
pnpm dev
```

개발 서버가 실행되면 브라우저에서 다음 주소로 접속:
- **로컬**: http://localhost:3000
- **네트워크**: http://[your-ip]:3000

### 프로덕션 빌드 및 실행

```bash
# 프로덕션 빌드 생성
npm run build
# 또는
pnpm build

# 프로덕션 서버 실행
npm start
# 또는
pnpm start
```

### 기타 명령어

```bash
# 코드 린팅 (코드 품질 검사)
npm run lint

# 타입 체크 (TypeScript)
npx tsc --noEmit
```

### 모바일에서 테스트하기

1. **로컬 네트워크 접속**:
   - 개발 서버 실행 후 터미널에 표시된 네트워크 주소 확인
   - 모바일 기기와 같은 Wi-Fi 네트워크에 연결
   - 모바일 브라우저에서 `http://[your-ip]:3000` 접속

2. **PWA 설치**:
   - 모바일 브라우저에서 앱 접속
   - 브라우저 메뉴에서 "홈 화면에 추가" 또는 "앱 설치" 선택
   - 설치 후 앱처럼 사용 가능

### 문제 해결

**포트가 이미 사용 중인 경우**:
```bash
# 다른 포트로 실행
npm run dev -- -p 3001
```

**빌드 오류 발생 시**:
```bash
# node_modules 삭제 후 재설치
rm -rf node_modules
npm install
npm run build
```

**Windows PowerShell에서 실행 시**:
```powershell
# PowerShell에서 실행
cd "d:\2026+dacon\v0-k-league-app-development"
npm install
npm run dev
```

## 프로젝트 구조

```
├── app/
│   ├── api/              # API 라우트
│   │   ├── matches/      # 경기 목록 API
│   │   ├── rankings/     # 팀 순위 API
│   │   ├── match/[gameId]/ # 경기 상세 API
│   │   └── stats/        # 통계 API
│   ├── match/[gameId]/   # 경기 상세 페이지
│   └── page.tsx          # 메인 페이지
├── components/            # React 컴포넌트
│   ├── match-highlights.tsx
│   ├── team-rankings.tsx
│   ├── ai-insights.tsx
│   └── stats-showcase.tsx
├── lib/
│   ├── data-loader.ts    # 데이터 로더 및 통계 계산
│   ├── match_info.csv    # 경기 정보 데이터
│   └── raw_data.csv      # 경기 상세 데이터
└── public/               # 정적 파일
```

## API 엔드포인트

- `GET /api/matches?limit=10` - 최근 경기 목록
- `GET /api/rankings` - 팀 순위
- `GET /api/match/[gameId]` - 경기 상세 정보 및 통계
- `GET /api/stats` - 전체 통계

## 데이터 기반 기능

모든 통계와 분석은 실제 CSV 데이터를 기반으로 계산됩니다:

1. **팀 순위 계산**: 모든 경기 결과를 집계하여 승점, 득실차 계산
2. **경기 통계**: raw_data를 분석하여 패스 성공률, 슛 수 등 계산
3. **선수 퍼포먼스**: 경기별 선수 액션 데이터 집계
4. **실시간 업데이트**: 데이터 변경 시 자동으로 통계 재계산

## 참고 자료

- [IBM 생성형 AI를 활용한 스포츠 팬 서비스](https://kr.newsroom.ibm.com/announcements?item=122787)
- [K리그 데이터 포털](https://portal.kleague.com/)

## 라이선스

이 프로젝트는 교육 및 개발 목적으로 제작되었습니다.