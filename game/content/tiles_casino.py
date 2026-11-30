"""칸 종류 (3): 카지노 칸

카지노 모드에서는 도착한 순간 캐시가 가장 많은 사람이 이긴다 (content/modes.py).
베팅으로 잃는 캐시는 방패로 막을 수 없고, 세금 같은 '불리한 효과'만 방패로 막힌다.
모든 칸은 add_log("event", event=칸 id, ...)를 남긴다.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from game.content.common import ReversibleTile, lose_coins, pot_total, roll6
from game.core.effect import TileKind

if TYPE_CHECKING:
    from game.core.game import Game
    from game.core.state import Player


class GambleDice(ReversibleTile):
    """도박 주사위: 굴려서 1이면 캐시 전부 잃고, 6이면 캐시 2배 (반대: 1이면 2배, 6이면 전부 잃음)"""

    id = "wdc:casino_gamble"

    def _play(self, g: Game, p: Player, lose_on: int, double_on: int) -> None:
        r = roll6(g)
        g.add_log("event", p, event=self.id, roll=r)
        if r == lose_on:
            lose_coins(g, p, p.coins)
        elif r == double_on:
            g.add_coins(p, p.coins)

    def on_land(self, g: Game, player: Player) -> None:
        self._play(g, player, lose_on=1, double_on=6)

    def on_land_reversed(self, g: Game, player: Player) -> None:
        self._play(g, player, lose_on=6, double_on=1)


class Roulette(TileKind):
    """룰렛: 캐시 절반을 빨강에 건다. 37칸 중 18칸이면 건 만큼 따고, 아니면 잃는다"""

    id = "wdc:casino_roulette"

    def on_land(self, g: Game, player: Player) -> None:
        bet = player.coins // 2
        if bet == 0:
            g.add_log("event", player, event=self.id, bet=0, win=0)
            return
        win = g.rng.randbelow(37) < 18
        g.add_log("event", player, event=self.id, bet=bet, win=int(win))
        g.add_coins(player, bet if win else -bet)


class SlotMachine(TileKind):
    """슬롯머신: 100을 넣고 릴 3개(1~6)를 돌린다. 셋 다 같으면 +2000, 둘이 같으면 +300"""

    id = "wdc:casino_slot"

    def on_land(self, g: Game, player: Player) -> None:
        if player.coins < 100:
            g.add_log("event", player, event=self.id, reels="")
            return
        g.add_coins(player, -100)
        reels = [roll6(g), roll6(g), roll6(g)]
        g.add_log("event", player, event=self.id, reels="-".join(map(str, reels)))
        distinct = len(set(reels))
        if distinct == 1:
            g.add_coins(player, 2000)
        elif distinct == 2:
            g.add_coins(player, 300)


def _draw_hand(g: Game, stop_at: int) -> int:
    """블랙잭 손패 합계. stop_at 이상이 될 때까지 뽑는다. A는 11 또는 1"""
    total, aces = 0, 0
    while total < stop_at:
        card = min(g.rng.randbelow(13) + 1, 10)
        if card == 1:
            card, aces = 11, aces + 1
        total += card
        while total > 21 and aces:
            total, aces = total - 10, aces - 1
    return total


class Blackjack(TileKind):
    """블랙잭: 나와 딜러가 각자 17 이상까지 뽑는다. 21 초과면 버스트
    이기면 +400, 지면 -300, 비기면 그대로"""

    id = "wdc:casino_blackjack"

    def on_land(self, g: Game, player: Player) -> None:
        me = _draw_hand(g, 17)
        dealer = _draw_hand(g, 17)
        if me > 21:
            result = -300
        elif dealer > 21 or me > dealer:
            result = 400
        elif me == dealer:
            result = 0
        else:
            result = -300
        g.add_log("event", player, event=self.id, mine=me, dealer=dealer, result=result)
        g.add_coins(player, result)


class Chips(ReversibleTile):
    """칩 교환소: +200 (반대: -200)"""

    id = "wdc:casino_chips"

    def on_land(self, g: Game, player: Player) -> None:
        g.add_coins(player, 200)

    def on_land_reversed(self, g: Game, player: Player) -> None:
        g.add_coins(player, -200)


class HouseTax(ReversibleTile):
    """하우스 수수료: 캐시 10% 지불, 방패로 막힘 (반대: 10% 환급)"""

    id = "wdc:casino_tax"

    def on_land(self, g: Game, player: Player) -> None:
        g.add_log("event", player, event=self.id)
        lose_coins(g, player, player.coins // 10)

    def on_land_reversed(self, g: Game, player: Player) -> None:
        g.add_coins(player, player.coins // 10)


class PotIn(TileKind):
    """잭팟 적립: 캐시 200을 잭팟 상금에 넣는다 (있는 만큼만)"""

    id = "wdc:casino_pot_in"

    def on_land(self, g: Game, player: Player) -> None:
        n = min(200, player.coins)
        if n > 0:
            g.add_coins(player, -n)
            g.add_log("pot", player, amount=n)


class Jackpot(TileKind):
    """잭팟: 지금까지 쌓인 잭팟 상금을 전부 가져간다"""

    id = "wdc:casino_jackpot"

    def on_land(self, g: Game, player: Player) -> None:
        total = pot_total(g)
        g.add_log("event", player, event=self.id, amount=total)
        if total > 0:
            g.add_log("pot", player, amount=-total)
            g.add_coins(player, total)


class AllIn(TileKind):
    """올인: 반반 확률로 캐시 2배 또는 0"""

    id = "wdc:casino_all_in"

    def on_land(self, g: Game, player: Player) -> None:
        win = g.rng.randbelow(2) == 0
        g.add_log("event", player, event=self.id, win=int(win))
        g.add_coins(player, player.coins if win else -player.coins)
