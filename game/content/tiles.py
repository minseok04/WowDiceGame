"""칸 종류

새 칸을 만들면 core/registry.py의 TILE_KINDS에 등록할 것
캐시 칸은 id를 wdc:cash_* 로 지을 것 (아우렐의 광휘가 이걸로 캐시 칸을 알아봄)
이벤트 칸은 시작할 때 add_log("event", ...)를 남겨서 UI가 연출할 수 있게 한다.
  data: event(칸 id), 그 밖의 값은 칸마다 다름

"다음 차례에 ~", "선택한다", "한 차례 쉰다"는 플레이어 상태 효과(g.add_status)로 처리한다.
  상태 효과는 content/effects.py의 5) 참고. 선택지는 그 턴 안에 버튼으로 고르고,
  안 고르고 턴을 끝내면 기본값을 고른 것으로 친다.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from game.content.effects import (
    RELICS,
    CrossroadsOffer,
    CursedOffer,
    Debt,
    ExtraRoll,
    InvestOffer,
    Relic,
    Rest,
    TemptationOffer,
    is_demon_die,
    is_god_die,
    others,
    transfer,
)
from game.core.effect import TileKind
from game.core.state import Player

if TYPE_CHECKING:
    from game.core.game import Game


def _roll(g: Game, n: int) -> int:
    """1~n 중 하나 (g.rng 사용)"""
    return g.rng.randbelow(n) + 1


def _pick[T](g: Game, items: list[T]) -> T:
    return g.rng.choice(items)


# ── 기본 ──


class NormalTile(TileKind):
    """무효과 타일"""

    id = "core:normal"
    name = "일반 타일"
    desc = "특별한 효과가 없는 기본 칸입니다."
    label = ""
    color = (45, 44, 58)


class CoinTile(TileKind):
    """멈추면 2 CASH를 주는 보너스 코인 타일"""

    id = "core:coin"
    name = "황금 타일 · 코인 획득"
    desc = "이 칸에 멈추면 2 CASH를 획득합니다."
    label = "CASH"
    color = (81, 70, 47)

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, 2)


# ── 캐시 타일 ──


class _FixedCash(TileKind):
    amount: ClassVar[int] = 0

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, self.amount)


class CashNormal(_FixedCash):
    """일반 캐시: +1"""

    id = "wdc:cash_normal"
    name = "일반 캐시"
    desc = "멈추면 1 CASH를 얻습니다."
    label = "+1"
    color = (88, 72, 38)
    amount = 1


class CashBonus(_FixedCash):
    """보너스 캐시: +3"""

    id = "wdc:cash_bonus"
    name = "보너스 캐시"
    desc = "멈추면 3 CASH를 얻습니다."
    label = "+3"
    color = (100, 80, 36)
    amount = 3


class CashJackpot(_FixedCash):
    """대박 캐시: +5"""

    id = "wdc:cash_jackpot"
    name = "대박 캐시"
    desc = "멈추면 5 CASH를 얻습니다."
    label = "+5"
    color = (120, 92, 30)
    amount = 5


class CashBlessing(_FixedCash):
    """신의 축복: +3. 신의 주사위를 가지고 있으면 신이 기뻐해서 +5"""

    id = "wdc:cash_blessing"
    name = "신의 축복"
    desc = "3 CASH를 얻습니다. 신의 주사위를 가지고 있으면 5 CASH."
    label = "축복"
    color = (112, 96, 52)
    amount = 3

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, 5 if is_god_die(player.die.id) else self.amount)


class CashLucky(TileKind):
    """행운의 캐시: 1~5 중 무작위"""

    id = "wdc:cash_lucky"
    name = "행운의 캐시"
    desc = "1~5 CASH 중 무작위로 얻습니다."
    label = "행운"
    color = (96, 84, 40)

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, _roll(g, 5))


class CashTreasure(TileKind):
    """보물상자: 1 / 2 / 3 / 5 / 10 중 무작위. 가끔 빈 상자(0)"""

    id = "wdc:cash_treasure"
    name = "보물상자"
    desc = "0, 1, 2, 3, 5, 10 CASH 중 하나가 들어 있습니다."
    label = "보물"
    color = (104, 78, 40)

    def on_land(self, g: Game, player: Player) -> None:
        amount = _pick(g, [0, 1, 2, 3, 5, 10])
        g.add_log("event", player, event=self.id, amount=amount)
        g.add_coins(player, amount)


class CashInvest(TileKind):
    """투자: 투자할지 직접 고른다. 투자하면 2를 내고 다음 차례에 4를 돌려받는다. 2가 없으면 투자 못 함"""

    id = "wdc:cash_invest"
    name = "투자"
    desc = "투자를 고르면 2 CASH를 내고, 다음 차례가 시작될 때 4 CASH를 돌려받습니다."
    label = "투자"
    color = (76, 86, 52)

    def on_land(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id)
        g.add_status(player, InvestOffer(cost=2, payout=4))


class CashDemonContract(TileKind):
    """악마의 계약: 지금 +5, 다음 차례에 2를 낸다.
    계약할 때나 대가를 낼 때 악마 주사위를 가지고 있으면 대가 면제"""

    id = "wdc:cash_contract"
    name = "악마의 계약"
    desc = "5 CASH를 얻고, 다음 차례에 대가로 2를 냅니다. 악마의 주사위가 있으면 대가 면제."
    label = "계약"
    color = (104, 48, 56)

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, 5)
        if not is_demon_die(player.die.id):
            g.add_status(player, Debt(amount=2, demon_exempt=1))


class EventFateDice(TileKind):
    """운명의 주사위: 한 번 더 굴려서 1~2: -1 / 3~4: +2 / 5~6: +4"""

    id = "wdc:event_fate_dice"
    name = "운명의 주사위"
    desc = "한 번 더 굴려서 1~2면 -1, 3~4면 +2, 5~6이면 +4 CASH."
    label = "운명"
    color = (58, 66, 116)

    def on_land(self, g: Game, player: Player) -> None:
        r = _roll(g, 6)
        g.add_log("event", player, event=self.id, roll=r)
        g.add_coins(player, -1 if r <= 2 else 2 if r <= 4 else 4)


class EventJudgment(TileKind):
    """신의 심판: 위치가 꼴찌(동률 포함)면 약자를 돕는 신이 +3, 아니면 -1"""

    id = "wdc:event_judgment"
    name = "신의 심판"
    desc = "위치가 꼴찌면 +3 CASH, 아니면 -1 CASH."
    label = "심판"
    color = (66, 78, 120)

    def on_land(self, g: Game, player: Player) -> None:
        passed = all(player.pos <= p.pos for p in others(g, player))
        g.add_log("event", player, event=self.id, passed=int(passed))
        g.add_coins(player, 3 if passed else -1)


class EventTemptation(TileKind):
    """악마의 유혹: 계약을 고른다. 수락하면 지금 +5, 다음 차례에 3 지불. 거절하면 없음"""

    id = "wdc:event_temptation"
    name = "악마의 유혹"
    desc = "수락하면 지금 5 CASH, 다음 차례에 3을 냅니다. 거절하면 아무 일도 없습니다."
    label = "유혹"
    color = (110, 44, 60)

    def on_land(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id)
        g.add_status(player, TemptationOffer(gain=5, cost=3))


class EventCrossroads(TileKind):
    """운명의 갈림길: 왼쪽은 +3, 오른쪽은 다음 이동에 주사위 하나 더. 플레이어가 고른다"""

    id = "wdc:event_crossroads"
    name = "운명의 갈림길"
    desc = "왼쪽: 3 CASH / 오른쪽: 다음 이동에 주사위를 하나 더 굴립니다 (능력·면 효과 적용)."
    label = "갈림길"
    color = (60, 84, 110)

    def on_land(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id)
        g.add_status(player, CrossroadsOffer(gain=3))


class EventTimeRift(TileKind):
    """시간의 균열: 반반 확률로 다음 차례에 한 번 더 이동하거나, 한 차례 쉰다"""

    id = "wdc:event_time_rift"
    name = "시간의 균열"
    desc = "반반 확률로 다음 차례에 주사위를 하나 더 굴리거나, 한 차례 쉽니다."
    label = "균열"
    color = (72, 60, 118)

    def on_land(self, g: Game, player: Player) -> None:
        if g.rng.randbelow(2) == 0:
            g.add_log("event", player, event=self.id, result="move")
            g.add_status(player, ExtraRoll())
        else:
            g.add_log("event", player, event=self.id, result="rest")
            g.add_status(player, Rest())


class EventCursedContract(TileKind):
    """저주받은 계약: 2를 내거나(부족하면 가진 만큼), 다음 차례에 이동하지 못한다. 플레이어가 고른다"""

    id = "wdc:event_cursed_contract"
    name = "저주받은 계약"
    desc = "2 CASH를 내거나(부족하면 가진 만큼), 다음 차례에 이동하지 못합니다."
    label = "저주"
    color = (96, 36, 52)

    def on_land(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id)
        g.add_status(player, CursedOffer(cost=2))


class EventLostTreasure(TileKind):
    """잃어버린 보물: 1 / 3 / 5 중 하나"""

    id = "wdc:event_lost_treasure"
    name = "잃어버린 보물"
    desc = "1, 3, 5 CASH 중 하나를 얻습니다."
    label = "보물"
    color = (70, 90, 104)

    def on_land(self, g: Game, player: Player) -> None:
        amount = _pick(g, [1, 3, 5])
        g.add_log("event", player, event=self.id, amount=amount)
        g.add_coins(player, amount)


class EventExchange(TileKind):
    """운명의 교환: 무작위 상대 한 명과 만나 더 부유한 쪽이 2를 내준다"""

    id = "wdc:event_exchange"
    name = "운명의 교환"
    desc = "무작위 상대와 만나 더 부유한 쪽이 2 CASH를 내줍니다."
    label = "교환"
    color = (64, 72, 108)

    def on_land(self, g: Game, player: Player) -> None:
        other = _pick(g, others(g, player))
        g.add_log("event", player, event=self.id, other=other.pid)
        if other.coins > player.coins:
            transfer(g, other, player, 2)
        elif player.coins > other.coins:
            transfer(g, player, other, 2)


class EventRelic(TileKind):
    """신성한 유물: 무작위 달란트 하나를 담은 유물을 얻는다. 원할 때 버튼으로 한 번 쓴다"""

    id = "wdc:event_relic"
    name = "신성한 유물"
    desc = "축복·시간·심판·침식 중 하나가 담긴 유물을 얻습니다. 원할 때 한 번 쓸 수 있습니다."
    label = "유물"
    color = (86, 76, 120)

    def on_land(self, g: Game, player: Player) -> None:
        kind = g.rng.randbelow(len(RELICS))
        g.add_log("event", player, event=self.id, relic=RELICS[kind])
        g.add_status(player, Relic(kind=kind, bless=3, amount=2))


class EventMischief(TileKind):
    """악마의 장난: 무작위 플레이어(본인 포함)의 캐시 2가 다른 무작위 플레이어에게 간다"""

    id = "wdc:event_mischief"
    name = "악마의 장난"
    desc = "무작위 플레이어의 2 CASH가 다른 무작위 플레이어에게 갑니다."
    label = "장난"
    color = (100, 44, 72)

    def on_land(self, g: Game, player: Player) -> None:
        victim = _pick(g, g.players)
        receiver = _pick(g, [p for p in g.players if p.pid != victim.pid])
        g.add_log("event", player, event=self.id, victim=victim.pid, receiver=receiver.pid)
        transfer(g, victim, receiver, 2)


# ── 특수 ──


class SalomonAltar(TileKind):
    """살로몬의 제단: 캐시 10 이상을 가지고 멈추면 살로몬이 나타나 강제로 계약을 맺는다
    10을 바치고 살로몬의 주사위를 얻는다. 이미 살로몬이면 아무 일 없음"""

    id = "wdc:salomon_altar"
    name = "살로몬의 제단"
    desc = "10 CASH 이상을 가지고 멈추면 10을 바치고 살로몬의 주사위를 얻습니다 (강제 계약)."
    label = "제단"
    color = (84, 52, 112)
    PRICE: ClassVar[int] = 10

    def on_land(self, g: Game, player: Player) -> None:
        if player.die.id == "salomon" or player.coins < self.PRICE:
            g.add_log("event", player, event=self.id, appeared=0)
            return
        g.add_log("event", player, event=self.id, appeared=1)
        g.add_log(
            "salomon", player, desc=f"72악마의 지배자 살로몬이 {player.nickname} 님과 계약했습니다!"
        )
        g.add_coins(player, -self.PRICE)
        g.replace_die(player, "salomon")


# ── 사다리 ──

LADDER_PREFIX = "wdc:ladder>"
"""사다리 칸 id는 'wdc:ladder>목적지칸번호' (예: wdc:ladder>37). 보드마다 목적지가 달라서 id에 넣음.
registry가 보드를 훑어서 필요한 사다리 칸을 TILE_KINDS에 자동 등록한다."""


class Ladder(TileKind):
    """사다리: 멈추면 사다리로 이어진 칸으로 순간이동. 도착한 칸의 효과도 받는다.
    엔진에 뒤로 가기가 없어서 사다리는 위(앞 번호)로만 올라간다."""

    id = "wdc:ladder"

    def __init__(self, dest: int) -> None:
        self.dest = dest
        # UI(screen.py)가 getattr로 읽어 가는 표시용 값
        self.name = "사다리"
        self.desc = f"멈추면 {dest}번 칸으로 올라간다"
        self.label = f"↑{dest}"
        self.color = (120, 92, 52)

    @classmethod
    def from_kind(cls, kind: str) -> Ladder:
        return cls(int(kind.removeprefix(LADDER_PREFIX)))

    def on_land(self, g: Game, player: Player) -> None:
        steps = self.dest - player.pos
        g.add_log("event", player, event=f"{LADDER_PREFIX}{self.dest}", dest=self.dest)
        g.move(player, steps, is_teleport=True)
