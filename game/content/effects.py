"""효과 모음

이런 식으로 새 효과를 만들고 싶으면 Effect를 상속해서 필요한 함수만 오버라이딩하면 됩니당
만든 효과는 content/dice.py의 주사위 함수 안에서 쓰면 됨 (따로 등록할 필요 없음)

구성
1) 예시 효과 (CoinOnEven, Boost)
2) 신의 달란트 7종
3) 악마의 달란트 7종
4) 살로몬의 달란트
"""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING

from game.core.effect import Effect
from game.core.state import Phase

if TYPE_CHECKING:
    from game.core.game import Game
    from game.core.state import Player


# ── 공용 도우미 ──


def others(g: Game, owner: Player) -> list[Player]:
    """owner를 뺀 나머지 플레이어 (턴 순서대로)"""
    return [p for p in g.players if p.pid != owner.pid]


def find_player(g: Game, pid: str | int | None) -> Player:
    for p in g.players:
        if p.pid == pid:
            return p
    raise ValueError(f"없는 플레이어: {pid!r}")


def used_this_turn(g: Game, owner: Player, effect_id: str) -> bool:
    """이번 턴에 owner가 effect_id 능력을 이미 썼는지 (턴당 1회 능력용).
    주사위를 바꿔도 기록이 남도록 효과 state가 아니라 게임 로그에서 찾는다"""
    for e in reversed(g.log):
        if e.pid != owner.pid:
            continue
        if e.kind == "turn_start":
            return False
        if e.kind == "used" and e.data.get("effect") == effect_id:
            return True
    return False


def richest_rivals(g: Game, owner: Player) -> list[Player]:
    """나를 뺀 상대 중 캐시가 가장 많은 사람들. 동률이면 모두"""
    rivals = others(g, owner)
    if not rivals:
        return []
    top = max(p.coins for p in rivals)
    return [p for p in rivals if p.coins == top]


def transfer(g: Game, src: Player, dst: Player, amount: int) -> int:
    """src → dst로 캐시를 옮긴다. src가 가진 만큼만 옮겨지고, 실제로 옮긴 양을 반환"""
    n = min(src.coins, amount)
    if n > 0:
        g.add_coins(src, -n)
        g.add_coins(dst, n)
    return n


def is_god_die(die_id: str) -> bool:
    return die_id.startswith("god_")


def is_demon_die(die_id: str) -> bool:
    return die_id.startswith("demon_")


# ── 1) 예시 효과 ──


class CoinOnEven(Effect):
    """패시브 // 짝수가 나오면 코인 amount만큼 얻음"""

    id = "core:coin_on_even"
    name = "짝수 보너스"
    desc = "짝수가 나오면 코인을 얻는다"

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        if value % 2 == 0:
            g.add_coins(owner, self.int_param("amount"))
        return value


class Boost(Effect):
    """액티브 // 턴당 1회 제한으로 코인 cost를 내고 다음 굴림 amount 증가"""

    id = "core:boost"
    name = "부스트"
    desc = "턴당 1회, 코인을 내고 다음 굴림의 눈금 수를 늘린다"

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        if not used_this_turn(g, owner, self.id) and owner.coins >= self.int_param("cost"):
            return [None]
        return []

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        g.add_coins(owner, -self.int_param("cost"))
        self.state["armed"] = 1

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        if self.state.get("armed", 0):
            self.state["armed"] = 0
            return value + self.int_param("amount")
        return value


# ── 2) 신의 달란트 ──


class Radiance(Effect):
    """아우렐(빛) // 광휘. 패시브
    지나치는 캐시 칸(wdc:cash_*)에 숨겨진 보상을 밝혀 bonus만큼 얻는다."""

    id = "wdc:radiance"
    name = "광휘"
    desc = "지나치는 캐시 칸의 숨겨진 보상을 밝혀 캐시를 얻는다"

    def on_pass(self, g: Game, owner: Player, tile: int) -> None:
        if g.board.tiles[tile].kind.startswith("wdc:cash_"):
            g.add_log("talent", owner, talent=self.id)
            g.add_coins(owner, self.int_param("bonus"))


class Prophecy(Effect):
    """셀레네아(달) // 예언. 액티브, 턴당 1회, 굴리기 전에만
    다음 굴림의 최종 이동 칸 수를 미리 본다 (주사위·면·상태 효과를 다 적용한 값).
    로그 kind="prophecy", data: face(나올 눈), value(최종 이동 칸 수)
    (예언 뒤에 부스트를 쓰거나 다른 효과가 난수를 쓰면 달라질 수 있다)"""

    id = "wdc:prophecy"
    name = "예언"
    desc = "다음 굴림의 최종 이동 칸 수를 미리 본다"

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        if g.phase == Phase.ROLL and not used_this_turn(g, owner, self.id):
            return [None]
        return []

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        # 게임을 통째로 복사해서 복사본에서만 굴려 본다. 진짜 게임은 건드리지 않음
        sim = copy.deepcopy(g)
        me = next(p for p in sim.players if p.pid == owner.pid)
        side = sim.rng.choice(me.die.sides)
        value = side.value
        for effect in me.die.effects + side.effects + me.status:
            value = effect.modify_roll(sim, me, value)
        g.add_log("prophecy", owner, face=side.value, value=max(0, value))


class Regeneration(Effect):
    """에르디온(생명) // 재생. 패시브
    턴 시작 시 캐시가 threshold 미만이면 amount 회복"""

    id = "wdc:regeneration"
    name = "재생"
    desc = "턴 시작 시 캐시가 적으면 회복한다"

    def on_turn_start(self, g: Game, owner: Player) -> None:
        if owner.coins < self.int_param("threshold"):
            g.add_log("talent", owner, talent=self.id)
            g.add_coins(owner, self.int_param("amount"))


class TimeRewind(Effect):
    """크로노스(시간) // 시간 역행. 패시브, 게임당 charges회
    굴림이 below 미만이면 시간을 되돌려 다시 굴린다."""

    id = "wdc:time_rewind"
    name = "시간 역행"
    desc = "낮은 눈이 나오면 시간을 되돌려 다시 굴린다 (횟수 제한)"

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        spent = self.state.get("spent", 0)
        if value < self.int_param("below") and spent < self.int_param("charges"):
            self.state["spent"] = spent + 1
            new = g.rng.choice(owner.die.sides).value
            g.add_log("time_rewind", owner, before=value, after=new)
            return new
        return value


class Insight(Effect):
    """아테리온(지혜) // 통찰. 패시브
    선두와 gap칸 이상 떨어져 있으면 지름길을 꿰뚫어 굴림 +bonus"""

    id = "wdc:insight"
    name = "통찰"
    desc = "선두와 멀리 떨어져 있으면 굴림이 늘어난다"

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        lead = max((p.pos for p in others(g, owner)), default=owner.pos)
        if lead - owner.pos >= self.int_param("gap"):
            g.add_log("talent", owner, talent=self.id)
            return value + self.int_param("bonus")
        return value


class Judgment(Effect):
    """베르디스(정의) // 심판. 액티브, 턴당 1회
    나보다 캐시가 많은 상대에게서 격차의 절반(최대 cap)을 가져온다."""

    id = "wdc:judgment"
    name = "심판"
    desc = "나보다 부유한 상대에게서 격차의 절반을 가져온다"

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        if used_this_turn(g, owner, self.id):
            return []
        return [p.pid for p in others(g, owner) if p.coins > owner.coins]

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        victim = find_player(g, target)
        gap = victim.coins - owner.coins
        transfer(g, victim, owner, min(gap // 2, self.int_param("cap")))


class FateRewrite(Effect):
    """루미엘(운명) // 운명 개변. 면 효과로 쓴다
    이 면이 나오면 결과를 to로 바꾼다. 예: Side(1, [FateRewrite(to=6)])"""

    id = "wdc:fate_rewrite"
    name = "운명 개변"
    desc = "정해진 결과를 바꾼다"

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        new = self.int_param("to")
        g.add_log("fate_rewrite", owner, before=value, after=new)
        return new


# ── 3) 악마의 달란트 ──


class Plunder(Effect):
    """말제크(탐욕) // 약탈. 액티브, 턴당 1회
    상대 한 명의 캐시를 amount만큼 빼앗는다."""

    id = "wdc:plunder"
    name = "약탈"
    desc = "상대의 캐시를 빼앗는다"

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        if used_this_turn(g, owner, self.id):
            return []
        return [p.pid for p in others(g, owner) if p.coins > 0]

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        transfer(g, find_player(g, target), owner, self.int_param("amount"))


class Illusion(Effect):
    """벨로스(기만) // 환영. 패시브
    주사위 눈은 가짜다. 처음 굴릴 때 1~6 각 면이 실제로 몇 칸인지 몰래 정해진다
    (1,3,4,5,6,7을 섞어서 배정). 이 배정은 플레이어에게 남아서, 벨로스를 다시 사도 그대로다.
    UI는 다른 플레이어에게 실제 이동 칸 수를 숨기고, 말도 가짜 위치에 그린다 (게임 상태는 그대로)."""

    id = "wdc:illusion"
    name = "환영"
    desc = "주사위 눈과 실제 이동 칸 수가 다르다. 상대 화면에는 이동 칸 수가 숨겨지고 말도 엉뚱한 칸에 보인다"

    _HIDDEN = (1, 3, 4, 5, 6, 7)

    def _mapping(self, g: Game, owner: Player) -> dict[int, int]:
        """이 플레이어의 배정. 주사위를 바꿔도 남도록 게임 로그(illusion_map)에 적어 둔다"""
        for e in reversed(g.log):
            if e.kind == "illusion_map" and e.pid == owner.pid:
                return {face: int(e.data[f"face{face}"]) for face in range(1, 7)}
        vals = list(self._HIDDEN)
        for i in range(len(vals) - 1, 0, -1):  # g.rng로 셔플
            j = g.rng.randbelow(i + 1)
            vals[i], vals[j] = vals[j], vals[i]
        g.add_log("illusion_map", owner, **{f"face{f}": v for f, v in enumerate(vals, start=1)})
        return dict(enumerate(vals, start=1))

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        g.add_log("illusion_roll", owner)  # UI: 이 굴림과 이동은 상대에게 가짜로 보여준다
        if 1 <= value <= 6:
            return self._mapping(g, owner)[value]
        return value


class Wrath(Effect):
    """라그나르(분노) // 격노. 패시브
    지나치거나 멈춘 칸에 있는 상대는 불꽃에 휩싸여 캐시 burn을 잃는다."""

    id = "wdc:wrath"
    name = "격노"
    desc = "지나치거나 멈춘 칸의 상대가 캐시를 잃는다"

    def _burn(self, g: Game, owner: Player, tile: int) -> None:
        for p in others(g, owner):
            if p.pos == tile and p.coins > 0:
                g.add_log("talent", owner, talent=self.id, victim=p.pid)
                g.add_coins(p, -self.int_param("burn"))

    def on_pass(self, g: Game, owner: Player, tile: int) -> None:
        self._burn(g, owner, tile)

    def on_land(self, g: Game, owner: Player, tile: int) -> None:
        self._burn(g, owner, tile)


class Mimicry(Effect):
    """세르펜(질투) // 모방. 액티브, 턴당 1회, 굴리기 전에만, 비용 cost
    상대 한 명의 주사위를 복제해서 다음 굴림을 그 주사위로 굴린다 (면 효과는 빼고 눈만)."""

    id = "wdc:mimicry"
    name = "모방"
    desc = "다음 굴림을 상대의 주사위로 굴린다"

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        if (
            g.phase != Phase.ROLL
            or used_this_turn(g, owner, self.id)
            or owner.coins < self.int_param("cost")
        ):
            return []
        return [p.pid for p in others(g, owner) if p.die.id != owner.die.id]

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        g.add_coins(owner, -self.int_param("cost"))
        self.state["copy_from"] = g.players.index(find_player(g, target)) + 1  # 0 = 없음

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        idx = self.state.get("copy_from", 0)
        if idx:
            self.state["copy_from"] = 0
            src = g.players[idx - 1]
            new = g.rng.choice(src.die.sides).value
            g.add_log("mimicry", owner, source=src.pid, before=value, after=new)
            return new
        return value


class Erosion(Effect):
    """모르가스(절망) // 침식. 패시브
    내 턴이 끝날 때 캐시가 가장 많은 상대(동률이면 모두)의 캐시를 percent% 깎는다 (최소 1)"""

    id = "wdc:erosion"
    name = "침식"
    desc = "턴 종료 시 가장 부유한 상대의 캐시를 깎는다"

    def on_turn_end(self, g: Game, owner: Player) -> None:
        for richest in richest_rivals(g, owner):
            loss = max(1, richest.coins * self.int_param("percent") // 100)
            g.add_log("talent", owner, talent=self.id, victim=richest.pid)
            g.add_coins(richest, -loss)


class Domination(Effect):
    """아자벨(오만) // 지배. 패시브
    내가 멈춘 칸에 있는 상대는 무릎 꿇고 toll만큼 바친다."""

    id = "wdc:domination"
    name = "지배"
    desc = "멈춘 칸에 있는 상대에게서 통행료를 받는다"

    def on_land(self, g: Game, owner: Player, tile: int) -> None:
        for p in others(g, owner):
            if p.pos == tile:
                g.add_log("talent", owner, talent=self.id, victim=p.pid)
                transfer(g, p, owner, self.int_param("toll"))


class Oblivion(Effect):
    """네크로스(죽음) // 망각. 액티브, 게임당 1회, 비용 cost
    상대의 주사위를 기본 주사위로 되돌려 모든 효과를 지운다."""

    id = "wdc:oblivion"
    name = "망각"
    desc = "게임당 1회, 상대의 주사위를 기본 주사위로 되돌린다"

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        if self.state.get("spent", 0) or owner.coins < self.int_param("cost"):
            return []
        return [p.pid for p in others(g, owner) if p.die.id != "basic_d6"]

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        self.state["spent"] = 1
        g.add_coins(owner, -self.int_param("cost"))
        g.replace_die(find_player(g, target), "basic_d6")


# ── 4) 살로몬의 달란트 ──


class AbsoluteCommand(Effect):
    """살로몬 // 절대 명령. 액티브, 턴당 1회, 비용 cost
    악마 주사위를 가진 상대의 악마를 봉인한다 (그 주사위를 기본 주사위로)."""

    id = "wdc:absolute_command"
    name = "절대 명령"
    desc = "악마 주사위를 가진 상대의 악마를 봉인한다"

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        if used_this_turn(g, owner, self.id) or owner.coins < self.int_param("cost"):
            return []
        return [p.pid for p in others(g, owner) if is_demon_die(p.die.id)]

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        g.add_coins(owner, -self.int_param("cost"))
        g.replace_die(find_player(g, target), "basic_d6")


class Covenant(Effect):
    """살로몬 // 계약. 패시브
    턴 시작 시 신이나 악마의 주사위를 가진 상대마다 tribute만큼 조공을 받는다."""

    id = "wdc:covenant"
    name = "계약"
    desc = "신·악마 주사위를 가진 상대에게서 매 턴 조공을 받는다"

    def on_turn_start(self, g: Game, owner: Player) -> None:
        for p in others(g, owner):
            if is_god_die(p.die.id) or is_demon_die(p.die.id):
                transfer(g, p, owner, self.int_param("tribute"))


# ── 5) 플레이어 상태 효과 (칸이 g.add_status로 붙인다) ──
# 주사위를 바꿔도 남는다. 할 일을 마치면 스스로 g.remove_status로 떨어진다.


class Payout(Effect):
    """다음 내 차례가 시작될 때 amount를 받는다 (투자 회수)"""

    id = "wdc:payout"
    name = "투자 회수"
    desc = "다음 차례가 시작될 때 캐시를 받는다"

    def on_turn_start(self, g: Game, owner: Player) -> None:
        g.add_log("talent", owner, talent=self.id)
        g.add_coins(owner, self.int_param("amount"))
        g.remove_status(owner, self)


class Debt(Effect):
    """다음 내 차례가 시작될 때 amount를 낸다 (부족하면 0까지만)
    demon_exempt=1이면 그때 악마의 주사위를 가지고 있을 경우 면제 (악마의 계약)"""

    id = "wdc:debt"
    name = "계약의 대가"
    desc = "다음 차례가 시작될 때 캐시를 낸다"

    def on_turn_start(self, g: Game, owner: Player) -> None:
        g.remove_status(owner, self)
        if self.params.get("demon_exempt") and is_demon_die(owner.die.id):
            g.add_log("talent", owner, talent=self.id, exempt=1)
            return
        g.add_log("talent", owner, talent=self.id)
        g.add_coins(owner, -self.int_param("amount"))


class Rest(Effect):
    """다음 굴림은 이동하지 못한다 (한 차례 쉼)"""

    id = "wdc:rest"
    name = "휴식"
    desc = "다음 차례에 이동하지 못한다"

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        g.add_log("talent", owner, talent=self.id)
        g.remove_status(owner, self)
        return 0


class ExtraRoll(Effect):
    """다음 굴림에 주사위를 한 번 더 굴려 더한다 (한 번 더 이동)
    추가로 굴린 주사위에도 주사위 능력과 면 효과가 모두 적용된다"""

    id = "wdc:extra_roll"
    name = "추가 주사위"
    desc = "다음 굴림에 주사위를 한 번 더 굴려 더한다"

    def modify_roll(self, g: Game, owner: Player, value: int) -> int:
        g.remove_status(owner, self)
        side = g.rng.choice(owner.die.sides)
        extra = side.value
        for effect in owner.die.effects + side.effects:
            extra = effect.modify_roll(g, owner, extra)
        extra = max(0, extra)
        g.add_log("talent", owner, talent=self.id, face=side.value, extra=extra)
        return value + extra


class _Offer(Effect):
    """칸이 내미는 선택지. 이번 턴 안에 버튼으로 고른다.
    고르지 않고 턴을 끝내면 default를 고른 것으로 친다."""

    default = ""

    def options(self, g: Game, owner: Player) -> list[str]:
        return []

    def resolve(self, g: Game, owner: Player, choice: str) -> None:
        pass

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        return list(self.options(g, owner))

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        g.remove_status(owner, self)
        g.add_log("chose", owner, effect=self.id, choice=str(target))
        self.resolve(g, owner, str(target))

    def on_turn_end(self, g: Game, owner: Player) -> None:
        if any(e is self for e in owner.status):
            choice = self.default if self.default in self.options(g, owner) else ""
            g.remove_status(owner, self)
            g.add_log("chose", owner, effect=self.id, choice=choice or "없음")
            if choice:
                self.resolve(g, owner, choice)


class TemptationOffer(_Offer):
    """악마의 유혹: 수락하면 지금 gain, 다음 차례에 cost를 낸다. 거절하면 아무 일 없음"""

    id = "wdc:temptation"
    name = "악마의 유혹"
    desc = "수락: 지금 캐시를 받고 다음 차례에 대가 지불 / 거절: 없음"
    default = "거절"

    def options(self, g: Game, owner: Player) -> list[str]:
        return ["수락", "거절"]

    def resolve(self, g: Game, owner: Player, choice: str) -> None:
        if choice == "수락":
            g.add_coins(owner, self.int_param("gain"))
            g.add_status(owner, Debt(amount=self.int_param("cost")))


class CrossroadsOffer(_Offer):
    """운명의 갈림길: 왼쪽은 gain 캐시, 오른쪽은 다음 이동에 주사위 하나 더"""

    id = "wdc:crossroads"
    name = "운명의 갈림길"
    desc = "왼쪽: 캐시 / 오른쪽: 다음 이동에 주사위를 하나 더 굴린다"
    default = "왼쪽"

    def options(self, g: Game, owner: Player) -> list[str]:
        return ["왼쪽", "오른쪽"]

    def resolve(self, g: Game, owner: Player, choice: str) -> None:
        if choice == "왼쪽":
            g.add_coins(owner, self.int_param("gain"))
        else:
            g.add_status(owner, ExtraRoll())


class InvestOffer(_Offer):
    """투자: cost를 내면 다음 차례에 payout을 돌려받는다. 캐시가 cost보다 적으면 투자 못 함"""

    id = "wdc:invest"
    name = "투자"
    desc = "투자: 지금 캐시를 내고 다음 차례에 더 많이 돌려받는다 / 안 함"
    default = "안 함"

    def options(self, g: Game, owner: Player) -> list[str]:
        if owner.coins >= self.int_param("cost"):
            return ["투자", "안 함"]
        return ["안 함"]

    def resolve(self, g: Game, owner: Player, choice: str) -> None:
        if choice == "투자":
            g.add_coins(owner, -self.int_param("cost"))
            g.add_status(owner, Payout(amount=self.int_param("payout")))


class CursedOffer(_Offer):
    """저주받은 계약: cost를 내거나(부족하면 가진 만큼), 다음 차례에 이동하지 못한다"""

    id = "wdc:cursed"
    name = "저주받은 계약"
    desc = "캐시를 내거나 / 다음 차례에 쉬기"
    default = "쉬기"

    def options(self, g: Game, owner: Player) -> list[str]:
        return [f"{self.int_param('cost')} 지불", "쉬기"]

    def resolve(self, g: Game, owner: Player, choice: str) -> None:
        if choice == "쉬기":
            g.add_status(owner, Rest())
        else:
            g.add_coins(owner, -self.int_param("cost"))


RELICS = ["축복", "시간", "심판", "침식"]
"""신성한 유물 종류. Relic(kind=번호)"""


class Relic(Effect):
    """신성한 유물: 원할 때 한 번 쓰는 달란트. 종류는 얻을 때 정해진다
    여러 개를 개수 제한 없이 보관할 수 있고, 내 턴이면 언제든 쓸 수 있다 (게임 끝까지 보관 가능)
    축복 +bless / 시간 3칸 순간이동 / 심판 최고 부자에게서 amount / 침식 최고 부자 -amount
    (최고 부자는 나를 뺀 상대 중에서, 동률이면 모두)"""

    id = "wdc:relic"
    name = "신성한 유물"
    desc = "원할 때 한 번 쓰는 달란트 (축복·시간·심판·침식 중 하나)"

    def targets(self, g: Game, owner: Player) -> list[str | int | None]:
        return [RELICS[self.int_param("kind")]]

    def use(self, g: Game, owner: Player, target: str | int | None) -> None:
        g.remove_status(owner, self)
        kind = RELICS[self.int_param("kind")]
        g.add_log("talent", owner, talent=self.id, relic=kind)
        amount = self.int_param("amount")
        if kind == "축복":
            g.add_coins(owner, self.int_param("bless"))
        elif kind == "시간":
            g.move(owner, 3, is_teleport=True)
        elif kind == "심판":
            for richest in richest_rivals(g, owner):
                transfer(g, richest, owner, amount)
        else:
            for richest in richest_rivals(g, owner):
                g.add_coins(richest, -amount)
