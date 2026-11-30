"""칸 종류 (2): 행동 칸. 이동·상태이상·선택권

모든 칸은 멈추면 add_log("event", event=칸 id)를 남기고,
거울의 주사위로 '반대로' 시전되면 reversed=1이 붙는다.

엔진에 뒤로 가기가 없어서 '후퇴'는 후퇴 빚(debt)으로 처리한다 (content/common.py 참고).
'원하는 ~'은 선택권 토큰을 주고, 플레이어가 액티브 버튼으로 대상을 고르게 한다.
  선택권은 바로(이번 턴 ACTION 단계에서) 써도 되고 아껴뒀다 나중에 써도 된다.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from game.content.common import (
    ReversibleTile,
    afflict,
    duel,
    give,
    others,
    roll_die,
    set_plus,
    status_value,
    swap_positions,
)

if TYPE_CHECKING:
    from game.core.game import Game
    from game.core.state import Player


class _Act(ReversibleTile):
    """행동 칸 공통: 로그 남기고 act / act_reversed 호출"""

    def on_land(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id)
        self.act(g, player)

    def on_land_reversed(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id, reversed=1)
        self.act_reversed(g, player)

    def act(self, g: Game, p: Player) -> None:
        pass

    def act_reversed(self, g: Game, p: Player) -> None:
        pass


# ── 이동 ──


class _Forward(_Act):
    steps: ClassVar[int] = 0

    def act(self, g: Game, p: Player) -> None:
        g.move(p, self.steps)

    def act_reversed(self, g: Game, p: Player) -> None:
        afflict(g, p, "debt", self.steps)


class _Back(_Act):
    steps: ClassVar[int] = 0

    def act(self, g: Game, p: Player) -> None:
        afflict(g, p, "debt", self.steps)

    def act_reversed(self, g: Game, p: Player) -> None:
        g.move(p, self.steps)


class Forward3(_Forward):
    """3칸 전진 (반대: 3칸 후퇴)"""

    id = "wdc:act_forward3"
    steps = 3


class Forward5(_Forward):
    """5칸 앞으로 (반대: 5칸 후퇴)"""

    id = "wdc:act_forward5"
    steps = 5


class Back3(_Back):
    """3칸 후퇴 (반대: 3칸 전진)"""

    id = "wdc:act_back3"
    steps = 3


class Back5(_Back):
    """5칸 뒤로 (반대: 5칸 전진)"""

    id = "wdc:act_back5"
    steps = 5


class ExtraRoll(_Act):
    """한 번 더 주사위 굴리기: 바로 내 주사위를 다시 굴려 이동 (반대: 다음 턴 이동 불가)"""

    id = "wdc:act_extra_roll"

    def act(self, g: Game, p: Player) -> None:
        g.move(p, roll_die(g, p))

    def act_reversed(self, g: Game, p: Player) -> None:
        afflict(g, p, "freeze", 1)


class PreviousPosition(_Act):
    """이전 자신의 위치로: 방금 이동한 만큼 후퇴 (반대: 방금 이동한 만큼 한 번 더 전진)"""

    id = "wdc:act_previous"

    def _last_distance(self, g: Game, p: Player) -> int:
        for e in reversed(g.log):
            if e.kind == "moved" and e.pid == p.pid:
                return int(e.data["end"]) - int(e.data["start"])
        return 0

    def act(self, g: Game, p: Player) -> None:
        afflict(g, p, "debt", self._last_distance(g, p))

    def act_reversed(self, g: Game, p: Player) -> None:
        g.move(p, self._last_distance(g, p), is_teleport=True)


class BackToStart(_Act):
    """시작점으로: 지금 위치만큼 후퇴 (반대: 5칸 순간이동)"""

    id = "wdc:act_start"

    def act(self, g: Game, p: Player) -> None:
        afflict(g, p, "debt", p.pos)

    def act_reversed(self, g: Game, p: Player) -> None:
        g.move(p, 5, is_teleport=True)


def _all_forward(g: Game, p: Player) -> None:
    for q in [p, *others(g, p)]:  # 멈춘 사람부터
        if g.winner is not None:
            return
        g.move(q, 2)


def _all_back(g: Game) -> None:
    for q in g.players:
        afflict(g, q, "debt", 2)


class AllForward2(_Act):
    """모든 플레이어 2칸 전진 (멈춘 사람부터) (반대: 모두 2칸 후퇴)"""

    id = "wdc:act_all_forward"

    def act(self, g: Game, p: Player) -> None:
        _all_forward(g, p)

    def act_reversed(self, g: Game, p: Player) -> None:
        _all_back(g)


class AllBack2(_Act):
    """모든 플레이어 2칸 후퇴 (반대: 모두 2칸 전진)"""

    id = "wdc:act_all_back"

    def act(self, g: Game, p: Player) -> None:
        _all_back(g)

    def act_reversed(self, g: Game, p: Player) -> None:
        _all_forward(g, p)


# ── 위치 교환 ──


def _swap_with_leader(g: Game, p: Player) -> None:
    ahead = [q for q in others(g, p) if q.pos > p.pos]
    if ahead:
        swap_positions(g, p, max(ahead, key=lambda q: q.pos))


def _swap_with_last(g: Game, p: Player) -> None:
    behind = [q for q in others(g, p) if q.pos < p.pos]
    if behind:
        swap_positions(g, p, min(behind, key=lambda q: q.pos))


class SwapLeader(_Act):
    """가장 앞선 플레이어와 위치 교환 (반대: 가장 뒤의 플레이어와)"""

    id = "wdc:act_swap_leader"

    def act(self, g: Game, p: Player) -> None:
        _swap_with_leader(g, p)

    def act_reversed(self, g: Game, p: Player) -> None:
        _swap_with_last(g, p)


class SwapLast(_Act):
    """가장 뒤에 있는 플레이어와 위치 교환 (반대: 가장 앞선 플레이어와)"""

    id = "wdc:act_swap_last"

    def act(self, g: Game, p: Player) -> None:
        _swap_with_last(g, p)

    def act_reversed(self, g: Game, p: Player) -> None:
        _swap_with_leader(g, p)


# ── 굴림 조작 (다음 굴림에 적용) ──


class Double(_Act):
    """다음 주사위 결과 2배 (반대: 절반)"""

    id = "wdc:act_double"

    def act(self, g: Game, p: Player) -> None:
        give(g, p, "double")

    def act_reversed(self, g: Game, p: Player) -> None:
        afflict(g, p, "half")


class Half(_Act):
    """다음 주사위 결과 절반, 올림 (반대: 2배)"""

    id = "wdc:act_half"

    def act(self, g: Game, p: Player) -> None:
        afflict(g, p, "half")

    def act_reversed(self, g: Game, p: Player) -> None:
        give(g, p, "double")


class Advantage(_Act):
    """다음 굴림을 다시 굴려 높은 숫자 적용 (반대: 낮은 숫자)"""

    id = "wdc:act_high"

    def act(self, g: Game, p: Player) -> None:
        give(g, p, "adv")

    def act_reversed(self, g: Game, p: Player) -> None:
        afflict(g, p, "disadv")


class Disadvantage(_Act):
    """다음 굴림을 다시 굴려 낮은 숫자 적용 (반대: 높은 숫자)"""

    id = "wdc:act_low"

    def act(self, g: Game, p: Player) -> None:
        afflict(g, p, "disadv")

    def act_reversed(self, g: Game, p: Player) -> None:
        give(g, p, "adv")


class Freeze(_Act):
    """다음 턴 이동 불가 (반대: 한 번 더 굴려 이동)"""

    id = "wdc:act_freeze"

    def act(self, g: Game, p: Player) -> None:
        afflict(g, p, "freeze", 1)

    def act_reversed(self, g: Game, p: Player) -> None:
        g.move(p, roll_die(g, p))


class Nullify(_Act):
    """다음 주사위 결과 무효화 = 0칸 (반대: 다음 굴림 유리하게)"""

    id = "wdc:act_nullify"

    def act(self, g: Game, p: Player) -> None:
        afflict(g, p, "freeze", 1)

    def act_reversed(self, g: Game, p: Player) -> None:
        give(g, p, "adv")


class PlusTwoTurns(_Act):
    """다음 2턴 동안 주사위 결과 +1 (반대: -1)"""

    id = "wdc:act_plus"

    def act(self, g: Game, p: Player) -> None:
        set_plus(g, p, 1, 2)

    def act_reversed(self, g: Game, p: Player) -> None:
        set_plus(g, p, -1, 2)


class ReverseDirection(_Act):
    """다음 턴 주사위 이동 방향 반대 = 나온 만큼 후퇴 (반대: 다음 굴림 2배)"""

    id = "wdc:act_reverse"

    def act(self, g: Game, p: Player) -> None:
        afflict(g, p, "reverse", 1)

    def act_reversed(self, g: Game, p: Player) -> None:
        give(g, p, "double")


class Shield(_Act):
    """다음에 받는 불리한 효과 1회 무효화 (반대: 가진 방패 하나 깨짐)"""

    id = "wdc:act_shield"

    def act(self, g: Game, p: Player) -> None:
        give(g, p, "shield")

    def act_reversed(self, g: Game, p: Player) -> None:
        if status_value(p, "shield") > 0:
            give(g, p, "shield", -1)


# ── 선택권 (원하는 대상/숫자) ──


class PickNumber(_Act):
    """원하는 숫자로 주사위 결과 변경: 다음 굴림 전에 1~6 중 고른다 (반대: 다음 굴림 불리)"""

    id = "wdc:act_pick"

    def act(self, g: Game, p: Player) -> None:
        give(g, p, "tok_pick")

    def act_reversed(self, g: Game, p: Player) -> None:
        afflict(g, p, "disadv")


class SwapChoice(_Act):
    """원하는 플레이어와 위치 교환 (반대: 무작위 상대와 교환)"""

    id = "wdc:act_swap"

    def act(self, g: Game, p: Player) -> None:
        give(g, p, "tok_swap")

    def act_reversed(self, g: Game, p: Player) -> None:
        swap_positions(g, p, g.rng.choice(others(g, p)))


class RelocateChoice(_Act):
    """상대의 말을 원하는 곳으로: 상대 한 명을 골라 -5/-3/+3/+5칸 (반대: 내가 3칸 후퇴)"""

    id = "wdc:act_relocate"

    def act(self, g: Game, p: Player) -> None:
        give(g, p, "tok_relocate")

    def act_reversed(self, g: Game, p: Player) -> None:
        afflict(g, p, "debt", 3)


class PushChoice(_Act):
    """다른 플레이어 한 명 3칸 후퇴 (반대: 내가 3칸 후퇴)"""

    id = "wdc:act_push"

    def act(self, g: Game, p: Player) -> None:
        give(g, p, "tok_push")

    def act_reversed(self, g: Game, p: Player) -> None:
        afflict(g, p, "debt", 3)


class BindChoice(_Act):
    """다른 플레이어 한 명 다음 턴 이동 불가 (반대: 내가 다음 턴 이동 불가)"""

    id = "wdc:act_bind"

    def act(self, g: Game, p: Player) -> None:
        give(g, p, "tok_bind")

    def act_reversed(self, g: Game, p: Player) -> None:
        afflict(g, p, "freeze", 1)


class DuelChoice(_Act):
    """다른 플레이어 한 명과 주사위 대결, 승자는 3칸 전진 (반대: 무작위 상대와 바로 대결)"""

    id = "wdc:act_duel"

    def act(self, g: Game, p: Player) -> None:
        give(g, p, "tok_duel")

    def act_reversed(self, g: Game, p: Player) -> None:
        duel(g, p, g.rng.choice(others(g, p)))
