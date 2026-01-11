# pylint: disable=line-too-long,missing-module-docstring,missing-class-docstring,missing-function-docstring,invalid-name,too-many-lines
import os
import random
import base64
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple, Dict, TYPE_CHECKING, Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
from dotenv import load_dotenv

try:
    from openai import OpenAI, OpenAIError  # type: ignore
except ImportError:  # ?��? OpenAI가 ?�어??최소 기능?� ?�작?�도�?
    OpenAI = None  # type: ignore
    OpenAIError = None  # type: ignore

try:
    import google.generativeai as genai  # type: ignore
except ImportError:
    genai = None  # type: ignore

if TYPE_CHECKING:
    from openai import OpenAI as OpenAIClient
else:
    OpenAIClient = Any


# === ?�경 ?�정 ===
load_dotenv()


def _repo_root_dir() -> Path:
    """Return the repository root directory (best-effort).

    Streamlit Community Cloud's working directory can differ from local `os.getcwd()`.
    Using the script location is more stable.
    """

    return Path(__file__).resolve().parent


def _find_data_file(filename: str) -> Optional[Path]:
    """Find a data file in known locations.

    Streamlit Community Cloud can execute with different working directories.
    We search multiple likely locations and also fall back to a small recursive search.
    """

    repo = _repo_root_dir()
    candidates = [
        repo / "open_data" / filename,
        repo / "lib" / filename,
        Path(os.getcwd()) / "open_data" / filename,
    ]
    for path in candidates:
        if path.exists():
            return path

    # Last resort: look anywhere under repo root
    try:
        for path in repo.rglob(filename):
            if path.is_file():
                return path
    except OSError:
        return None

    return None


def _require_data_file(filename: str) -> Path:
    path = _find_data_file(filename)
    if path is not None:
        return path

    repo = _repo_root_dir()
    searched = "\n".join(
        [
            f"- {(repo / 'open_data' / filename).as_posix()}",
            f"- {(repo / 'lib' / filename).as_posix()}",
            f"- {(Path(os.getcwd()) / 'open_data' / filename).as_posix()}",
        ]
    )
    st.error(
        "데이터 파일을 찾지 못했습니다. Streamlit Cloud에서는 저장소에 CSV가 포함되어 있어야 합니다.\n\n"
        f"필요 파일: {filename}\n\n검색한 경로:\n{searched}\n\n"
        "조치: GitHub 저장소에 `open_data/match_info.csv`, `open_data/raw_data.csv`가 실제로 커밋되어 있는지 확인하세요."
    )
    st.stop()
    # for type-checkers
    return repo / filename


def _get_font_cache_dir() -> Path:
    base_dir = os.getenv("LOCALAPPDATA") or os.getenv("APPDATA")
    if base_dir:
        return Path(base_dir) / "k-league-streamlit" / "fonts"
    return Path.home() / ".cache" / "k-league-streamlit" / "fonts"


def get_embedded_noto_sans_kr_css() -> str:
    """Download Noto Sans KR webfont once and cache as embedded CSS.

    Avoids relying on online @import at runtime; if network is unavailable, callers can
    fall back to system Korean fonts.
    """

    cache_dir = _get_font_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / "noto_sans_kr_embedded.css"

    if cache_file.exists():
        try:
            return cache_file.read_text(encoding="utf-8")
        except OSError:
            return ""

    css_url = "https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;600;700&display=swap"
    try:
        resp = requests.get(
            css_url,
            timeout=10,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )
            },
        )
        resp.raise_for_status()
        css = resp.text

        url_pattern = re.compile(r"url\\((['\\\"]?)(https://fonts\\.gstatic\\.com/[^)\\\"']+)\\1\\)")
        urls = sorted(set(match.group(2) for match in url_pattern.finditer(css)))

        for font_url in urls:
            font_resp = requests.get(font_url, timeout=15)
            font_resp.raise_for_status()
            b64 = base64.b64encode(font_resp.content).decode("ascii")
            css = css.replace(font_url, f"data:font/woff2;base64,{b64}")

        cache_file.write_text(css, encoding="utf-8")
        return css
    except (requests.RequestException, OSError, ValueError):
        return ""


@st.cache_data(show_spinner=False)
def load_match_info() -> pd.DataFrame:
    path = _require_data_file("match_info.csv")
    df = pd.read_csv(str(path))
    # ?�짜�?datetime?�로 변??
    df["game_date"] = pd.to_datetime(df["game_date"])
    return df


@st.cache_data(show_spinner=False)
def load_raw_data() -> pd.DataFrame:
    path = _require_data_file("raw_data.csv")
    df = pd.read_csv(str(path))
    return df


@dataclass
class MatchContext:
    game_id: str
    home_team: str
    away_team: str
    venue: str
    date: str
    home_score: int
    away_score: int


def get_match_context(match_row: pd.Series) -> MatchContext:
    return MatchContext(
        game_id=str(match_row["game_id"]),
        home_team=str(match_row["home_team_name_ko"]),
        away_team=str(match_row["away_team_name_ko"]),
        venue=str(match_row["venue"]),
        date=str(match_row["game_date"]),
        home_score=int(match_row["home_score"]),
        away_score=int(match_row["away_score"]),
    )


def compute_team_stats(raw: pd.DataFrame) -> pd.DataFrame:
    """경기 단위 raw_data에서 팀 기본 통계 계산"""
    if raw.empty:
        return pd.DataFrame()

    df = raw.copy()

    # ?�스 관??
    passes = df[df["type_name"] == "Pass"].groupby("team_name_ko").agg(
        passes=("action_id", "count"),
        successful_passes=("result_name", lambda x: (x == "Successful").sum()),
    )

    # ??/ �?
    shots = df[df["type_name"].isin(["Shot", "Shot on target", "Goal"])].groupby(
        "team_name_ko"
    ).agg(
        shots=("action_id", "count"),
        goals=("type_name", lambda x: (x == "Goal").sum()),
    )

    stats = passes.join(shots, how="outer").fillna(0)
    stats["pass_accuracy"] = np.where(
        stats["passes"] > 0,
        (stats["successful_passes"] / stats["passes"] * 100).round(1),
        0.0,
    )

    stats = stats.reset_index().rename(columns={"team_name_ko": "team"})
    return stats


def compute_player_stats(raw: pd.DataFrame, team_filter: Optional[List[str]] = None) -> pd.DataFrame:
    """경기 단위 raw_data에서 선수별 통계 계산"""
    df = raw.copy()
    df = df[df["player_name_ko"].notna()]
    if team_filter:
        df = df[df["team_name_ko"].isin(team_filter)]

    if df.empty:
        return pd.DataFrame()

    grouped = df.groupby(["player_name_ko", "team_name_ko", "position_name"], dropna=False)

    def count_cond(series: pd.Series, values: List[str]) -> int:
        return series.isin(values).sum()

    stats = grouped.agg(
        actions=("action_id", "count"),
        passes=("type_name", lambda s: count_cond(s, ["Pass"])),
        shots=("type_name", lambda s: count_cond(s, ["Shot", "Shot on target", "Goal"])),
        goals=("type_name", lambda s: count_cond(s, ["Goal"])),
    ).reset_index()

    stats["pass_ratio"] = np.where(
        stats["actions"] > 0, (stats["passes"] / stats["actions"] * 100).round(1), 0.0
    )
    stats["shot_ratio"] = np.where(
        stats["actions"] > 0, (stats["shots"] / stats["actions"] * 100).round(1), 0.0
    )
    return stats.sort_values(["goals", "shots", "passes"], ascending=False)


def compute_heatmap_data(raw: pd.DataFrame, period: Optional[int] = None) -> pd.DataFrame:
    df = raw.copy()
    if period:
        df = df[df["period_id"] == period]
    if df.empty:
        return df
    # 공을 가�??�치 기�? (start_x, start_y)
    return df[["start_x", "start_y", "team_name_ko"]].dropna()


@st.cache_data(show_spinner=False)
def compute_league_team_ratings(match_df: pd.DataFrame) -> pd.DataFrame:
    """
    리그 ?�체 match_info�?기반?�로 ?��?공격/?�비??지?��? 계산.
    - 경기 ?? ??�??? ?�점/?�점, ?�점, 경기???�점/?�점, ?�점/경기 ??
    """
    if match_df.empty:
        return pd.DataFrame()

    df = match_df.copy()

    # ???�정 ?�???�나???�이블로 ?�규??
    home = df[
        [
            "game_id",
            "home_team_name_ko",
            "home_score",
            "away_score",
        ]
    ].rename(
        columns={
            "home_team_name_ko": "team",
            "home_score": "goals_for",
            "away_score": "goals_against",
        }
    )
    away = df[
        [
            "game_id",
            "away_team_name_ko",
            "away_score",
            "home_score",
        ]
    ].rename(
        columns={
            "away_team_name_ko": "team",
            "away_score": "goals_for",
            "home_score": "goals_against",
        }
    )

    long_df = pd.concat([home, away], ignore_index=True)

    def result_row(row: pd.Series) -> str:
        if row["goals_for"] > row["goals_against"]:
            return "W"
        if row["goals_for"] == row["goals_against"]:
            return "D"
        return "L"

    long_df["result"] = long_df.apply(result_row, axis=1)

    grouped = long_df.groupby("team")
    stats = grouped.agg(
        matches=("game_id", "count"),
        wins=("result", lambda x: (x == "W").sum()),
        draws=("result", lambda x: (x == "D").sum()),
        losses=("result", lambda x: (x == "L").sum()),
        goals_for=("goals_for", "sum"),
        goals_against=("goals_against", "sum"),
    ).reset_index()

    stats["points"] = stats["wins"] * 3 + stats["draws"]
    stats["goal_diff"] = stats["goals_for"] - stats["goals_against"]
    stats["ppg"] = (stats["points"] / stats["matches"]).round(3)
    stats["avg_goals_for"] = (stats["goals_for"] / stats["matches"]).round(3)
    stats["avg_goals_against"] = (stats["goals_against"] / stats["matches"]).round(3)

    return stats.sort_values(["points", "goal_diff", "goals_for"], ascending=False).reset_index(drop=True)


def get_team_recent_form(match_df: pd.DataFrame, team: str, last_n: int = 5) -> pd.DataFrame:
    df = match_df[
        (match_df["home_team_name_ko"] == team) | (match_df["away_team_name_ko"] == team)
    ].copy()
    if df.empty:
        return df

    df["is_home"] = df["home_team_name_ko"] == team
    df["gf"] = np.where(df["is_home"], df["home_score"], df["away_score"])
    df["ga"] = np.where(df["is_home"], df["away_score"], df["home_score"])
    df["opponent"] = np.where(df["is_home"], df["away_team_name_ko"], df["home_team_name_ko"])
    df["result"] = np.where(df["gf"] > df["ga"], "W", np.where(df["gf"] == df["ga"], "D", "L"))
    df = df.sort_values("game_date", ascending=False).head(last_n)
    df["summary"] = df.apply(
        lambda r: f"{r['game_date']:%m/%d} {r['opponent']} ({int(r['gf'])}:{int(r['ga'])})",
        axis=1,
    )
    return df[
        ["game_id", "game_date", "opponent", "gf", "ga", "result", "summary", "venue", "is_home"]
    ]


def get_home_away_split(match_df: pd.DataFrame, team: str) -> Dict[str, Dict[str, float]]:
    home = match_df[match_df["home_team_name_ko"] == team]
    away = match_df[match_df["away_team_name_ko"] == team]

    def agg_side(df: pd.DataFrame, is_home: bool) -> Dict[str, float]:
        if df.empty:
            return {"matches": 0, "gf": 0.0, "ga": 0.0, "ppg": 0.0}
        gf_col = "home_score" if is_home else "away_score"
        ga_col = "away_score" if is_home else "home_score"
        wins = (df[gf_col] > df[ga_col]).sum()
        draws = (df[gf_col] == df[ga_col]).sum()
        matches = len(df)
        points = wins * 3 + draws
        return {
            "matches": float(matches),
            "gf": float(df[gf_col].mean()),
            "ga": float(df[ga_col].mean()),
            "ppg": float(points / matches) if matches else 0.0,
        }

    return {"home": agg_side(home, True), "away": agg_side(away, False)}


def get_head_to_head(match_df: pd.DataFrame, home_team: str, away_team: str, last_n: int = 6) -> pd.DataFrame:
    df = match_df[
        (
            (match_df["home_team_name_ko"] == home_team)
            & (match_df["away_team_name_ko"] == away_team)
        )
        | (
            (match_df["home_team_name_ko"] == away_team)
            & (match_df["away_team_name_ko"] == home_team)
        )
    ].copy()

    if df.empty:
        return df

    df["home_is_selected"] = df["home_team_name_ko"] == home_team
    df["selected_gf"] = np.where(df["home_is_selected"], df["home_score"], df["away_score"])
    df["selected_ga"] = np.where(df["home_is_selected"], df["away_score"], df["home_score"])
    df["result"] = np.where(df["selected_gf"] > df["selected_ga"], "W", np.where(df["selected_gf"] == df["selected_ga"], "D", "L"))
    df["label"] = df.apply(
        lambda r: f"{r['game_date']:%Y-%m-%d} {r['home_team_name_ko']} {int(r['home_score'])}:{int(r['away_score'])} {r['away_team_name_ko']}",
        axis=1,
    )
    return df.sort_values("game_date", ascending=False).head(last_n)[
        ["game_id", "game_date", "home_team_name_ko", "away_team_name_ko", "home_score", "away_score", "result", "label"]
    ]


def render_form_badges(form_df: pd.DataFrame) -> str:
    if form_df.empty:
        return "데이터 없음"
    color_map = {"W": "#2ecc71", "D": "#f1c40f", "L": "#e74c3c"}
    badges = []
    for _, row in form_df.iterrows():
        color = color_map.get(row["result"], "#95a5a6")
        badges.append(
            f"<span style='display:inline-block;background:{color};color:#fff;padding:4px 8px;border-radius:6px;margin-right:6px;font-size:12px;'>"
            f"{row['result']} {row['summary']}"
            "</span>"
        )
    return " ".join(badges)


def build_player_skill_cards(
    raw_df: pd.DataFrame,
    home_team: str,
    away_team: str,
    top_n: int = 5,
) -> pd.DataFrame:
    stats = compute_player_stats(raw_df, team_filter=[home_team, away_team])
    if stats.empty:
        return stats

    stats["pass_score"] = (
        (60 + 0.4 * stats["pass_ratio"] + 0.1 * stats["passes"]).clip(40, 99).round(0)
    )
    stats["shot_score"] = (
        (55 + 0.8 * stats["shot_ratio"] + 3 * stats["goals"]).clip(40, 99).round(0)
    )
    stats["impact"] = (
        stats["actions"].rank(pct=True) * 40
        + stats["goals"] * 4
        + stats["shots"] * 1.5
        + stats["passes"] * 0.5
    ).clip(40, 99).round(0)

    cards = stats.rename(
        columns={
            "player_name_ko": "선수",
            "team_name_ko": "팀",
            "position_name": "포지션",
            "goals": "골",
            "shots": "슈팅",
            "passes": "패스",
        }
    )
    cards = cards[["선수", "팀", "포지션", "impact", "pass_score", "shot_score", "골", "슈팅", "패스"]]
    cards = cards.sort_values(["impact", "골", "슈팅"], ascending=False).head(top_n)
    return cards.reset_index(drop=True)


def make_confidence_gauge(score: float) -> go.Figure:
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": "#2563eb"},
                "steps": [
                    {"range": [0, 50], "color": "#fef3c7"},
                    {"range": [50, 75], "color": "#bfdbfe"},
                    {"range": [75, 100], "color": "#a7f3d0"},
                ],
            },
            number={"suffix": "%"},
        )
    )
    fig.update_layout(height=240, margin=dict(l=20, r=20, t=30, b=10))
    return fig


def compute_confidence_score(home_form: pd.DataFrame, away_form: pd.DataFrame, h2h_count: int, randomness: int) -> float:
    base = 65.0
    coverage = min(len(home_form), 6) * 2 + min(len(away_form), 6) * 2 + h2h_count * 1.5
    score = base + coverage - randomness * 0.2
    return float(np.clip(score, 40, 96))


WEATHER_CODES: Dict[int, str] = {
    0: "맑음",
    1: "대체로 맑음",
    2: "부분적으로 흐림",
    3: "흐림",
    45: "안개",
    48: "착빙 안개",
    51: "약한 이슬비",
    53: "보통 이슬비",
    55: "강한 이슬비",
    56: "약한 착빙 이슬비",
    57: "강한 착빙 이슬비",
    61: "약한 비",
    63: "보통 비",
    65: "강한 비",
    66: "약한 얼음 비",
    67: "강한 얼음 비",
    71: "약한 눈",
    73: "보통 눈",
    75: "강한 눈",
    77: "진눈깨비",
    80: "가벼운 소나기",
    81: "보통 소나기",
    82: "강한 소나기",
    85: "약한 눈 소나기",
    86: "강한 눈 소나기",
    95: "천둥번개",
    96: "천둥 + 약한 우박",
    99: "천둥 + 강한 우박",
}


def fetch_live_weather(location: str) -> Tuple[str, str]:
    """Geocode the location and fetch current weather via Open-Meteo."""
    if not location:
        return "", ""

    try:
        geo_resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": location, "count": 1, "language": "ko", "format": "json"},
            timeout=5,
        )
        geo_resp.raise_for_status()
        geo_data = geo_resp.json()
        results = geo_data.get("results") or []
        if not results:
            return "", ""

        place = results[0]
        lat = place.get("latitude")
        lon = place.get("longitude")
        if lat is None or lon is None:
            return "", ""

        weather_resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current_weather": True,
                "timezone": "Asia/Seoul",
            },
            timeout=5,
        )
        weather_resp.raise_for_status()
        weather_data = weather_resp.json().get("current_weather") or {}

        code = int(weather_data.get("weathercode", -1))
        temp = weather_data.get("temperature")
        desc = WEATHER_CODES.get(code, "날씨 정보 없음")
        temp_text = f"{temp:.1f}°C" if isinstance(temp, (int, float)) else ""
        return desc, temp_text
    except requests.RequestException:
        return "", ""


def format_weather_text(location: str, description: str, temperature: str) -> str:
    """날씨를 한 줄로 요약한다. OpenAI 키가 없으면 원문을 반환한다."""
    if not description and not temperature:
        return "실시간 날씨를 불러오지 못했습니다."

    base_text = f"{description}{', ' if temperature else ''}{temperature}"

    client = get_openai_client()
    if client is None:
        return base_text

    prompt = f"""
당신은 축구 팬을 위한 날씨 브리핑을 아주 짧게 만듭니다.
- 20자 이내
- 예: "흐림, 12°C"

[입력]
- 장소: {location}
- 날씨 설명: {description}
- 기온: {temperature}

한국어 한 줄만 출력하세요.
"""

    return call_llm(prompt, model="gpt-4o-mini")[:80]


def update_weather_note(location: str) -> None:
    """Streamlit callback: update st.session_state['weather_note'] safely."""
    desc, temp = fetch_live_weather(location)
    if not desc and not temp:
        st.session_state["weather_feedback"] = ("warning", "실시간 날씨를 가져오지 못했습니다. 위치를 다시 확인해 주세요.")
        return

    st.session_state["weather_note"] = format_weather_text(location, desc, temp)
    st.session_state["weather_feedback"] = ("success", f"{location} 실시간 날씨를 갱신했습니다.")


def get_openai_client() -> Optional["OpenAIClient"]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        # Streamlit Community Cloud: store secrets in Settings -> Secrets
        # They are not always exported as environment variables.
        secrets = getattr(st, "secrets", None)
        if secrets is not None:
            api_key = str(secrets.get("OPENAI_API_KEY", "")).strip()
    if not api_key or OpenAI is None:
        return None
    return OpenAI(api_key=api_key)


def _get_gemini_api_key() -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        return key
    secrets = getattr(st, "secrets", None)
    if secrets is None:
        return ""
    return str(secrets.get("GEMINI_API_KEY", "")).strip()


def _call_gemini(prompt: str, model: str = "gemini-1.5-flash") -> Optional[str]:
    """Call Gemini if available; returns None if not configured."""
    api_key = _get_gemini_api_key()
    if not api_key or genai is None:
        return None

    genai.configure(api_key=api_key)
    gm = genai.GenerativeModel(model_name=model)
    resp = gm.generate_content(prompt)
    # google-generativeai returns .text on the response
    text = getattr(resp, "text", None)
    if not text:
        return None
    return str(text)


def call_llm(prompt: str, model: str = "gpt-4o-mini") -> str:
    """LLM 호출 – 키가 없으면 규칙 기반 간단 요약으로 대체"""
    client = get_openai_client()
    if client is None:
        gem = _call_gemini(prompt)
        if gem:
            return gem
        # Fallback: 어떤 LLM 키도 없을 때는 프롬프트 일부를 그대로 보여준다.
        return "⚠️ LLM API 키가 설정되어 있지 않아, 규칙 기반(프롬프트 일부)으로 응답합니다.\n\n" + prompt[:1200]

    def _fallback_scenario_answer_from_prompt(text: str) -> Optional[str]:
        if "[현재 시나리오]" not in text or "[시뮬레이션 핵심 결과]" not in text:
            return None

        def _m(pattern: str) -> Optional[str]:
            m = re.search(pattern, text)
            return m.group(1).strip() if m else None

        home = _m(r"홈:\s*(.+)") or "홈팀"
        away = _m(r"원정:\s*(.+)") or "원정팀"

        p_home = _m(r"홈승\s*([0-9.]+)%")
        p_draw = _m(r"무\s*([0-9.]+)%")
        p_away = _m(r"원정승\s*([0-9.]+)%")

        xg_home = _m(r"xG\)?:\s*[^\n]*?" + re.escape(home) + r"\s*([0-9.]+)")
        xg_away = _m(r"xG\)?:\s*[^\n]*?" + re.escape(away) + r"\s*([0-9.]+)")
        scoreline = _m(r"한 가지 가능한 스코어:\s*(.+)")
        conf = _m(r"신뢰도\(안정성\):\s*([0-9.]+)\s*/\s*100")
        question = _m(r"\[사용자 질문\]\s*(.+)") or ""

        try:
            hxg = float(xg_home) if xg_home else None
        except ValueError:
            hxg = None
        try:
            axg = float(xg_away) if xg_away else None
        except ValueError:
            axg = None

        advantage = None
        if hxg is not None and axg is not None:
            advantage = home if hxg >= axg else away

        # 5~8문장, 해설 톤, 단정 대신 가능성/흐름
        if any(k in question for k in ["공격수", "스트라이커", "골", "활약"]):
            return (
                f"선수 명단이 주어지지 않아 특정 공격수를 지목하긴 어렵습니다. "
                f"다만 이번 시나리오에선 {home}의 기대 득점이 더 높게 잡혀, 박스 근처에서 결정적인 장면을 더 자주 만들 가능성이 있어요. "
                f"그래서 {home} 쪽 최전방이나 세컨드러너가 뒷공간으로 침투할 때 한두 번은 ‘좋은 타이밍’이 나올 흐름입니다. "
                f"반대로 {away}도 xG가 낮지 않아서, 전환 한 방이나 세트피스에서 공격수가 한 번에 판을 흔들 여지는 충분합니다. "
                f"예상 스코어가 {scoreline or '접전'}로 잡힌 만큼, 특정 한 명이 독주하기보단 찬스를 누가 먼저 마무리하느냐가 갈릴 가능성이 큽니다. "
                f"신뢰도가 {conf or '중간'} 수준이라 변동성도 있으니, 라인업(선발 공격수/윙)까지 알려주면 그 조합 기준으로 더 그럴듯한 ‘핵심 역할’까지 좁혀 설명해드릴게요."
            )

        # 일반 질문용
        prob_txt = None
        if p_home and p_draw and p_away:
            prob_txt = f"승/무/패 흐름은 홈 {p_home}%, 무 {p_draw}%, 원정 {p_away}% 정도로 요약됩니다."

        return (
            f"이번 시나리오는 전체적으로 접전 양상에서 한쪽이 근소하게 앞서는 그림이에요. "
            f"{prob_txt or ''} "
            f"기대 득점 흐름만 보면 {(advantage + ' 쪽이 찬스를 조금 더 만들 가능성') if advantage else '양 팀이 비슷한 찬스를 주고받을 가능성'}이 있습니다. "
            f"그래서 경기 초반엔 탐색전이 길어지다가도, 한 번 템포가 올라가면 연속 찬스가 나올 수 있어요. "
            f"예상 스코어가 {scoreline or '접전'}로 나온 것도 그런 ‘오락가락하는 흐름’과 맞닿아 있습니다. "
            f"신뢰도가 {conf or '중간'} 수준이라 작은 변수(선제골, 경고 누적, 교체 타이밍)에 따라 체감 흐름이 크게 바뀔 수 있습니다."
        )

    try:
        resp = client.responses.create(
            model=model,
            input=prompt,
        )
        # ?�일 text 출력 가??
        return resp.output_text  # type: ignore[attr-defined]
    except OpenAIError as e:  # type: ignore[misc]
        err_text = str(e)
        prompt_preview = prompt[:1200]

        # quota/429 계열은 .env 유무와 무관하게 billing/usage 문제일 수 있음
        is_quota = "insufficient_quota" in err_text or "exceeded your current quota" in err_text
        is_429 = "Error code: 429" in err_text or " 429" in err_text
        is_401 = " 401" in err_text or "invalid_api_key" in err_text or "Incorrect API key" in err_text

        offline = _fallback_scenario_answer_from_prompt(prompt)

        if is_quota:
            gem = _call_gemini(prompt)
            if gem:
                return (
                    "⚠️ OpenAI 쿼터/크레딧 부족으로 Gemini로 대체 응답합니다.\n\n" + gem
                )
            msg = (
                "⚠️ OpenAI API 호출이 'insufficient_quota'(쿼터/크레딧 부족)로 거절되었습니다. "
                "`.env`에 키가 있어도 결제/크레딧이 없으면 이 오류가 납니다.\n"
                "- 해결: OpenAI 대시보드에서 Billing/Usage 확인 후 결제 설정/크레딧 추가, 또는 다른 유효한 API 키로 교체\n"
            )
            if offline:
                msg += "\n[임시 오프라인 답변]\n" + offline + "\n"
            msg += "\n[디버그: 프롬프트 일부]\n" + prompt_preview
            return msg

        if is_401:
            msg = (
                "⚠️ OpenAI API 인증(401) 오류입니다. OPENAI_API_KEY가 잘못되었거나 권한이 없는 키일 수 있습니다.\n"
                "- 해결: 키를 재발급/교체 후 Streamlit 서버를 재시작하세요.\n"
            )
            msg += "\n[디버그: 프롬프트 일부]\n" + prompt_preview
            return msg

        if is_429:
            gem = _call_gemini(prompt)
            if gem:
                return (
                    "⚠️ OpenAI 429로 Gemini로 대체 응답합니다.\n\n" + gem
                )
            msg = (
                "⚠️ OpenAI API 429(요청 거절) 오류입니다. 일시적인 rate limit이거나, 계정 크레딧/쿼터 이슈일 수 있습니다.\n"
                "- 해결: 잠시 후 재시도하거나, Billing/Usage(크레딧) 상태를 확인하세요.\n"
            )
            if offline:
                msg += "\n[임시 오프라인 답변]\n" + offline + "\n"
            msg += "\n[디버그: 프롬프트 일부]\n" + prompt_preview
            return msg

        return f"LLM 호출 중 오류가 발생했습니다: {e}\n\n프롬프트(일부)를 함께 표시합니다.\n\n{prompt_preview}"


def build_game_summary_prompt(ctx: MatchContext, team_stats: pd.DataFrame) -> str:
    stats_txt = team_stats.to_markdown(index=False) if not team_stats.empty else "데이터가 거의 없습니다."

    return f"""
당신은 K리그 전문 축구 전술 분석가입니다.
아래 경기 메타 정보와 주요 통계를 바탕으로 한국어로 자연스럽게 경기 요약을 작성하세요.

[경기 정보]
- 경기 ID: {ctx.game_id}
- 날짜: {ctx.date}
- 장소: {ctx.venue}
- 매치업: {ctx.home_team} vs {ctx.away_team}
- 스코어: {ctx.home_team} {ctx.home_score} : {ctx.away_score} {ctx.away_team}

[팀 통계 (passes, successful_passes, shots, goals, pass_accuracy)]
{stats_txt}

[작성 가이드]
1) 전/후반 흐름을 구분해 설명하세요.
2) 득점이 나온 맥락(전개/세트피스/압박/전환)을 전술적으로 분석하세요.
3) 패스 성공률과 슈팅/득점 간의 관계를 해석하세요.
4) 4~6문장, 읽기 쉬운 톤으로 작성하세요.
"""


def build_player_report_prompt(
    ctx: MatchContext,
    player_row: pd.Series,
    player_stats: pd.DataFrame,
) -> str:
    name = str(player_row["player_name_ko"])
    team = str(player_row["team_name_ko"])
    pos = str(player_row.get("position_name") or player_row.get("main_position") or "")

    row_stats = player_stats[
        (player_stats["player_name_ko"] == name) & (player_stats["team_name_ko"] == team)
    ]

    stats_txt = row_stats.to_markdown(index=False) if not row_stats.empty else "해당 선수의 통계가 거의 없습니다."

    return f"""
당신은 K리그 전문 퍼포먼스 분석가입니다.
아래 경기/선수 정보와 선수 통계를 바탕으로 한국어 선수 리포트를 작성하세요.

[경기 정보]
- 경기 ID: {ctx.game_id}
- 매치업: {ctx.home_team} vs {ctx.away_team}
- 스코어: {ctx.home_team} {ctx.home_score} : {ctx.away_score} {ctx.away_team}

[선수 정보]
- 이름: {name}
- 팀: {team}
- 포지션: {pos}

[선수 통계]
{stats_txt}

[작성 가이드]
1) 이 선수가 경기에서 수행한 역할(빌드업/압박/마무리/연계)을 요약하세요.
2) 패스/슈팅/득점 비중을 근거로 공격·수비 성향을 해석하세요.
3) 3~5문장, 코치/팬 모두 이해하기 쉬운 톤으로 작성하세요.
"""


def build_flow_analysis_prompt(
    ctx: MatchContext,
    heatmap_info: str,
    team_stats: pd.DataFrame,
) -> str:
    stats_txt = (
        team_stats.to_markdown(index=False) if not team_stats.empty else "팀 통계가 거의 없습니다."
    )
    return f"""
당신은 K리그 전술 분석 전문가입니다.
아래 경기 정보, 히트맵 요약, 팀 통계를 바탕으로 경기 흐름을 한국어로 분석해 주세요.

[경기 정보]
- 경기 ID: {ctx.game_id}
- 매치업: {ctx.home_team} vs {ctx.away_team}
- 스코어: {ctx.home_team} {ctx.home_score} : {ctx.away_score} {ctx.away_team}

[히트맵 요약]
{heatmap_info}

[팀 통계]
{stats_txt}

[작성 가이드]
1) 전/후반 또는 선택 구간별로 경기 흐름 변화(우세 구간, 주도권 변화)를 설명하세요.
2) 공격이 집중된 구역(좌/중앙/우, 하프스페이스 등)을 근거로 해석하세요.
3) 전술 변화나 압박 강도 변화가 있었다면 "추론"임을 명시하고 제시하세요.
4) 4~6문장으로 간결하게 작성하세요.
"""


def build_chat_prompt(
    ctx: MatchContext,
    question: str,
    team_stats: pd.DataFrame,
    player_stats: pd.DataFrame,
) -> str:
    team_txt = team_stats.to_markdown(index=False) if not team_stats.empty else "팀 통계 없음"
    player_txt = (
        player_stats.head(15).to_markdown(index=False) if not player_stats.empty else "선수 통계 없음"
    )

    return f"""
당신은 K리그 전문 축구 데이터 분석가이자 해설자입니다.
아래 경기 정보와 팀/선수 통계를 바탕으로 사용자의 질문에 한국어로 답변하세요.
통계로 확실히 뒷받침되지 않는 내용은 "추론"임을 명시하세요.

[경기 정보]
- 경기 ID: {ctx.game_id}
- 매치업: {ctx.home_team} vs {ctx.away_team}
- 스코어: {ctx.home_team} {ctx.home_score} : {ctx.away_score} {ctx.away_team}

[팀 통계]
{team_txt}

[선수 통계 (상위 15명)]
{player_txt}

[사용자 질문]
{question}

[답변 가이드]
1) 자연스러운 문장으로 3~6문장 정도로 답하세요.
2) 가능하면 구체적인 수치(예: 패스 성공률, 슈팅 수, 골 수)를 언급하세요.
3) 데이터로 확실하지 않은 부분은 "추론"임을 명시하세요.
"""


# pylint: disable=too-many-arguments
def build_simulation_prompt(
    home_team: str,
    away_team: str,
    home_stats: pd.Series,
    away_stats: pd.Series,
    sim_config: Dict[str, str],
    expected_scores: Tuple[float, float],
    sampled_scores: Tuple[int, int],
    win_probs: Dict[str, float],
) -> str:
    """
    매치 시뮬레이션 결과를 바탕으로 베팅/전술 관점 설명 프롬프트를 생성한다.
    """
    home_exp, away_exp = expected_scores
    home_goal, away_goal = sampled_scores

    base_info = f"""
[시뮬레이션 대상 경기]
- 홈 팀: {home_team}
- 원정 팀: {away_team}

[리그 누적 지표 - {home_team}]
- 경기 수: {int(home_stats['matches'])}
- 전적: {int(home_stats['wins'])}승 {int(home_stats['draws'])}무 {int(home_stats['losses'])}패
- 득/실: {int(home_stats['goals_for'])}/{int(home_stats['goals_against'])} (득실차 {int(home_stats['goal_diff'])})
- 경기당 득점/실점: {home_stats['avg_goals_for']:.2f}/{home_stats['avg_goals_against']:.2f}
- PPG(경기당 승점): {home_stats['ppg']:.2f}

[리그 누적 지표 - {away_team}]
- 경기 수: {int(away_stats['matches'])}
- 전적: {int(away_stats['wins'])}승 {int(away_stats['draws'])}무 {int(away_stats['losses'])}패
- 득/실: {int(away_stats['goals_for'])}/{int(away_stats['goals_against'])} (득실차 {int(away_stats['goal_diff'])})
- 경기당 득점/실점: {away_stats['avg_goals_for']:.2f}/{away_stats['avg_goals_against']:.2f}
- PPG(경기당 승점): {away_stats['ppg']:.2f}

[사용자 시나리오 설정]
- 공격 성향: {sim_config.get('style')}
- 수비 라인: {sim_config.get('line_height')}
- 압박 강도: {sim_config.get('pressing')} / 100
- 랜덤성(변동성): {sim_config.get('randomness')} / 100

[모델 기반 기대 득점]
- {home_team}: {home_exp:.2f}
- {away_team}: {away_exp:.2f}

[샘플링된 예측 스코어]
- {home_team} {home_goal} : {away_goal} {away_team}

[승/무/패 확률(경험적 추정)]
- {home_team} 승: {win_probs['home']:.1f}%
- 무승부: {win_probs['draw']:.1f}%
- {away_team} 승: {win_probs['away']:.1f}%
"""

    return f"""
당신은 K리그 데이터를 기반으로 매치 예측/전술/베팅 관점을 설명하는 축구 분석가입니다.
아래 리그 지표와 사용자 시나리오 설정을 바탕으로 경기 결과를 예측하고,
왜 그런 결과가 나왔는지 전술 요인 관점에서 설명하세요.

{base_info}

[작성 가이드]
1) 시뮬레이션 결과를 근거로 어떤 팀이 더 우세한지 설명하세요.
2) 공격 성향/수비 라인/압박 강도가 기대 득점과 경기 흐름에 미친 영향을 해석하세요.
3) "다득점 가능성" 또는 "로우 스코어" 가능성을 함께 언급하세요.
4) 5~8문장, 자연스러운 문장으로 작성하세요.
5) 주장에는 반드시 위 숫자(지표/확률/기대득점)를 인용해 근거를 붙이세요.
"""


def build_match_preview_prompt(
    home_team: str,
    away_team: str,
    expected_scores: Tuple[float, float],
    win_probs: Dict[str, float],
    home_form: pd.DataFrame,
    away_form: pd.DataFrame,
    home_split: Dict[str, Dict[str, float]],
    away_split: Dict[str, Dict[str, float]],
    weather: str,
    importance: str,
    player_cards: pd.DataFrame,
) -> str:
    home_form_txt = home_form[["summary", "result"]].to_markdown(index=False) if not home_form.empty else "최근 경기 데이터 없음"
    away_form_txt = away_form[["summary", "result"]].to_markdown(index=False) if not away_form.empty else "최근 경기 데이터 없음"

    def split_txt(split: Dict[str, Dict[str, float]], label: str) -> str:
        side = split.get(label, {"matches": 0, "gf": 0, "ga": 0, "ppg": 0})
        return f"{label.upper()} - 평균 득점 {side['gf']:.2f}, 평균 실점 {side['ga']:.2f}, PPG {side['ppg']:.2f}"

    home_split_txt = split_txt(home_split, "home") + " | " + split_txt(home_split, "away")
    away_split_txt = split_txt(away_split, "home") + " | " + split_txt(away_split, "away")

    player_txt = player_cards.to_markdown(index=False) if not player_cards.empty else "선수 이벤트 데이터가 부족합니다."

    return f"""
당신은 K리그 경기 프리뷰를 작성하는 분석가입니다.
아래 데이터를 근거로 한국어로 자연스러운 경기 프리뷰를 작성하세요.

[경기]
- 홈: {home_team}
- 원정: {away_team}
- 경기 중요도: {importance}
- 예상 스코어(기대 득점): {expected_scores[0]:.1f} : {expected_scores[1]:.1f}
- 승/무/패 확률: 홈승 {win_probs['home']:.1f}%, 무 {win_probs['draw']:.1f}%, 원정승 {win_probs['away']:.1f}%
- 날씨: {weather}

[최근 폼]
- {home_team}: {home_form_txt}
- {away_team}: {away_form_txt}

[홈/원정 스플릿]
- {home_team}: {home_split_txt}
- {away_team}: {away_split_txt}

[선수 카드(요약)]
{player_txt}

[작성 가이드]
1) 득점 패턴과 홈/원정 성향을 엮어 경기 흐름을 5~7문장으로 예측하세요.
2) 최근 폼(연승/연패, 득실 패턴)을 근거로 언급하세요.
3) 주요 선수 카드에서 보이는 강점(패스/슈팅/임팩트)을 1~2줄로 짚으세요.
4) 결론은 "홈이 약우세"/"원정이 우세"/"무승부 가능성"처럼 명확히 제시하세요.
"""


def get_match_and_raw(
    match_df: pd.DataFrame, raw_df: pd.DataFrame, game_id: Optional[str]
) -> Tuple[Optional[pd.Series], pd.DataFrame]:
    if not game_id:
        return None, raw_df.iloc[0:0]
    match_row = match_df[match_df["game_id"] == int(game_id)]
    if match_row.empty:
        return None, raw_df.iloc[0:0]
    match_row = match_row.iloc[0]
    match_raw = raw_df[raw_df["game_id"] == int(game_id)]
    return match_row, match_raw


def apply_analysis_selection(home_team: str, away_team: str, game_label: str) -> None:
    """Streamlit callback: set analysis selectors to a valid (home, away, game) tuple."""
    st.session_state["analysis_home_team"] = str(home_team)
    st.session_state["analysis_away_team"] = str(away_team)
    st.session_state["analysis_game_label"] = str(game_label)
    st.session_state["analysis_feedback"] = (
        "success",
        f"추천 설정 적용: {home_team} vs {away_team}",
    )


def format_game_label(row: pd.Series) -> str:
    return (
        f"{row['game_date'].strftime('%Y-%m-%d %H:%M')} | "
        f"{row['home_team_name_ko']} vs {row['away_team_name_ko']} "
        f"({row['home_score']}:{row['away_score']})"
    )


@dataclass(frozen=True)
class ScenarioConfig:
    home_team: str
    away_team: str
    importance: str
    offensive_tendency: float  # -1.0(수비적) ~ +1.0(공격적)
    defensive_line: float  # -1.0(낮게) ~ +1.0(높게)
    pressing: int  # 0~100
    randomness: int  # 0~100
    weather: str
    temperature_c: int
    name: str


@dataclass(frozen=True)
class ScenarioResult:
    home_win: float
    draw: float
    away_win: float
    home_xg: float
    away_xg: float
    sample_home_goals: int
    sample_away_goals: int
    confidence: float
    key_factors: str


def _clamp(value: float, low: float, high: float) -> float:
    return float(max(low, min(high, value)))


def _label_tendency(value: float, labels: Tuple[str, str, str]) -> str:
    if value <= -0.33:
        return labels[0]
    if value >= 0.33:
        return labels[2]
    return labels[1]


def get_team_pool_for_scenario(match_df: pd.DataFrame, league_ratings: pd.DataFrame) -> List[str]:
    if not league_ratings.empty and "team" in league_ratings.columns:
        teams = sorted(league_ratings["team"].astype(str).unique().tolist())
        return [t for t in teams if t and t.lower() != "nan"]

    if match_df.empty:
        return []

    teams = sorted(
        pd.unique(
            pd.concat(
                [
                    match_df["home_team_name_ko"].astype(str),
                    match_df["away_team_name_ko"].astype(str),
                ]
            )
        ).tolist()
    )
    return [t for t in teams if t and t.lower() != "nan"]


def get_team_stats_row(league_ratings: pd.DataFrame, team: str) -> Optional[pd.Series]:
    if league_ratings.empty or "team" not in league_ratings.columns:
        return None
    row = league_ratings[league_ratings["team"].astype(str) == str(team)]
    if row.empty:
        return None
    return row.iloc[0]


def simulate_match_from_scenario(config: ScenarioConfig, league_ratings: pd.DataFrame) -> ScenarioResult:
    league_avg_gf = float(league_ratings["avg_goals_for"].mean()) if not league_ratings.empty and "avg_goals_for" in league_ratings.columns else 1.2
    league_avg_ga = float(league_ratings["avg_goals_against"].mean()) if not league_ratings.empty and "avg_goals_against" in league_ratings.columns else 1.2

    home_row = get_team_stats_row(league_ratings, config.home_team)
    away_row = get_team_stats_row(league_ratings, config.away_team)

    base_home_att = float(home_row["avg_goals_for"]) if home_row is not None and "avg_goals_for" in home_row else league_avg_gf
    base_home_def = float(home_row["avg_goals_against"]) if home_row is not None and "avg_goals_against" in home_row else league_avg_ga
    base_away_att = float(away_row["avg_goals_for"]) if away_row is not None and "avg_goals_for" in away_row else league_avg_gf
    base_away_def = float(away_row["avg_goals_against"]) if away_row is not None and "avg_goals_against" in away_row else league_avg_ga

    # 리그 평균 대비 강도
    home_att_strength = base_home_att / max(0.2, league_avg_gf)
    home_def_strength = league_avg_ga / max(0.2, base_home_def)
    away_att_strength = base_away_att / max(0.2, league_avg_gf)
    away_def_strength = league_avg_ga / max(0.2, base_away_def)

    # 시나리오 효과(휴리스틱)
    pressing_norm = config.pressing / 100.0
    randomness_norm = config.randomness / 100.0

    tendency_label = _label_tendency(config.offensive_tendency, ("수비적", "균형", "공격적"))
    line_label = _label_tendency(config.defensive_line, ("낮게", "중간", "높게"))

    style_factor = config.offensive_tendency * 0.35
    line_factor = config.defensive_line * 0.25

    importance_boost = {
        "normal": 0.00,
        "relegation battle": 0.08,
        "title race": 0.06,
        "derby": 0.07,
    }.get(config.importance, 0.03)

    weather_goal_factor = {
        "sunny": 1.00,
        "rain": 0.92,
        "snow": 0.88,
    }.get(config.weather, 1.00)
    weather_volatility_boost = {
        "sunny": 0.00,
        "rain": 0.06,
        "snow": 0.10,
    }.get(config.weather, 0.00)

    # 온도: 극단일수록 템포/결정력 불확실성 증가
    temp_penalty = 0.0
    if config.temperature_c <= 0:
        temp_penalty = 0.06
    elif config.temperature_c >= 30:
        temp_penalty = 0.05

    volatility = _clamp(randomness_norm + weather_volatility_boost + temp_penalty, 0.0, 1.0)

    # 기대 득점(간단한 경기 역학)
    home_xg = (
        (0.62 * home_att_strength + 0.38 * (2 - away_def_strength))
        * league_avg_gf
        * (1.05 + 0.18 * importance_boost)
        + 0.18
        + style_factor * (1.0 + 0.55 * pressing_norm)
        + line_factor * 0.35
    )
    away_xg = (
        (0.62 * away_att_strength + 0.38 * (2 - home_def_strength))
        * league_avg_gf
        * (0.98 + 0.10 * importance_boost)
        + 0.06
        + style_factor * 0.20
        - line_factor * 0.25
    )

    home_xg = float(max(0.15, home_xg) * weather_goal_factor)
    away_xg = float(max(0.10, away_xg) * weather_goal_factor)

    # 몬테카를로 (Poisson)
    num_sims = 800
    sigma_home = max(0.05, home_xg * (0.18 + 0.35 * volatility))
    sigma_away = max(0.05, away_xg * (0.18 + 0.35 * volatility))

    home_lams = np.clip(np.random.normal(home_xg, sigma_home, size=num_sims), 0.05, None)
    away_lams = np.clip(np.random.normal(away_xg, sigma_away, size=num_sims), 0.05, None)
    home_goals_sim = np.random.poisson(home_lams)
    away_goals_sim = np.random.poisson(away_lams)

    home_win = float((home_goals_sim > away_goals_sim).mean() * 100)
    draw = float((home_goals_sim == away_goals_sim).mean() * 100)
    away_win = float(100.0 - home_win - draw)

    sample_home = int(np.round(np.mean(home_goals_sim)))
    sample_away = int(np.round(np.mean(away_goals_sim)))

    score_diff_std = float(np.std(home_goals_sim - away_goals_sim))
    confidence = _clamp(100.0 - (config.randomness * 0.55 + score_diff_std * 18.0), 0.0, 100.0)

    key_factors = (
        f"중요도: {config.importance}, "
        f"공격 성향: {tendency_label}, "
        f"수비 라인: {line_label}, "
        f"압박: {config.pressing}/100, "
        f"변동성: {config.randomness}/100, "
        f"날씨/기온: {config.weather}, {config.temperature_c}°C"
    )

    return ScenarioResult(
        home_win=home_win,
        draw=draw,
        away_win=away_win,
        home_xg=home_xg,
        away_xg=away_xg,
        sample_home_goals=sample_home,
        sample_away_goals=sample_away,
        confidence=confidence,
        key_factors=key_factors,
    )


def build_scenario_chat_prompt(config: ScenarioConfig, result: ScenarioResult, question: str) -> str:
    return f"""
당신은 축구 해설자/분석가입니다. 사용자는 '가정 시나리오'를 설정했고, 당신은 그 시나리오에서 무엇이 일어날 가능성이 높은지 설명합니다.

규칙:
- 모델/알고리즘/학습데이터/지표(정확도, 손실 등) 언급 금지
- 특정 과거 경기 인용 금지(사용자가 과거 경기/선수 기록을 명시적으로 요청하지 않는 한)
- 단정 대신 '가능성/흐름' 중심, 원인-결과(왜냐하면/그래서/이로 인해)로 설명
- 길이는 5~8문장, 한국어, 축구 해설 톤

[현재 시나리오]
- 홈: {config.home_team}
- 원정: {config.away_team}
- 중요도: {config.importance}
- 전술: 공격 성향 {config.offensive_tendency:+.2f}, 수비 라인 {config.defensive_line:+.2f}, 압박 {config.pressing}/100
- 환경: 날씨 {config.weather}, 기온 {config.temperature_c}°C

[시뮬레이션 핵심 결과]
- 승/무/패: 홈승 {result.home_win:.1f}%, 무 {result.draw:.1f}%, 원정승 {result.away_win:.1f}%
- 기대 득점(xG): {config.home_team} {result.home_xg:.2f}, {config.away_team} {result.away_xg:.2f}
- 한 가지 가능한 스코어: {config.home_team} {result.sample_home_goals} : {result.sample_away_goals} {config.away_team}
- 신뢰도(안정성): {result.confidence:.0f}/100

[사용자 질문]
{question}
"""


def render_scenario_dashboard(match_df: pd.DataFrame, league_ratings: pd.DataFrame) -> None:
    st.sidebar.title("⚙️ Match Scenario")

    team_pool = get_team_pool_for_scenario(match_df, league_ratings)
    if not team_pool:
        st.error("팀 목록을 불러오지 못했습니다. 데이터 파일을 확인해주세요.")
        st.stop()

    default_away = team_pool[1] if len(team_pool) > 1 else team_pool[0]

    home_team = st.sidebar.selectbox("Home team", options=team_pool, index=0, key="sc_home_team")
    away_candidates = [t for t in team_pool if t != home_team]
    away_team = st.sidebar.selectbox(
        "Away team",
        options=away_candidates,
        index=away_candidates.index(default_away) if default_away in away_candidates else 0,
        key="sc_away_team",
    )

    importance = st.sidebar.selectbox(
        "Match importance",
        options=["normal", "relegation battle", "title race", "derby"],
        index=0,
        key="sc_importance",
    )

    st.sidebar.markdown("---")
    st.sidebar.subheader("Tactics")
    offensive = st.sidebar.slider("Offensive tendency", -1.0, 1.0, 0.0, 0.05, key="sc_offensive")
    def_line = st.sidebar.slider("Defensive line", -1.0, 1.0, 0.0, 0.05, key="sc_def_line")
    pressing = st.sidebar.slider("Pressing intensity", 0, 100, 50, 1, key="sc_pressing")
    randomness = st.sidebar.slider("Match volatility", 0, 100, 30, 1, key="sc_randomness")

    st.sidebar.markdown("---")
    st.sidebar.subheader("Environment")
    weather = st.sidebar.selectbox("Weather", options=["sunny", "rain", "snow"], index=0, key="sc_weather")
    temperature_c = st.sidebar.slider("Temperature (°C)", -5, 35, 15, 1, key="sc_temp")

    scenario_name = st.sidebar.text_input(
        "Scenario name",
        value=f"{home_team} vs {away_team} ({importance})",
        key="sc_name",
    )

    config = ScenarioConfig(
        home_team=str(home_team),
        away_team=str(away_team),
        importance=str(importance),
        offensive_tendency=float(offensive),
        defensive_line=float(def_line),
        pressing=int(pressing),
        randomness=int(randomness),
        weather=str(weather),
        temperature_c=int(temperature_c),
        name=str(scenario_name).strip() or f"{home_team} vs {away_team}",
    )

    result = simulate_match_from_scenario(config, league_ratings)

    st.markdown("### 🎯 Scenario-based Match Insight")
    st.caption("설정한 조건에서 무엇이 일어날 가능성이 높은지 빠르게 이해하는 서비스입니다.")

    # Top-level main tabs (page-level navigation)
    main_tab, tab1, tab2, tab3, tab4 = st.tabs(
        ["Football Insight AI", "Simulation Summary", "Scenario Comparison", "Team Snapshot", "Ask AI"]
    )

    with main_tab:
        st.subheader("Football Insight AI")
        st.caption("메인 화면에서 확률/대표 스코어/신뢰도를 한 번에 확인합니다.")

        # === Core outputs ===
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Home Win (%)", f"{result.home_win:.1f}")
        with col2:
            st.metric("Draw (%)", f"{result.draw:.1f}")
        with col3:
            st.metric("Away Win (%)", f"{result.away_win:.1f}")

        prob_fig = px.bar(
            pd.DataFrame(
                {
                    "Outcome": ["Home Win", "Draw", "Away Win"],
                    "Probability": [result.home_win, result.draw, result.away_win],
                }
            ),
            x="Outcome",
            y="Probability",
            text="Probability",
            range_y=[0, 100],
        )
        prob_fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        prob_fig.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), yaxis_title="%")
        st.plotly_chart(prob_fig, use_container_width=True)

        score_cols = st.columns(2)
        with score_cols[0]:
            st.metric(
                "Expected scoreline (one possible outcome)",
                f"{result.sample_home_goals} : {result.sample_away_goals}",
            )
            st.caption("표시는 대표 1개 샘플 결과입니다.")
        with score_cols[1]:
            st.metric("Simulation confidence", f"{result.confidence:.0f}%")
            st.caption("신뢰도가 높을수록 시뮬레이션 결과가 더 안정적으로 수렴합니다.")

    with tab1:
        st.subheader("Simulation Summary")
        summary_df = pd.DataFrame(
            [
                {
                    "Scenario": config.name,
                    "Home Win %": round(result.home_win, 1),
                    "Draw %": round(result.draw, 1),
                    "Away Win %": round(result.away_win, 1),
                    "Home xG": round(result.home_xg, 2),
                    "Away xG": round(result.away_xg, 2),
                    "Key factors": result.key_factors,
                }
            ]
        )
        st.dataframe(summary_df, use_container_width=True, hide_index=True)

    with tab2:
        st.subheader("Scenario Comparison")
        st.session_state.setdefault("saved_scenarios", [])

        save_cols = st.columns([1, 2])
        with save_cols[0]:
            if st.button("Save current scenario", use_container_width=True, key="btn_save_scenario"):
                st.session_state["saved_scenarios"].append(
                    {
                        "Scenario": config.name,
                        "Home": config.home_team,
                        "Away": config.away_team,
                        "Importance": config.importance,
                        "Home Win %": round(result.home_win, 1),
                        "Draw %": round(result.draw, 1),
                        "Away Win %": round(result.away_win, 1),
                        "Home xG": round(result.home_xg, 2),
                        "Away xG": round(result.away_xg, 2),
                        "Confidence": round(result.confidence, 0),
                        "Factors": result.key_factors,
                    }
                )
        with save_cols[1]:
            if st.button("Clear saved scenarios", use_container_width=True, key="btn_clear_scenarios"):
                st.session_state["saved_scenarios"] = []

        saved_df = pd.DataFrame(st.session_state["saved_scenarios"])
        if saved_df.empty:
            st.info("저장된 시나리오가 없습니다. 왼쪽 버튼으로 현재 시나리오를 저장해 보세요.")
        else:
            st.dataframe(saved_df, use_container_width=True, hide_index=True, height=260)
            names = saved_df["Scenario"].astype(str).tolist()
            selected = st.multiselect("Compare", options=names, default=names)
            cmp_df = saved_df[saved_df["Scenario"].isin(selected)].copy() if selected else saved_df.copy()
            if not cmp_df.empty:
                melted = cmp_df.melt(
                    id_vars=["Scenario"],
                    value_vars=["Home Win %", "Draw %", "Away Win %"],
                    var_name="Outcome",
                    value_name="Probability",
                )
                fig = px.bar(melted, x="Scenario", y="Probability", color="Outcome", barmode="group", range_y=[0, 100])
                fig.update_layout(height=360, margin=dict(l=10, r=10, t=30, b=10))
                st.plotly_chart(fig, use_container_width=True)

    with tab3:
        st.subheader("Team Snapshot")
        st.caption("가벼운 성향/지표만 제공합니다. 긴 과거 경기 목록은 표시하지 않습니다.")

        league_avg_gf = (
            float(league_ratings["avg_goals_for"].mean())
            if not league_ratings.empty and "avg_goals_for" in league_ratings.columns
            else 1.2
        )
        league_avg_ga = (
            float(league_ratings["avg_goals_against"].mean())
            if not league_ratings.empty and "avg_goals_against" in league_ratings.columns
            else 1.2
        )

        def _render_team_card(team: str, avg_gf: float, avg_ga: float) -> None:
            row = get_team_stats_row(league_ratings, team)
            if row is None:
                st.info("팀 지표를 찾지 못했습니다.")
                return
            a = float(row.get("avg_goals_for", 0.0))
            d = float(row.get("avg_goals_against", 0.0))
            ppg = float(row.get("ppg", 0.0))
            st.markdown(f"#### {team}")
            m1, m2, m3 = st.columns(3)
            m1.metric("Attack (GF/game)", f"{a:.2f}")
            m2.metric("Defense (GA/game)", f"{d:.2f}")
            m3.metric("PPG", f"{ppg:.2f}")
            tendency = "공격 성향" if a >= avg_gf else "수비 안정" if d <= avg_ga else "균형"
            st.caption(f"요약: {tendency} 쪽으로 기운 팀입니다.")

        tcols = st.columns(2)
        with tcols[0]:
            _render_team_card(config.home_team, league_avg_gf, league_avg_ga)
        with tcols[1]:
            _render_team_card(config.away_team, league_avg_gf, league_avg_ga)

    with tab4:
        st.subheader("Ask AI")
        st.caption("현재 시나리오를 기준으로 해설자가 설명합니다.")
        st.session_state.setdefault("scenario_chat", [])

        for msg in st.session_state["scenario_chat"]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        user_q = st.chat_input("예: 왜 홈 승 확률이 높아? 압박을 낮추면?", key="scenario_chat_input")
        if user_q:
            st.session_state["scenario_chat"].append({"role": "user", "content": user_q})
            with st.chat_message("assistant"):
                with st.spinner("AI가 시나리오를 해설 중입니다..."):
                    prompt = build_scenario_chat_prompt(config, result, user_q)
                    answer = call_llm(prompt)
                st.markdown(answer)
                st.session_state["scenario_chat"].append({"role": "assistant", "content": answer})


def main() -> None:
    st.set_page_config(
        page_title="Football Insight AI - K리그 생성형 인사이트",
        page_icon="⚽",
        layout="wide",
    )

    font_css = get_embedded_noto_sans_kr_css()

    # Light-touch styling for metric cards to echo modern dashboard feel
    st.markdown(
        "<style>\n"
        + (font_css + "\n" if font_css else "")
        + """
        html, body, [data-testid="stAppViewContainer"], [data-testid="stHeader"], [data-testid="stSidebar"] {
            font-family: 'Noto Sans KR', 'Malgun Gothic', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
        }
        .kpi-card {padding: 12px 14px; border-radius: 12px; background: linear-gradient(135deg, #0f172a 0%, #111827 60%); border: 1px solid rgba(255,255,255,0.06); box-shadow: 0 10px 30px rgba(0,0,0,0.25);}
        .kpi-label {font-size: 13px; color: #cbd5e1; letter-spacing: 0.2px; margin-bottom: 4px;}
        .kpi-value {font-size: 26px; color: #e5e7eb; font-weight: 700;}
        .kpi-delta {font-size: 13px; color: #93c5fd;}
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        ### ⚽ Football Insight AI
        **사용자가 시나리오(전술/환경/중요도)를 설정하면, 무엇이 일어날 가능성이 높은지 바로 보여주는 서비스 (MVP)**
        """,
        unsafe_allow_html=False,
    )

    match_df = load_match_info()
    raw_df = load_raw_data()
    league_ratings = compute_league_team_ratings(match_df)

    # 시나리오 기반 서비스 UI (요청 스펙)
    # 필요 시 APP_MODE=legacy 로 기존 분석 UI를 켤 수 있음
    app_mode = os.getenv("APP_MODE", "scenario").strip().lower()
    if app_mode != "legacy":
        render_scenario_dashboard(match_df, league_ratings)
        return

    # === 상단 컨트롤: 홈/원정 팀 조합 선택 → 해당 경기 선택 ===
    match_df_sorted = match_df.sort_values("game_date", ascending=False).copy()

    st.markdown("### 🔎 분석 대상 경기")

    team_pool = sorted(
        pd.unique(
            pd.concat(
                [
                    match_df_sorted["home_team_name_ko"].astype(str),
                    match_df_sorted["away_team_name_ko"].astype(str),
                ]
            )
        ).tolist()
    )
    if not team_pool:
        st.error("팀 목록을 불러오지 못했습니다. match_info.csv를 확인해주세요.")
        st.stop()

    default_home = str(match_df_sorted.iloc[0]["home_team_name_ko"]) if not match_df_sorted.empty else team_pool[0]
    default_away = str(match_df_sorted.iloc[0]["away_team_name_ko"]) if not match_df_sorted.empty else team_pool[1] if len(team_pool) > 1 else team_pool[0]

    select_cols = st.columns([1, 1, 2])
    with select_cols[0]:
        selected_home_team = st.selectbox(
            "홈팀 선택",
            options=team_pool,
            index=team_pool.index(default_home) if default_home in team_pool else 0,
            key="analysis_home_team",
        )
    with select_cols[1]:
        away_candidates = [t for t in team_pool if t != selected_home_team]
        if not away_candidates:
            st.error("원정팀 후보가 없습니다.")
            st.stop()
        selected_away_team = st.selectbox(
            "원정팀 선택",
            options=away_candidates,
            index=away_candidates.index(default_away) if default_away in away_candidates else 0,
            key="analysis_away_team",
        )

    feedback = st.session_state.pop("analysis_feedback", None)
    if feedback:
        level, message = feedback
        if level == "success":
            st.success(message)
        else:
            st.info(message)

    candidate_matches = match_df_sorted[
        (match_df_sorted["home_team_name_ko"].astype(str) == str(selected_home_team))
        & (match_df_sorted["away_team_name_ko"].astype(str) == str(selected_away_team))
    ].copy()

    if candidate_matches.empty:
        reverse_matches = match_df_sorted[
            (match_df_sorted["home_team_name_ko"].astype(str) == str(selected_away_team))
            & (match_df_sorted["away_team_name_ko"].astype(str) == str(selected_home_team))
        ].copy()

        h2h_any = match_df_sorted[
            (
                (match_df_sorted["home_team_name_ko"].astype(str) == str(selected_home_team))
                & (match_df_sorted["away_team_name_ko"].astype(str) == str(selected_away_team))
            )
            | (
                (match_df_sorted["home_team_name_ko"].astype(str) == str(selected_away_team))
                & (match_df_sorted["away_team_name_ko"].astype(str) == str(selected_home_team))
            )
        ].copy()

        with select_cols[2]:
            st.warning("선택한 홈/원정 조합의 경기 기록이 없습니다.")

            if not reverse_matches.empty:
                rec = reverse_matches.iloc[0]
                rec_label = format_game_label(rec)
                st.caption("이 조합은 홈/원정이 반대로만 존재합니다.")
                st.caption(f"스왑 시 선택될 경기: {rec_label}")
                st.button(
                    "🔄 홈/원정 자동 스왑",
                    use_container_width=True,
                    key="btn_swap_analysis",
                    on_click=apply_analysis_selection,
                    args=(
                        str(rec["home_team_name_ko"]),
                        str(rec["away_team_name_ko"]),
                        str(rec_label),
                    ),
                )
            else:
                st.caption("홈/원정 스왑으로도 해당 경기 기록이 없습니다.")

            if not h2h_any.empty:
                rec2 = h2h_any.iloc[0]
                rec2_label = format_game_label(rec2)
                st.caption(f"가장 최근 맞대결: {rec2_label}")
                st.button(
                    "⭐ 가장 최근 맞대결 추천 적용",
                    use_container_width=True,
                    key="btn_recommend_h2h",
                    on_click=apply_analysis_selection,
                    args=(
                        str(rec2["home_team_name_ko"]),
                        str(rec2["away_team_name_ko"]),
                        str(rec2_label),
                    ),
                )
            else:
                st.caption("두 팀의 맞대결 기록이 없습니다.")
        st.stop()

    candidate_matches["label"] = candidate_matches.apply(format_game_label, axis=1)
    game_label_to_id = {row["label"]: str(row["game_id"]) for _, row in candidate_matches.iterrows()}

    with select_cols[2]:
        selected_label = st.selectbox(
            "경기 선택",
            options=list(game_label_to_id.keys()),
            index=0,
            key="analysis_game_label",
        )
        st.caption(f"선택된 경기 미리보기: {selected_label}")
    selected_game_id = game_label_to_id.get(selected_label)

    match_row, match_raw = get_match_and_raw(match_df, raw_df, selected_game_id)

    if match_row is None:
        st.error("선택한 경기 데이터를 찾을 수 없습니다.")
        st.stop()

    assert match_row is not None

    ctx = get_match_context(match_row)

    teams_in_match = sorted(match_row[["home_team_name_ko", "away_team_name_ko"]].unique().tolist())

    # 기본 ?�계 미리 계산 (분석 기�? 경기)
    base_team_stats = compute_team_stats(match_raw)
    base_player_stats = compute_player_stats(match_raw, teams_in_match)

    st.info(
        f"{ctx.home_team} vs {ctx.away_team} | {ctx.date} @ {ctx.venue} (스코어 {ctx.home_score}:{ctx.away_score})",
        icon="ℹ️",
    )

    # KPI cards inspired by modern dashboard patterns (fast scan, comparative deltas)
    if not base_team_stats.empty:
        home_base = base_team_stats[base_team_stats["team"] == ctx.home_team].iloc[0]
        away_base = base_team_stats[base_team_stats["team"] == ctx.away_team].iloc[0]

        pass_gap = float(home_base.get("pass_accuracy", 0) - away_base.get("pass_accuracy", 0))
        shots_gap = int(home_base.get("shots", 0) - away_base.get("shots", 0))
        goals_gap = int(home_base.get("goals", 0) - away_base.get("goals", 0))

        kpi_cols = st.columns(3)
        with kpi_cols[0]:
            with st.container(border=True):
                st.markdown("<div class='kpi-label'>패스 성공률</div>", unsafe_allow_html=True)
                st.markdown(
                    f"<div class='kpi-value'>{home_base.get('pass_accuracy', 0):.1f}%</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f"<div class='kpi-delta'>{pass_gap:+.1f}pp vs {ctx.away_team}</div>",
                    unsafe_allow_html=True,
                )
        with kpi_cols[1]:
            with st.container(border=True):
                st.markdown("<div class='kpi-label'>슈팅 수</div>", unsafe_allow_html=True)
                st.markdown(
                    f"<div class='kpi-value'>{int(home_base.get('shots', 0))}</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f"<div class='kpi-delta'>{shots_gap:+d} vs {ctx.away_team}</div>",
                    unsafe_allow_html=True,
                )
        with kpi_cols[2]:
            with st.container(border=True):
                st.markdown("<div class='kpi-label'>득점</div>", unsafe_allow_html=True)
                st.markdown(
                    f"<div class='kpi-value'>{int(home_base.get('goals', 0))}</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f"<div class='kpi-delta'>{goals_gap:+d} vs {ctx.away_team}</div>",
                    unsafe_allow_html=True,
                )

    st.markdown("#### 📜 과거 경기 성적 (최근 10경기)")
    past_cols = ["game_date", "home_team_name_ko", "away_team_name_ko", "home_score", "away_score", "venue"]
    st.dataframe(
        match_df_sorted[past_cols].head(10).rename(
            columns={
                "game_date": "날짜",
                "home_team_name_ko": "홈팀",
                "away_team_name_ko": "원정팀",
                "home_score": "홈 득점",
                "away_score": "원정 득점",
                "venue": "경기장",
            }
        ),
        use_container_width=True,
    )

    # ?�션 ?�태 초기�??�정 (?��??�이???�용)
    if "style" not in st.session_state:
        st.session_state["style"] = "균형"
    if "line_height" not in st.session_state:
        st.session_state["line_height"] = "중간"
    if "pressing" not in st.session_state:
        st.session_state["pressing"] = 50
    if "randomness" not in st.session_state:
        st.session_state["randomness"] = 30
    if "weather_note" not in st.session_state:
        st.session_state["weather_note"] = "맑음, 15°C"

    team_options = sorted(league_ratings["team"].unique().tolist()) if not league_ratings.empty else []

    # === 메인 탭 ===
    preview_tab, tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "🏟️ Matchday Preview",
            "🧠 AI 경기 요약",
            "👤 선수 분석",
            "📈 경기 흐름 & 히트맵",
            "💬 AI 자유 질의",
            "🎲 매치 예측 & 시뮬레이션",
        ]
    )

    # Preview Tab: ?� ?�택 기반 ?�리�?
    with preview_tab:
        st.subheader("🏟️ 축구 경기 예상 대시보드")
        if league_ratings.empty:
            st.info("match_info.csv를 불러올 수 없어 프리뷰를 생성할 수 없습니다.")
        else:
            home_default_idx = team_options.index(ctx.home_team) if ctx.home_team in team_options else 0
            home_sim_team = str(
                st.selectbox(
                    "홈 팀 (시뮬레이션)",
                    options=team_options,
                    index=home_default_idx if team_options else 0,
                    key="preview_home_team",
                )
            ) if team_options else ""

            away_candidates = [t for t in team_options if t != home_sim_team]
            away_sim_team = str(
                st.selectbox(
                    "원정 팀 (시뮬레이션)",
                    options=away_candidates,
                    index=0 if away_candidates else None,
                    key="preview_away_team",
                )
            ) if away_candidates else ""

            ctrl_top = st.columns([1, 1, 1])
            with ctrl_top[0]:
                if st.button("🔀 전술 랜덤", use_container_width=True):
                    st.session_state["style"] = random.choice(["수비적", "균형", "공격적"])
                    st.session_state["line_height"] = random.choice(["낮게", "중간", "높게"])
                    st.session_state["pressing"] = random.randint(20, 90)
                    st.session_state["randomness"] = random.randint(10, 80)
            with ctrl_top[1]:
                form_window = st.slider("최근 폼 경기 수", min_value=3, max_value=10, value=5, step=1)
            with ctrl_top[2]:
                st.text_input(
                    "경기장 날씨/기온",
                    key="weather_note",
                    help="실시간 업데이트 버튼을 누르면 자동으로 갱신됩니다.",
                )
                fetch_location = ctx.venue or home_sim_team or away_sim_team or "서울"
                st.button(
                    "🌦️ 실시간 업데이트",
                    use_container_width=True,
                    key="btn_live_weather",
                    on_click=update_weather_note,
                    args=(str(fetch_location),),
                )

                feedback = st.session_state.pop("weather_feedback", None)
                if feedback:
                    level, message = feedback
                    if level == "success":
                        st.success(message)
                    elif level == "warning":
                        st.warning(message)
                weather_note = st.session_state["weather_note"]

            ctrl_bottom = st.columns([1, 1, 1, 1])
            style = ctrl_bottom[0].selectbox(
                "공격 성향",
                options=["수비적", "균형", "공격적"],
                index=["수비적", "균형", "공격적"].index(st.session_state["style"]),
                key="style",
            )
            line_height = ctrl_bottom[1].selectbox(
                "수비 라인",
                options=["낮게", "중간", "높게"],
                index=["낮게", "중간", "높게"].index(st.session_state["line_height"]),
                key="line_height",
            )
            pressing = ctrl_bottom[2].slider(
                "압박 강도", 0, 100, st.session_state["pressing"], key="pressing"
            )
            randomness = ctrl_bottom[3].slider(
                "랜덤성", 0, 100, st.session_state["randomness"], key="randomness"
            )

            importance = st.selectbox(
                "경기 중요도",
                options=["타이틀 경쟁", "순위 다툼", "중위권", "강등권/생존"],
                index=1,
            )

            preview_button = st.button("⚡ AI 프리뷰 생성", use_container_width=True)

            if not home_sim_team or not away_sim_team:
                st.info("홈/원정 팀을 모두 선택해 주세요.")
                home_recent = away_recent = pd.DataFrame()
                home_split = away_split = {
                    "home": {"gf": 0.0, "ga": 0.0, "ppg": 0.0},
                    "away": {"gf": 0.0, "ga": 0.0, "ppg": 0.0},
                }
                h2h_df = pd.DataFrame()
                player_cards = pd.DataFrame()
            else:
                home_recent = get_team_recent_form(match_df, home_sim_team, last_n=form_window)
                away_recent = get_team_recent_form(match_df, away_sim_team, last_n=form_window)
                home_split = get_home_away_split(match_df, home_sim_team)
                away_split = get_home_away_split(match_df, away_sim_team)
                h2h_df = get_head_to_head(match_df, home_sim_team, away_sim_team, last_n=6)
                player_cards = build_player_skill_cards(raw_df, home_sim_team, away_sim_team, top_n=6)

            # ???�웨???�보?� 경기???�보�???번에 ?�인?????�는 카드
            weather_desc, temp_desc = (
                [p.strip() for p in weather_note.split(",", 1)] + [""]
            )[:2]
            info_cards = st.columns([1, 1, 1])
            with info_cards[0]:
                st.markdown("#### 홈팀 정보")
                st.markdown(f"**{home_sim_team or '홈팀 선택'}**")
                st.caption(
                    f"평균 득점 {home_split['home']['gf']:.2f} / 평균 실점 {home_split['home']['ga']:.2f} (홈 기준)"
                )
                if not home_recent.empty:
                    st.markdown(render_form_badges(home_recent), unsafe_allow_html=True)
                else:
                    st.info("최근 폼 데이터가 없습니다.")
            with info_cards[1]:
                st.markdown("#### 원정팀 정보")
                st.markdown(f"**{away_sim_team or '원정팀 선택'}**")
                st.caption(
                    f"평균 득점 {away_split['away']['gf']:.2f} / 평균 실점 {away_split['away']['ga']:.2f} (원정 기준)"
                )
                if not away_recent.empty:
                    st.markdown(render_form_badges(away_recent), unsafe_allow_html=True)
                else:
                    st.info("최근 폼 데이터가 없습니다.")
            with info_cards[2]:
                st.markdown("#### 경기장 정보")
                st.markdown(
                    f"""
                    - 장소: {ctx.venue}
                    - 날짜: {ctx.date}
                    - 날씨: {weather_desc}
                    - 기온: {temp_desc or '정보 없음'}
                    """
                )

            # 리그 기반 기�? ?�점/?�률 계산 (기존 로직 ?�사??
            home_row_preview = league_ratings[league_ratings["team"] == home_sim_team]
            away_row_preview = league_ratings[league_ratings["team"] == away_sim_team]
            if home_row_preview.empty or away_row_preview.empty:
                st.error("선택한 팀의 리그 통계가 없습니다.")
            else:
                home_stats_preview = home_row_preview.iloc[0]
                away_stats_preview = away_row_preview.iloc[0]

                league_avg_gf = float(league_ratings["avg_goals_for"].mean())
                league_avg_ga = float(league_ratings["avg_goals_against"].mean())

                home_att_strength = home_stats_preview["avg_goals_for"] / max(0.1, league_avg_gf)
                home_def_strength = league_avg_ga / max(0.1, home_stats_preview["avg_goals_against"])
                away_att_strength = away_stats_preview["avg_goals_for"] / max(0.1, league_avg_gf)
                away_def_strength = league_avg_ga / max(0.1, away_stats_preview["avg_goals_against"])

                style_factor = {"수비적": -0.2, "균형": 0.0, "공격적": 0.3}[style]
                line_factor = {"낮게": -0.15, "중간": 0.0, "높게": 0.2}[line_height]
                pressing_norm = pressing / 100.0
                randomness_norm = randomness / 100.0

                home_expected = (
                    1.05 * home_att_strength * league_avg_gf * 0.6
                    + 0.95 * (2 - away_def_strength) * league_avg_gf * 0.4
                    + 0.2
                    + style_factor * (1.0 + 0.4 * pressing_norm)
                    + line_factor * 0.4
                )
                away_expected = (
                    0.95 * away_att_strength * league_avg_gf * 0.6
                    + 1.05 * (2 - home_def_strength) * league_avg_gf * 0.4
                    + 0.05
                    + style_factor * 0.15
                    - line_factor * 0.25
                )

                home_expected = float(max(0.2, home_expected))
                away_expected = float(max(0.1, away_expected))

                num_sims_preview = 400
                home_lams_p = np.clip(
                    np.random.normal(home_expected, home_expected * 0.25 * randomness_norm, size=num_sims_preview),
                    0.05,
                    None,
                )
                away_lams_p = np.clip(
                    np.random.normal(away_expected, away_expected * 0.25 * randomness_norm, size=num_sims_preview),
                    0.05,
                    None,
                )
                home_goals_p = np.random.poisson(home_lams_p)
                away_goals_p = np.random.poisson(away_lams_p)

                win_probs_preview = {
                    "home": float((home_goals_p > away_goals_p).mean() * 100),
                    "draw": float((home_goals_p == away_goals_p).mean() * 100),
                    "away": 0.0,
                }
                win_probs_preview["away"] = float(100 - win_probs_preview["home"] - win_probs_preview["draw"])

                sampled_home = int(np.round(np.mean(home_goals_p)))
                sampled_away = int(np.round(np.mean(away_goals_p)))

                conf_score = compute_confidence_score(home_recent, away_recent, len(h2h_df), randomness)

                top_row = st.columns([2, 1, 1])
                with top_row[0]:
                    st.markdown("#### 예측 스코어")
                    st.metric("샘플 예측", f"{home_sim_team} {sampled_home} : {sampled_away} {away_sim_team}")
                    prob_df = pd.DataFrame(
                        {
                            "결과": ["홈 승", "무", "원정 승"],
                            "확률": [win_probs_preview["home"], win_probs_preview["draw"], win_probs_preview["away"]],
                        }
                    )
                    prob_fig = px.bar(prob_df, x="결과", y="확률", color="결과", range_y=[0, 100], text_auto=True)
                    prob_fig.update_traces(texttemplate="%{y:.1f}")
                    prob_fig.update_layout(height=280, showlegend=False)
                    st.plotly_chart(prob_fig, use_container_width=True)
                with top_row[1]:
                    st.markdown("#### AI 예측 신뢰도")
                    gauge = make_confidence_gauge(conf_score)
                    st.plotly_chart(gauge, use_container_width=True)
                with top_row[2]:
                    st.markdown("#### 입력 변수")
                    st.write(f"- 공격 성향: `{style}`")
                    st.write(f"- 수비 라인: `{line_height}`")
                    st.write(f"- 압박 강도: `{pressing}/100`")
                    st.write(f"- 랜덤성: `{randomness}/100`")
                    st.write(f"- 중요도: `{importance}`")

                st.markdown("---")
                col_form = st.columns(2)
                with col_form[0]:
                    st.markdown(f"**{home_sim_team} 최근 {form_window}경기**")
                    st.markdown(render_form_badges(home_recent), unsafe_allow_html=True)
                    st.caption(
                        f"홈 경기 평균 득점 {home_split['home']['gf']:.2f}, 실점 {home_split['home']['ga']:.2f} / 원정 {home_split['away']['gf']:.2f}, {home_split['away']['ga']:.2f}"
                    )
                with col_form[1]:
                    st.markdown(f"**{away_sim_team} 최근 {form_window}경기**")
                    st.markdown(render_form_badges(away_recent), unsafe_allow_html=True)
                    st.caption(
                        f"홈 경기 평균 득점 {away_split['home']['gf']:.2f}, 실점 {away_split['home']['ga']:.2f} / 원정 {away_split['away']['gf']:.2f}, {away_split['away']['ga']:.2f}"
                    )

                col_extra = st.columns([1, 1])
                with col_extra[0]:
                    st.markdown("#### 맞대결 전적 (최근 6경기)")
                    if h2h_df.empty:
                        st.info("두 팀의 맞대결 데이터가 없습니다.")
                    else:
                        st.dataframe(h2h_df[["label", "result"]], use_container_width=True, hide_index=True)
                with col_extra[1]:
                    st.markdown("#### 선수 카드 (FIFA 느낌)")
                    if player_cards.empty:
                        st.info("선수 이벤트 데이터가 부족합니다.")
                    else:
                        st.dataframe(player_cards, use_container_width=True, hide_index=True)

                if preview_button:
                    with st.spinner("AI가 프리뷰를 생성 중입니다..."):
                        preview_prompt = build_match_preview_prompt(
                            home_sim_team,
                            away_sim_team,
                            (home_expected, away_expected),
                            win_probs_preview,
                            home_recent,
                            away_recent,
                            home_split,
                            away_split,
                            weather_note,
                            importance,
                            player_cards,
                        )
                        preview_text = call_llm(preview_prompt)
                    st.markdown("#### 🧠 AI 프리뷰")
                    st.markdown(preview_text)
                else:
                    st.caption("[예상 생성]을 눌러 AI 프리뷰/확률을 업데이트하세요.")

    # Tab 1: 경기 요약
    with tab1:
        st.subheader("🧠 AI 경기 요약")

        st.markdown(
            f"""
            **{ctx.home_team} {ctx.home_score} : {ctx.away_score} {ctx.away_team}**

            - 경기 날짜: `{ctx.date}`
            - 경기장: `{ctx.venue}`
            """,
            unsafe_allow_html=False,
        )

        st.markdown("#### 📊 기본 통계")
        if base_team_stats.empty:
            st.info("팀 통계를 계산하기에는 데이터가 충분하지 않습니다.")
        else:
            st.dataframe(base_team_stats, use_container_width=True)

        if st.button("🧠 AI 경기 요약 생성", use_container_width=True, key="btn_summary"):
            if get_openai_client() is None:
                st.warning("OPENAI_API_KEY가 설정되어 있지 않아 AI 요약을 생성할 수 없습니다.")
            else:
                with st.spinner("AI가 경기 요약을 생성 중입니다..."):
                    prompt = build_game_summary_prompt(ctx, base_team_stats)
                    summary = call_llm(prompt)
                st.markdown("#### 🧠 AI 생성 경기 요약")
                st.markdown(summary)

    # Tab 2: 선수 분석
    with tab2:
        st.subheader("🧑‍💼 선수 개인 분석 리포트")

        if base_player_stats.empty:
            st.info("선수 통계를 계산하기에는 데이터가 충분하지 않습니다.")
        else:
            st.markdown("#### 상위 퍼포먼스 선수 Top 10 (필터 적용)")
            st.dataframe(base_player_stats.head(10), use_container_width=True)

            # 선수 선택
            players = base_player_stats["player_name_ko"].unique().tolist()
            if players:
                selected_player = st.selectbox("선수 선택", options=players)
                selected_row = match_raw[match_raw["player_name_ko"] == selected_player].iloc[0]

                st.markdown(
                    f"""
                    **?�수 ?�보**

                    - ?�름: `{selected_player}`
                    - ?�: `{selected_row['team_name_ko']}`
                    - 포지션: `{selected_row.get('position_name') or selected_row.get('main_position')}`
                    """,
                    unsafe_allow_html=False,
                )

                if st.button("🧠 AI 선수 리포트 생성", use_container_width=True, key="btn_player"):
                    if get_openai_client() is None:
                        st.warning("OPENAI_API_KEY가 설정되어 있지 않아 AI 리포트를 생성할 수 없습니다.")
                    else:
                        with st.spinner("AI가 선수 리포트를 생성 중입니다..."):
                            prompt = build_player_report_prompt(ctx, selected_row, base_player_stats)
                            report = call_llm(prompt)
                        st.markdown("#### 🧠 AI 생성 선수 분석 리포트")
                        st.markdown(report)

    # Tab 3: 경기 흐름 & 히트맵
    with tab3:
        st.subheader("🗺️ 경기 흐름 & 히트맵")

        period = st.radio(
            "표시 구간",
            options=["전체", "전반(1피리어드)", "후반(2피리어드)"],
            horizontal=True,
        )
        period_id = None
        if period == "전반(1피리어드)":
            period_id = 1
        elif period == "후반(2피리어드)":
            period_id = 2

        heat_df = compute_heatmap_data(match_raw, period=period_id)
        if heat_df.empty:
            st.info("히트맵을 그릴 이벤트 데이터가 없습니다.")
        else:
            st.markdown("#### 터치 위치 히트맵 (start_x, start_y 기반)")
            fig = px.density_heatmap(
                heat_df,
                x="start_x",
                y="start_y",
                z=None,
                nbinsx=20,
                nbinsy=20,
                facet_col="team_name_ko" if len(teams_in_match) == 2 else None,
                color_continuous_scale="Viridis",
            )
            fig.update_layout(
                yaxis_autorange="reversed",
                height=500,
            )
            st.plotly_chart(fig, use_container_width=True)

        if st.button("🧠 AI 전술 인사이트 생성", use_container_width=True, key="btn_flow"):
            if not heat_df.empty:
                left_side = (heat_df["start_x"] < 33).mean()
                center = ((heat_df["start_x"] >= 33) & (heat_df["start_x"] <= 66)).mean()
                right_side = (heat_df["start_x"] > 66).mean()
                heat_txt = (
                    f"- 왼쪽 측면 비중: {left_side:.2f}\n"
                    f"- 중앙 지점 비중: {center:.2f}\n"
                    f"- 오른쪽 측면 비중: {right_side:.2f}\n"
                )
            else:
                heat_txt = "터치 이벤트가 거의 없습니다."

            if get_openai_client() is None:
                st.warning("OPENAI_API_KEY가 설정되어 있지 않아 AI 인사이트를 생성할 수 없습니다.")
            else:
                with st.spinner("AI가 경기 흐름/전술 인사이트를 생성 중입니다..."):
                    prompt = build_flow_analysis_prompt(ctx, heat_txt, base_team_stats)
                    flow_text = call_llm(prompt)

                st.markdown("#### 🧠 AI 생성 경기 흐름 & 전술 인사이트")
                st.markdown(flow_text)

    # Tab 4: ?�유 질의
    with tab4:
        st.subheader("🧠 AI 자유 질의 (Natural Language Q&A)")

        question = st.text_area(
            "경기에서 궁금한 내용을 질문해보세요",
            value="이 경기에서 가장 영향력이 컸던 선수는 누구야?",
            height=100,
        )

        if st.button("🧠 AI 답변 생성", use_container_width=True, key="btn_chat"):
            if not question.strip():
                st.warning("질문을 입력해주세요.")
            elif get_openai_client() is None:
                st.warning("OPENAI_API_KEY가 설정되어 있지 않아 AI 답변을 생성할 수 없습니다.")
            else:
                with st.spinner("AI가 데이터를 기반으로 답변을 생성 중입니다..."):
                    prompt = build_chat_prompt(ctx, question, base_team_stats, base_player_stats)
                    answer = call_llm(prompt)
                st.markdown("#### 🧠 AI 답변")
                st.markdown(answer)

    # Tab 5: 매치 예측 & 시뮬레이션
    with tab5:
        st.subheader("🧪 매치 예측 & 시뮬레이션")

        if league_ratings.empty:
            st.info("리그 순위/지표 데이터를 불러오지 못했습니다. match_info.csv를 확인해주세요.")
        else:
            home_default_idx = team_options.index(ctx.home_team) if ctx.home_team in team_options else 0
            home_sim_team = (
                st.selectbox(
                    "홈 팀 (시뮬레이션)",
                    options=team_options,
                    index=home_default_idx if team_options else 0,
                    key="sim_home_team",
                )
                if team_options
                else ""
            )

            away_candidates = [t for t in team_options if t != home_sim_team]
            away_sim_team = (
                st.selectbox(
                    "원정 팀 (시뮬레이션)",
                    options=away_candidates,
                    index=0 if away_candidates else None,
                    key="sim_away_team",
                )
                if away_candidates
                else ""
            )

            ctrl_row = st.columns([1, 1, 1, 1])
            with ctrl_row[0]:
                if st.button("🎲 전술 랜덤", use_container_width=True, key="sim_random"):
                    st.session_state["style_sim"] = random.choice(["수비적", "균형", "공격적"])
                    st.session_state["line_height_sim"] = random.choice(["낮게", "중간", "높게"])
                    st.session_state["pressing_sim"] = random.randint(20, 90)
                    st.session_state["randomness_sim"] = random.randint(10, 80)

            # 시뮬레이션 탭은 preview 탭과 상태를 분리 (위젯 key 충돌/수정 에러 방지)
            st.session_state.setdefault("style_sim", st.session_state.get("style", "균형"))
            st.session_state.setdefault("line_height_sim", st.session_state.get("line_height", "중간"))
            st.session_state.setdefault("pressing_sim", int(st.session_state.get("pressing", 50)))
            st.session_state.setdefault("randomness_sim", int(st.session_state.get("randomness", 30)))

            style = ctrl_row[1].selectbox(
                "공격 성향",
                options=["수비적", "균형", "공격적"],
                index=["수비적", "균형", "공격적"].index(str(st.session_state["style_sim"])),
                key="style_sim",
            )

            line_height = ctrl_row[2].selectbox(
                "수비 라인",
                options=["낮게", "중간", "높게"],
                index=["낮게", "중간", "높게"].index(str(st.session_state["line_height_sim"])),
                key="line_height_sim",
            )

            pressing = ctrl_row[3].slider(
                "압박 강도",
                0,
                100,
                int(st.session_state["pressing_sim"]),
                key="pressing_sim",
            )

            randomness = st.slider(
                "랜덤성",
                0,
                100,
                int(st.session_state["randomness_sim"]),
                key="randomness_sim",
            )

            if not home_sim_team or not away_sim_team:
                st.info("홈/원정 팀을 모두 선택해주세요.")
                st.stop()

            st.markdown("#### 리그 기반 지표")
            rating_view = league_ratings[
                [
                    "team",
                    "matches",
                    "wins",
                    "draws",
                    "losses",
                    "goals_for",
                    "goals_against",
                    "goal_diff",
                    "points",
                    "ppg",
                ]
            ].rename(
                columns={
                    "team": "팀",
                    "matches": "경기",
                    "wins": "승",
                    "draws": "무",
                    "losses": "패",
                    "goals_for": "득점",
                    "goals_against": "실점",
                    "goal_diff": "득실차",
                    "points": "승점",
                    "ppg": "경기당 승점",
                }
            )
            st.dataframe(rating_view, use_container_width=True, height=350)

            home_row = league_ratings[league_ratings["team"] == home_sim_team]
            away_row = league_ratings[league_ratings["team"] == away_sim_team]

            if home_row.empty or away_row.empty:
                st.error("선택한 팀의 리그 통계가 존재하지 않습니다.")
            else:
                home_stats = home_row.iloc[0]
                away_stats = away_row.iloc[0]

                league_avg_gf = float(league_ratings["avg_goals_for"].mean())
                league_avg_ga = float(league_ratings["avg_goals_against"].mean())

                base_home_att = float(home_stats["avg_goals_for"])
                base_home_def = float(home_stats["avg_goals_against"])
                base_away_att = float(away_stats["avg_goals_for"])
                base_away_def = float(away_stats["avg_goals_against"])

                # 공격/수비 강도 지표(리그 평균 대비)
                home_att_strength = base_home_att / max(0.1, league_avg_gf)
                home_def_strength = league_avg_ga / max(0.1, base_home_def)
                away_att_strength = base_away_att / max(0.1, league_avg_gf)
                away_def_strength = league_avg_ga / max(0.1, base_away_def)

                # 공격 성향, 수비 라인, 압박/랜덤성 반영 (휴리스틱)
                style_factor = {"수비적": -0.2, "균형": 0.0, "공격적": 0.3}[style]
                line_factor = {"낮게": -0.15, "중간": 0.0, "높게": 0.2}[line_height]

                pressing_norm = pressing / 100.0
                randomness_norm = randomness / 100.0

                # ???�드밴티지 & ?� 강도 반영 기�? ?�점
                home_expected_goals = (
                    1.05 * home_att_strength * league_avg_gf * 0.6
                    + 0.95 * (2 - away_def_strength) * league_avg_gf * 0.4
                    + 0.2  # 기본 ???�점
                    + style_factor * (1.0 + 0.4 * pressing_norm)
                    + line_factor * 0.4
                )
                away_expected_goals = (
                    0.95 * away_att_strength * league_avg_gf * 0.6
                    + 1.05 * (2 - home_def_strength) * league_avg_gf * 0.4
                    + 0.05  # ?�정 기본 ?�점
                    + style_factor * 0.15
                    - line_factor * 0.25
                )

                home_expected_goals = float(max(0.2, home_expected_goals))
                away_expected_goals = float(max(0.1, away_expected_goals))

                # Poisson 기반 몬테카�?�??��??�이??(?�수 경기 가??
                num_sims = 500
                # ?�덤?�에 ?�라 ?�다???�이�?부??
                home_lams = np.clip(
                    np.random.normal(home_expected_goals, home_expected_goals * 0.3 * randomness_norm, size=num_sims),
                    0.05,
                    None,
                )
                away_lams = np.clip(
                    np.random.normal(away_expected_goals, away_expected_goals * 0.3 * randomness_norm, size=num_sims),
                    0.05,
                    None,
                )
                home_goals_sim = np.random.poisson(home_lams)
                away_goals_sim = np.random.poisson(away_lams)

                home_win_prob = float((home_goals_sim > away_goals_sim).mean() * 100)
                draw_prob = float((home_goals_sim == away_goals_sim).mean() * 100)
                away_win_prob = float(100.0 - home_win_prob - draw_prob)

                # ?�???�코?�는 ?��??�이??분포??최빈�??�는 ?�균 근처 ?�택
                sampled_home_goals = int(np.round(np.mean(home_goals_sim)))
                sampled_away_goals = int(np.round(np.mean(away_goals_sim)))

                # ?��? ?�률 ?�셔?�리
                win_probs = {
                    "home": home_win_prob,
                    "draw": draw_prob,
                    "away": away_win_prob,
                }

                col_a, col_b = st.columns(2)
                with col_a:
                    st.markdown("#### 시나리오 설정")
                    st.write(f"- 홈 팀: **{home_sim_team}**")
                    st.write(f"- 원정 팀: **{away_sim_team}**")
                    st.write(f"- 공격 성향: `{style}`")
                    st.write(f"- 수비 라인: `{line_height}`")
                    st.write(f"- 압박 강도: `{pressing}/100`")
                    st.write(f"- 랜덤성: `{randomness}/100`")

                with col_b:
                    st.markdown("#### 시뮬레이션 결과")
                    st.metric(
                        label="예측 스코어(샘플 1개)",
                        value=f"{home_sim_team} {sampled_home_goals} : {sampled_away_goals} {away_sim_team}",
                    )
                    st.write(
                        f"- {home_sim_team} 승리 확률: **{win_probs['home']:.1f}%**\n"
                        f"- 무승부 확률: **{win_probs['draw']:.1f}%**\n"
                        f"- {away_sim_team} 승리 확률: **{win_probs['away']:.1f}%**"
                    )

                if st.button("🧠 AI 매치 설명 생성", use_container_width=True, key="sim_tip"):
                    client = get_openai_client()
                    if client is None:
                        st.warning("OPENAI_API_KEY가 설정되어 있지 않아 AI 설명을 생성할 수 없습니다.")
                    else:
                        with st.spinner("AI가 매치 예측/전술 인사이트를 생성 중입니다..."):
                            prompt = build_simulation_prompt(
                                home_sim_team,
                                away_sim_team,
                                home_stats,
                                away_stats,
                                {
                                    "style": style,
                                    "line_height": line_height,
                                    "pressing": str(pressing),
                                    "randomness": str(randomness),
                                },
                                (home_expected_goals, away_expected_goals),
                                (sampled_home_goals, sampled_away_goals),
                                win_probs,
                            )
                            sim_text = call_llm(prompt)
                        st.markdown("#### 📝 AI 매치 예측 & 베팅/전술 팁")
                        st.markdown(sim_text)


if __name__ == "__main__":
    main()
