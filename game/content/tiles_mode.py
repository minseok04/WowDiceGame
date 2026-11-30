"""칸 종류 (4): 모드 전용 칸 (땅따먹기, 현상금 사냥)

땅따먹기: 칸에 멈추면 자동으로 우리 팀 색이 칠해진다 (landed 로그로 계산, common.paint_map).
  여기 있는 칸은 추가로 paint / erase 로그를 남겨서 색을 바꾼다.
현상금 사냥: 상대가 있는 칸에 멈추면 현상금 1점 (content/modes.py에서 계산).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from game.content.common import give, others, paint_map, status_value, team_of
from game.core.effect import TileKind

if TYPE_CHECKING:
    from game.core.game import Game
    from game.core.state import Player


def _paint(g: Game, p: Player, tiles: range) -> None:
    for t in tiles:
        if 0 < t < g.board.goal:
            g.add_log("paint", p, tile=t)


class PaintBomb(TileKind):
    """물감 폭탄: 앞뒤 2칸까지 (5칸) 우리 팀 색으로"""

    id = "wdc:paint_bomb"

    def on_land(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id)
        _paint(g, player, range(player.pos - 2, player.pos + 3))


class PaintRoad(TileKind):
    """물감 길: 앞으로 4칸을 미리 우리 팀 색으로"""

    id = "wdc:paint_road"

    def on_land(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id)
        _paint(g, player, range(player.pos + 1, player.pos + 5))


class Bleach(TileKind):
    """표백제: 앞뒤 3칸 안의 상대 팀 색을 지운다"""

    id = "wdc:paint_bleach"

    def on_land(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id)
        painted = paint_map(g)
        mine = team_of(g, player)
        for t in range(player.pos - 3, player.pos + 4):
            if t in painted and painted[t] != mine:
                g.add_log("erase", player, tile=t)


class TeamRally(TileKind):
    """집결: 나보다 앞에 있는 같은 팀 플레이어 칸으로 순간이동"""

    id = "wdc:team_rally"

    def on_land(self, g: Game, player: Player) -> None:
        mates = [q for q in others(g, player) if team_of(g, q) == team_of(g, player)]
        ahead = [q for q in mates if q.pos > player.pos]
        g.add_log("event", player, event=self.id)
        if ahead:
            g.move(player, max(q.pos for q in ahead) - player.pos, is_teleport=True)


class Chase(TileKind):
    """추격: 바로 앞에 있는 상대 칸으로 순간이동 (현상금 획득 기회)"""

    id = "wdc:hunt_chase"

    def on_land(self, g: Game, player: Player) -> None:
        ahead = [q.pos for q in others(g, player) if q.pos > player.pos]
        g.add_log("event", player, event=self.id)
        if ahead:
            g.move(player, min(ahead) - player.pos, is_teleport=True)


class Tracker(TileKind):
    """추적 단서: 6칸 안쪽 앞에 상대가 있으면 다음 굴림이 정확히 그 거리가 된다"""

    id = "wdc:hunt_tracker"

    def on_land(self, g: Game, player: Player) -> None:
        gaps = [q.pos - player.pos for q in others(g, player) if 1 <= q.pos - player.pos <= 6]
        g.add_log("event", player, event=self.id)
        if gaps and status_value(player, "forced") == 0:
            give(g, player, "forced", min(gaps))
