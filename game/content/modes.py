"""게임 모드 (컨셉)

엔진은 '누군가 도착하면 게임 끝'만 안다 (g.winner = 도착한 사람).
모드는 게임이 끝난 뒤 g.log와 최종 상태로 '진짜 승자'를 다시 계산한다.
그래서 core를 안 고치고도 승리 조건을 바꿀 수 있다.

쓰는 법 (main.py나 UI에서)
    mode = MODES["casino"]
    game = Game.new(seed, players, mode.board_id, "basic_d6", start_coins=mode.start_coins)
    ... 게임 진행 ...
    if game.winner is not None:
        result = mode.score(game)
        print(result.summary)        # 결과 한 줄
        result.winners               # 이긴 pid 목록 (팀전이면 여러 명)
        result.scores                # pid → 점수

| id | 이름 | 승리 조건 | 인원 |
| classic | 기본 | 먼저 도착 | 2~4 |
| casino | 카지노 | 누군가 도착한 순간 캐시 1등 | 2~4 |
| territory | 땅따먹기 | 2대2(또는 1대1), 칠한 칸이 많은 팀 | 2, 4 |
| collector | 수집가 | 서로 다른 칸 종류를 가장 많이 밟은 사람 | 2~4 |
| bounty | 현상금 사냥 | 상대가 있는 칸에 가장 많이 멈춘 사람 | 2~4 |
동점이면 도착한 사람(또는 그 팀)이 이긴다.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from game.content.common import paint_map

if TYPE_CHECKING:
    from game.core.game import Game


@dataclass
class ModeResult:
    winners: list[str]
    """이긴 pid 목록"""
    scores: dict[str, int]
    """pid → 점수"""
    summary: str
    """결과 한 줄 설명"""


@dataclass
class Mode:
    id: str
    name: str
    desc: str
    board_id: str
    score: Callable[[Game], ModeResult]
    start_coins: int = 300
    player_counts: tuple[int, ...] = (2, 3, 4)
    recommended_dice: list[str] = field(default_factory=list[str])
    """이 모드와 잘 맞는 주사위 (상점 진열 순서 등에 참고)"""


def _best(g: Game, scores: dict[str, int]) -> list[str]:
    """최고 점수 pid. 동점이면 도착한 사람 우선, 그래도 안 갈리면 턴 순서"""
    top = max(scores.values())
    tied = [p.pid for p in g.players if scores[p.pid] == top]
    if g.winner in tied:
        return [g.winner]
    return tied[:1]


def _nick(g: Game, pid: str) -> str:
    return next(p.nickname for p in g.players if p.pid == pid)


# ── 점수 계산 ──


def score_race(g: Game) -> ModeResult:
    scores = {p.pid: p.pos for p in g.players}
    winners = [g.winner] if g.winner else _best(g, scores)
    return ModeResult(winners, scores, f"{_nick(g, winners[0])} 도착! 승리")


def score_casino(g: Game) -> ModeResult:
    scores = {p.pid: p.coins for p in g.players}
    winners = _best(g, scores)
    return ModeResult(winners, scores, f"캐시 {scores[winners[0]]}로 {_nick(g, winners[0])} 승리")


def score_territory(g: Game) -> ModeResult:
    painted = paint_map(g)
    team_tiles = [0, 0]
    for team in painted.values():
        team_tiles[team] += 1
    scores = {p.pid: team_tiles[i % 2] for i, p in enumerate(g.players)}
    if team_tiles[0] != team_tiles[1]:
        win_team = 0 if team_tiles[0] > team_tiles[1] else 1
    else:
        arriver = next(i for i, p in enumerate(g.players) if p.pid == g.winner)
        win_team = arriver % 2
    winners = [p.pid for i, p in enumerate(g.players) if i % 2 == win_team]
    name = "파랑" if win_team == 0 else "빨강"
    return ModeResult(
        winners, scores, f"파랑 {team_tiles[0]}칸 : 빨강 {team_tiles[1]}칸, {name} 팀 승리"
    )


def score_collector(g: Game) -> ModeResult:
    seen: dict[str, set[str]] = {p.pid: set() for p in g.players}
    for e in g.log:
        if e.kind == "landed" and e.pid is not None:
            kind = g.board.tiles[int(e.data["tile"])].kind
            if kind != "core:normal":
                seen[e.pid].add(kind)
    scores = {pid: len(kinds) for pid, kinds in seen.items()}
    winners = _best(g, scores)
    return ModeResult(
        winners, scores, f"{_nick(g, winners[0])} 칸 {scores[winners[0]]}종 수집, 승리"
    )


def score_bounty(g: Game) -> ModeResult:
    pos = {p.pid: 0 for p in g.players}
    scores = {p.pid: 0 for p in g.players}
    for e in g.log:
        if e.pid is None:
            continue
        if e.kind == "moved":
            pos[e.pid] = int(e.data["end"])
        elif e.kind == "landed":
            tile = int(e.data["tile"])
            scores[e.pid] += sum(1 for pid, at in pos.items() if pid != e.pid and at == tile)
    winners = _best(g, scores)
    return ModeResult(
        winners, scores, f"현상금 {scores[winners[0]]}건으로 {_nick(g, winners[0])} 승리"
    )


MODES: dict[str, Mode] = {
    "classic": Mode(
        id="classic",
        name="기본",
        desc="전진, 후퇴, 자리 바꾸기가 난무하는 레이스. 먼저 도착하면 승리",
        board_id="wdc_classic",
        score=score_race,
        start_coins=300,
        recommended_dice=["rigged_d6", "switch_d6", "leap_d6", "aegis_d6", "echo_d6"],
    ),
    "casino": Mode(
        id="casino",
        name="카지노",
        desc="누군가 도착하는 순간 캐시가 가장 많은 사람이 승리. 먼저 도착하는 건 게임을 끝내는 권리",
        board_id="casino_royale",
        score=score_casino,
        start_coins=1000,
        recommended_dice=["high_roller_d6", "rigged_d6", "aegis_d6", "demon_malzek"],
    ),
    "territory": Mode(
        id="territory",
        name="땅따먹기",
        desc="파랑(1·3번) 대 빨강(2·4번). 멈춘 칸이 팀 색으로 칠해지고, 누군가 도착하면 많이 칠한 팀 승리",
        board_id="territory",
        score=score_territory,
        start_coins=300,
        player_counts=(2, 4),
        recommended_dice=["brush_d6", "twin_d6", "leap_d6", "shackle_d6"],
    ),
    "collector": Mode(
        id="collector",
        name="수집가",
        desc="거의 모든 칸이 한 개씩 있는 박물관. 서로 다른 칸을 가장 많이 밟은 사람이 승리",
        board_id="museum",
        score=score_collector,
        start_coins=300,
        recommended_dice=["mirror_d6", "echo_d6", "rigged_d6", "twin_d6"],
    ),
    "bounty": Mode(
        id="bounty",
        name="현상금 사냥",
        desc="상대가 서 있는 칸에 멈추면 현상금 1건. 누군가 도착하면 현상금이 가장 많은 사람 승리",
        board_id="hunting_ground",
        score=score_bounty,
        start_coins=300,
        recommended_dice=["hunter_d6", "duel_d6", "shackle_d6", "switch_d6"],
    ),
}
