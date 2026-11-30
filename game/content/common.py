"""content 공용 도구: 플레이어 찾기, 캐시 이동, 상태이상(Status), 뒤집을 수 있는 칸

core를 건드리지 않고 '뒤로 이동', '다음 턴 이동 불가', '원하는 대상 고르기' 같은 걸 하려고 만든 장치

■ 상태이상 (Status)
모든 주사위(content/dice.py의 _die로 만든 것)에는 숨은 효과 Status가 하나씩 붙어 있다.
칸이나 다른 효과는 give() / afflict()로 Status.state 값을 올리고, Status가 다음 굴림 때 처리한다.
  debt      후퇴 빚. 다음 굴림에서 그만큼 깎인다 (엔진에 뒤로 가기가 없어서 쓰는 방식.
            도착까지 남은 거리로 보면 실제로 후퇴한 것과 똑같음)
  freeze    다음 n번 굴림이 0칸 (이동 불가)
  plus / plus_turns   plus_turns번의 굴림 동안 +plus (음수면 -)
  double / half       다음 굴림 2배 / 절반(올림)
  adv / disadv        다음 굴림을 한 번 더 굴려 높은 값 / 낮은 값
  reverse   다음 굴림만큼 '뒤로' (= 그만큼 debt가 되고 0칸 이동)
  shield    다음에 받는 불리한 효과(afflict) 1회 무효화
  forced    다음 굴림 값을 이 값으로 고정 (0 = 없음)
  tok_*     선택권 토큰. 액티브 버튼으로 대상을 골라 쓴다 (Status.targets 참고)
주의: 주사위를 바꾸면(구매, 망각 등) Status도 새 주사위 것으로 바뀌어 상태이상이 초기화된다.

■ 로그 (UI용)
  status   data: key, value(바뀐 뒤 값)        상태이상 값이 바뀜
  shielded data: key                          방패가 불리한 효과를 막음
  roll_mod data: before, after                Status가 굴림을 바꿈
  duel     data: other, mine, theirs, winner  주사위 대결
  paint    data: tile                         땅따먹기에서 그 플레이어 팀 색으로 칠함
  erase    data: tile                         색 지움
  pot      data: amount                       카지노 잭팟 상금에 넣음(+) / 가져감(-)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from game.core.effect import Effect, TileKind
from game.core.state import Phase

if TYPE_CHECKING:
    from game.core.game import Game
    from game.core.state import Player


# ── 플레이어 ──


def others(g: Game, owner: Player) -> list[Player]:
    """owner를 뺀 나머지 플레이어 (턴 순서대로)"""
    return [p for p in g.players if p.pid != owner.pid]


def find_player(g: Game, pid: str | int | None) -> Player:
    for p in g.players:
        if p.pid == pid:
            return p
    raise ValueError(f"없는 플레이어: {pid!r}")


def team_of(g: Game, p: Player) -> int:
    """땅따먹기 팀. 턴 순서 기준 0번째·2번째 = 0팀(파랑), 1번째·3번째 = 1팀(빨강)"""
    return g.players.index(p) % 2


def is_god_die(die_id: str) -> bool:
    return die_id.startswith("god_")


def is_demon_die(die_id: str) -> bool:
    return die_id.startswith("demon_")


def roll_die(g: Game, p: Player) -> int:
    """p의 주사위를 한 번 더 굴린 눈 (면 효과 없이 숫자만)"""
    return g.rng.choice(p.die.sides).value


def roll6(g: Game) -> int:
    return g.rng.randbelow(6) + 1


# ── 캐시 ──


def transfer(g: Game, src: Player, dst: Player, amount: int) -> int:
    """src → dst로 캐시를 옮긴다. src가 가진 만큼만 옮겨지고, 실제로 옮긴 양을 반환"""
    n = min(src.coins, amount)
    if n > 0:
        g.add_coins(src, -n)
        g.add_coins(dst, n)
    return n


def lose_coins(g: Game, p: Player, amount: int) -> bool:
    """불리한 캐시 손실. 방패가 있으면 막힌다. 실제로 잃었으면 True"""
    if amount <= 0 or p.coins == 0:
        return False
    if _use_shield(g, p, "coins"):
        return False
    g.add_coins(p, -amount)
    return True


def pot_total(g: Game) -> int:
    """카지노 잭팟 상금 (pot 로그 합계)"""
    return sum(int(e.data["amount"]) for e in g.log if e.kind == "pot")


# ── 상태이상 ──


class Status(Effect):
    """숨은 상태이상 관리자. 모든 주사위에 하나씩 붙는다. 직접 만들 일 없음 (_die가 붙여줌)"""

    id = "wdc:status"
    name = "선택권"
    desc = "칸에서 얻은 선택권을 쓴다"

    # 굴림 처리 ──

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        if g.winner is not None:
            return 0
        s = self.state
        before = value
        if s.get("forced", 0):
            value = s["forced"]
            s["forced"] = 0
        if s.get("adv", 0) or s.get("disadv", 0):
            other = roll_die(g, owner)
            if s.get("adv", 0):
                s["adv"] -= 1
                value = max(value, other)
            else:
                s["disadv"] -= 1
                value = min(value, other)
        if s.get("double", 0):
            s["double"] -= 1
            value *= 2
        if s.get("half", 0):
            s["half"] -= 1
            value = (value + 1) // 2
        if s.get("plus_turns", 0):
            s["plus_turns"] -= 1
            value = max(0, value + s.get("plus", 0))
        if s.get("freeze", 0):
            s["freeze"] -= 1
            value = 0
        if s.get("reverse", 0):
            s["reverse"] -= 1
            s["debt"] = s.get("debt", 0) + value
            value = 0
        if s.get("debt", 0) and value > 0:
            pay = min(s["debt"], value)
            s["debt"] -= pay
            value -= pay
        if value != before:
            g.add_log("roll_mod", owner, before=before, after=value)
        return value

    # 선택권 토큰 ──
    # target 문자열 형식: "pick:4", "swap:p2", "relocate:p2:-3", "push:p2", "bind:p2", "duel:p2"

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        s = self.state
        out: list[str | int | None] = []
        rivals = others(g, owner)
        if s.get("tok_pick", 0) and g.phase == Phase.ROLL and not s.get("forced", 0):
            out += [f"pick:{v}" for v in range(1, 7)]
        if s.get("tok_swap", 0):
            out += [f"swap:{p.pid}" for p in rivals if p.pos != owner.pos]
        if s.get("tok_relocate", 0):
            out += [f"relocate:{p.pid}:{d}" for p in rivals for d in (-5, -3, 3, 5)]
        if s.get("tok_push", 0):
            out += [f"push:{p.pid}" for p in rivals]
        if s.get("tok_bind", 0):
            out += [f"bind:{p.pid}" for p in rivals]
        if s.get("tok_duel", 0):
            out += [f"duel:{p.pid}" for p in rivals]
        return out

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        parts = str(target).split(":")
        kind = parts[0]
        self.state[f"tok_{kind}"] -= 1
        if kind == "pick":
            self.state["forced"] = int(parts[1])
            return
        victim = find_player(g, parts[1])
        if kind == "swap":
            swap_positions(g, owner, victim)
        elif kind == "relocate":
            relocate(g, victim, int(parts[2]))
        elif kind == "push":
            afflict(g, victim, "debt", 3)
        elif kind == "bind":
            afflict(g, victim, "freeze", 1)
        elif kind == "duel":
            duel(g, owner, victim)


def status_of(p: Player) -> Status | None:
    for e in p.die.effects:
        if isinstance(e, Status):
            return e
    return None


def status_value(p: Player, key: str) -> int:
    st = status_of(p)
    return st.state.get(key, 0) if st is not None else 0


def give(g: Game, p: Player, key: str, n: int = 1) -> bool:
    """유리한(또는 중립) 상태 부여. 방패 무시"""
    st = status_of(p)
    if st is None or n == 0:
        return False
    st.state[key] = st.state.get(key, 0) + n
    g.add_log("status", p, key=key, value=st.state[key])
    return True


def _use_shield(g: Game, p: Player, key: str) -> bool:
    st = status_of(p)
    if st is not None and st.state.get("shield", 0) > 0:
        st.state["shield"] -= 1
        g.add_log("shielded", p, key=key)
        return True
    return False


def afflict(g: Game, p: Player, key: str, n: int = 1) -> bool:
    """불리한 상태 부여. 방패가 있으면 막힌다. 실제로 걸렸으면 True"""
    if n <= 0 or _use_shield(g, p, key):
        return False
    return give(g, p, key, n)


def set_plus(g: Game, p: Player, amount: int, turns: int) -> None:
    """turns번의 굴림 동안 +amount (음수면 불리한 효과라 방패에 막힘)"""
    st = status_of(p)
    if st is None or (amount < 0 and _use_shield(g, p, "plus")):
        return
    st.state["plus"] = amount
    st.state["plus_turns"] = turns
    g.add_log("status", p, key="plus", value=amount)


# ── 이동 ──


def swap_positions(g: Game, a: Player, b: Player) -> None:
    """a와 b의 자리를 바꾼다.
    앞으로 가는 쪽은 순간이동, 뒤로 가는 쪽은 그 거리만큼 후퇴 빚(debt)."""
    if a.pos == b.pos:
        return
    front, back = (a, b) if a.pos > b.pos else (b, a)
    gap = front.pos - back.pos
    g.add_log("swap", a, other=b.pid, gap=gap)
    afflict(g, front, "debt", gap)
    g.move(back, gap, is_teleport=True)


def relocate(g: Game, p: Player, steps: int) -> None:
    """p를 steps칸 옮긴다. 앞(+)은 순간이동, 뒤(-)는 후퇴 빚"""
    if steps > 0:
        g.move(p, steps, is_teleport=True)
    elif steps < 0:
        afflict(g, p, "debt", -steps)


def duel(g: Game, a: Player, b: Player) -> None:
    """주사위 대결. 각자 1~6을 굴려 높은 쪽이 3칸 전진. 비기면 아무 일 없음"""
    ra, rb = roll6(g), roll6(g)
    winner = a if ra > rb else b if rb > ra else None
    g.add_log("duel", a, other=b.pid, mine=ra, theirs=rb, winner=winner.pid if winner else "")
    if winner is not None:
        g.move(winner, 3)


# ── 땅따먹기 ──


def paint_map(g: Game) -> dict[int, int]:
    """칸 번호 → 칠한 팀(0/1). landed/paint/erase 로그를 순서대로 따라가서 계산.
    출발 칸(0)과 도착 칸은 칠하지 않는다."""
    team = {p.pid: i % 2 for i, p in enumerate(g.players)}
    painted: dict[int, int] = {}
    for e in g.log:
        if e.kind in ("landed", "paint", "erase") and e.pid is not None:
            tile = int(e.data["tile"])
            if not 0 < tile < g.board.goal:
                continue
            if e.kind == "erase":
                painted.pop(tile, None)
            else:
                painted[tile] = team[e.pid]
    return painted


# ── 뒤집을 수 있는 칸 ──


class ReversibleTile(TileKind):
    """'반대로 시전'할 수 있는 칸. 거울의 주사위가 on_land_reversed를 부른다.
    예: 3칸 전진 ↔ 3칸 후퇴, 캐시 +300 ↔ 캐시 -300"""

    def on_land_reversed(self, g: Game, player: Player) -> None:
        """기본은 아무 일도 없음"""
