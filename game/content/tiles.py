"""칸 종류 (1): 기본 + WDC 세계관 캐시/이벤트 칸
행동 칸은 tiles_action.py, 카지노 칸은 tiles_casino.py, 모드 칸은 tiles_mode.py

새 칸을 만들면 core/registry.py의 TILE_KINDS에 등록할 것
캐시 칸은 id를 wdc:cash_* 로 지을 것 (아우렐의 광휘가 이걸로 캐시 칸을 알아봄)
이벤트 칸은 시작할 때 add_log("event", ...)를 남겨서 UI가 연출할 수 있게 한다.
  data: event(칸 id), 그 밖의 값은 칸마다 다름

※ 지금 엔진으로 안 되는 부분은 비슷하게 바꿔 놓음. [근사]라고 적어둔 것들
  - "다음 차례에 ~" → 플레이어별 지연 효과를 저장할 곳이 없어서 즉시 처리
  - "선택한다" → 칸 위에서 플레이어에게 물어볼 수단이 없어서 g.rng로 결정
  - "한 차례 쉰다 / 이동할 수 없다" → 턴 건너뛰기가 없어서 생략
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from game.content.common import ReversibleTile, is_demon_die, is_god_die, others, transfer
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


class CoinTile(TileKind):
    """멈추면 코인 +2 하는 보너스 코인 타일"""

    id = "core:coin"

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, 2)


# ── 캐시 타일 ──


class _FixedCash(ReversibleTile):
    amount: ClassVar[int] = 0

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, self.amount)

    def on_land_reversed(self, g: Game, player: Player) -> None:
        g.add_coins(player, -self.amount)


class CashNormal(_FixedCash):
    """일반 캐시: +100"""

    id = "wdc:cash_normal"
    amount = 100


class CashBonus(_FixedCash):
    """보너스 캐시: +300"""

    id = "wdc:cash_bonus"
    amount = 300


class CashJackpot(_FixedCash):
    """대박 캐시: +500"""

    id = "wdc:cash_jackpot"
    amount = 500


class CashBlessing(_FixedCash):
    """신의 축복: +300. 신의 주사위를 가지고 있으면 신이 기뻐해서 +500"""

    id = "wdc:cash_blessing"
    amount = 300

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, 500 if is_god_die(player.die.id) else self.amount)


class CashLucky(TileKind):
    """행운의 캐시: 100~500 중 무작위 (100 단위)"""

    id = "wdc:cash_lucky"

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, _roll(g, 5) * 100)


class CashTreasure(TileKind):
    """보물상자: 100 / 200 / 300 / 500 / 1000 중 무작위. 가끔 빈 상자(0)"""

    id = "wdc:cash_treasure"

    def on_land(self, g: Game, player: Player) -> None:
        amount = _pick(g, [0, 100, 200, 300, 500, 1000])
        g.add_log("event", player, event=self.id, amount=amount)
        g.add_coins(player, amount)


class CashInvest(TileKind):
    """투자: 200을 내고 400을 돌려받는다. 200이 없으면 투자 못 함
    [근사] 원래는 다음 차례에 400 회수. 지금은 즉시 회수"""

    id = "wdc:cash_invest"

    def on_land(self, g: Game, player: Player) -> None:
        if player.coins >= 200:
            g.add_coins(player, -200)
            g.add_coins(player, 400)


class CashDemonContract(TileKind):
    """악마의 계약: +500, 대가로 200 지불. 악마 주사위를 가지고 있으면 대가 면제
    [근사] 원래는 대가를 다음 차례에 지불. 지금은 즉시"""

    id = "wdc:cash_contract"

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, 500)
        if not is_demon_die(player.die.id):
            g.add_coins(player, -200)


# ── 이벤트 타일 ──


class EventFateDice(TileKind):
    """운명의 주사위: 한 번 더 굴려서 1~2: -100 / 3~4: +200 / 5~6: +400"""

    id = "wdc:event_fate_dice"

    def on_land(self, g: Game, player: Player) -> None:
        r = _roll(g, 6)
        g.add_log("event", player, event=self.id, roll=r)
        g.add_coins(player, -100 if r <= 2 else 200 if r <= 4 else 400)


class EventJudgment(TileKind):
    """신의 심판: 위치가 꼴찌(동률 포함)면 약자를 돕는 신이 +300, 아니면 -100"""

    id = "wdc:event_judgment"

    def on_land(self, g: Game, player: Player) -> None:
        passed = all(player.pos <= p.pos for p in others(g, player))
        g.add_log("event", player, event=self.id, passed=int(passed))
        g.add_coins(player, 300 if passed else -100)


class EventTemptation(TileKind):
    """악마의 유혹: 계약을 수락하면 +500 후 대가 300, 거절하면 아무 일 없음
    [근사] 선택 대신 악마가 동전을 던진다. 대가는 즉시"""

    id = "wdc:event_temptation"

    def on_land(self, g: Game, player: Player) -> None:
        accepted = g.rng.randbelow(2) == 0
        g.add_log("event", player, event=self.id, accepted=int(accepted))
        if accepted:
            g.add_coins(player, 500)
            g.add_coins(player, -300)


class EventCrossroads(TileKind):
    """운명의 갈림길: 왼쪽 +300 / 오른쪽 추가 주사위 (바로 한 번 더 굴려 이동)
    [근사] 선택 대신 무작위"""

    id = "wdc:event_crossroads"

    def on_land(self, g: Game, player: Player) -> None:
        if g.rng.randbelow(2) == 0:
            g.add_log("event", player, event=self.id, path="left")
            g.add_coins(player, 300)
        else:
            steps = g.rng.choice(player.die.sides).value
            g.add_log("event", player, event=self.id, path="right", steps=steps)
            g.move(player, steps)


class EventTimeRift(TileKind):
    """시간의 균열: 반반 확률로 한 번 더 이동(1~6) 또는 한 차례 쉼
    [근사] 쉬기는 아무 일도 없음으로"""

    id = "wdc:event_time_rift"

    def on_land(self, g: Game, player: Player) -> None:
        if g.rng.randbelow(2) == 0:
            steps = _roll(g, 6)
            g.add_log("event", player, event=self.id, result="move", steps=steps)
            g.move(player, steps)
        else:
            g.add_log("event", player, event=self.id, result="rest")


class EventCursedContract(TileKind):
    """저주받은 계약: 캐시 200 지불. 못 내면 다음 차례 이동 불가
    [근사] 못 내면 아무 일도 없음"""

    id = "wdc:event_cursed_contract"

    def on_land(self, g: Game, player: Player) -> None:
        paid = player.coins >= 200
        g.add_log("event", player, event=self.id, paid=int(paid))
        if paid:
            g.add_coins(player, -200)


class EventLostTreasure(TileKind):
    """잃어버린 보물: 100 / 300 / 500 중 하나"""

    id = "wdc:event_lost_treasure"

    def on_land(self, g: Game, player: Player) -> None:
        amount = _pick(g, [100, 300, 500])
        g.add_log("event", player, event=self.id, amount=amount)
        g.add_coins(player, amount)


class EventExchange(TileKind):
    """운명의 교환: 무작위 상대 한 명과 만나 더 부유한 쪽이 200을 내준다"""

    id = "wdc:event_exchange"

    def on_land(self, g: Game, player: Player) -> None:
        other = _pick(g, others(g, player))
        g.add_log("event", player, event=self.id, other=other.pid)
        if other.coins > player.coins:
            transfer(g, other, player, 200)
        elif player.coins > other.coins:
            transfer(g, player, other, 200)


class EventRelic(TileKind):
    """신성한 유물: 무작위 달란트 하나가 즉시 발동
    축복(+300) / 시간(3칸 순간이동) / 심판(최고 부자에게서 200) / 침식(최고 부자 -200)
    [근사] 원래는 유물을 보관했다가 원할 때 사용"""

    id = "wdc:event_relic"

    def on_land(self, g: Game, player: Player) -> None:
        relic = _pick(g, ["blessing", "time", "judgment", "erosion"])
        g.add_log("event", player, event=self.id, relic=relic)
        richest = max(others(g, player), key=lambda p: p.coins)
        if relic == "blessing":
            g.add_coins(player, 300)
        elif relic == "time":
            g.move(player, 3, is_teleport=True)
        elif relic == "judgment":
            transfer(g, richest, player, 200)
        else:
            g.add_coins(richest, -200)


class EventMischief(TileKind):
    """악마의 장난: 무작위 플레이어(본인 포함)의 캐시 200이 다른 무작위 플레이어에게 간다"""

    id = "wdc:event_mischief"

    def on_land(self, g: Game, player: Player) -> None:
        victim = _pick(g, g.players)
        receiver = _pick(g, [p for p in g.players if p.pid != victim.pid])
        g.add_log("event", player, event=self.id, victim=victim.pid, receiver=receiver.pid)
        transfer(g, victim, receiver, 200)


# ── 특수 ──


class SalomonAltar(TileKind):
    """살로몬의 제단: 캐시 1000 이상을 가지고 멈추면 살로몬이 나타나 계약을 맺는다
    1000을 바치고 살로몬의 주사위를 얻는다. 이미 살로몬이면 아무 일 없음"""

    id = "wdc:salomon_altar"
    PRICE: ClassVar[int] = 1000

    def on_land(self, g: Game, player: Player) -> None:
        if player.die.id == "salomon" or player.coins < self.PRICE:
            g.add_log("event", player, event=self.id, appeared=0)
            return
        g.add_log("event", player, event=self.id, appeared=1)
        g.add_coins(player, -self.PRICE)
        g.replace_die(player, "salomon")
