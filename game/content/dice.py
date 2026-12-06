"""주사위 모음

id 규칙: 신의 주사위는 god_*, 악마의 주사위는 demon_*, 살로몬은 salomon
(효과들이 id 앞부분으로 신/악마를 구분하니까 꼭 지킬 것)
새 주사위를 만들면 core/registry.py의 DICE에 등록하고, 상점에서 팔려면 SHOP에도 넣을 것
"""

from game.content.effects import (
    AbsoluteCommand,
    Boost,
    CoinOnEven,
    Covenant,
    Domination,
    Erosion,
    FateRewrite,
    Illusion,
    Insight,
    Judgment,
    Mimicry,
    Oblivion,
    Plunder,
    Prophecy,
    Radiance,
    Regeneration,
    TimeRewind,
    Wrath,
)
from game.core.state import Die, Side


def _plain(*values: int) -> list[Side]:
    """효과 없는 면 여러 개"""
    return [Side(v, []) for v in values]


# ── 기본 ──


def basic_d6() -> Die:
    """기본 주사위. 1~6, 효과 없음. 게임 시작 주사위"""
    return Die(id="basic_d6", name="기본 주사위", sides=_plain(1, 2, 3, 4, 5, 6), effects=[])


def lucky_d6() -> Die:  # 개쩌는 주사위
    return Die(
        id="lucky_d6",
        name="행운의 주사위",
        sides=[
            Side(1, []),
            Side(2, [CoinOnEven(amount=1)]),
            Side(3, []),
            Side(4, [CoinOnEven(amount=1)]),
            Side(5, []),
            Side(6, [CoinOnEven(amount=1)]),
        ],
        effects=[Boost(cost=3, amount=2)],
    )


# ── 신의 주사위 (안정적, 손해를 메워주는 쪽) ──


def god_aurel() -> Die:
    """빛의 신 아우렐 // 광휘: 지나치는 캐시 칸마다 +1"""
    return Die(
        id="god_aurel",
        name="아우렐의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Radiance(bonus=1)],
    )


def god_selenea() -> Die:
    """달의 신 셀레네아 // 예언으로 다음 눈을 보고, 마음에 안 들면 달빛(2 내고 +2)"""
    return Die(
        id="god_selenea",
        name="셀레네아의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Prophecy(), Boost(cost=2, amount=2)],
    )


def god_erdion() -> Die:
    """생명의 신 에르디온 // 재생: 턴 시작 시 캐시 3 미만이면 +2"""
    return Die(
        id="god_erdion",
        name="에르디온의 주사위",
        sides=_plain(2, 2, 3, 4, 5, 5),
        effects=[Regeneration(threshold=3, amount=2)],
    )


def god_kronos() -> Die:
    """시간의 신 크로노스 // 시간 역행: 3 미만이 나오면 다시 굴림 (게임당 5회)"""
    return Die(
        id="god_kronos",
        name="크로노스의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[TimeRewind(below=3, charges=5)],
    )


def god_atherion() -> Die:
    """지혜의 신 아테리온 // 통찰: 선두와 8칸 이상 차이 나면 +3"""
    return Die(
        id="god_atherion",
        name="아테리온의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Insight(gap=8, bonus=3)],
    )


def god_verdis() -> Die:
    """정의의 신 베르디스 // 심판: 부자에게서 격차의 절반(최대 5)을 가져옴"""
    return Die(
        id="god_verdis",
        name="베르디스의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Judgment(cap=5)],
    )


def god_lumiel() -> Die:
    """운명의 신 루미엘 // 운명 개변: 1은 6으로, 2는 5로 바뀐다"""
    return Die(
        id="god_lumiel",
        name="루미엘의 주사위",
        sides=[
            Side(1, [FateRewrite(to=6)]),
            Side(2, [FateRewrite(to=5)]),
            *_plain(3, 4, 5, 6),
        ],
        effects=[],
    )


# ── 악마의 주사위 (상대를 괴롭히는 쪽, 눈이 들쭉날쭉) ──


def demon_malzek() -> Die:
    """탐욕의 악마 말제크 // 약탈: 턴당 1회 상대 캐시 3 강탈"""
    return Die(
        id="demon_malzek",
        name="말제크의 주사위",
        sides=_plain(1, 1, 3, 4, 6, 6),
        effects=[Plunder(amount=3)],
    )


def demon_vellos() -> Die:
    """기만의 악마 벨로스 // 환영: 눈과 실제 이동 칸 수가 다르다"""
    return Die(
        id="demon_vellos",
        name="벨로스의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Illusion()],
    )


def demon_ragnar() -> Die:
    """분노의 악마 라그나르 // 격노: 지나치거나 멈춘 칸의 상대 캐시 -2"""
    return Die(
        id="demon_ragnar",
        name="라그나르의 주사위",
        sides=_plain(2, 3, 4, 5, 6, 7),
        effects=[Wrath(burn=2)],
    )


def demon_serpen() -> Die:
    """질투의 악마 세르펜 // 모방: 1 내고 상대 주사위로 굴림"""
    return Die(
        id="demon_serpen",
        name="세르펜의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Mimicry(cost=1)],
    )


def demon_morgas() -> Die:
    """절망의 악마 모르가스 // 침식: 내 턴 끝날 때 최고 부자(동률이면 모두) 캐시 -20%, 최소 1"""
    return Die(
        id="demon_morgas",
        name="모르가스의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Erosion(percent=20)],
    )


def demon_azabel() -> Die:
    """오만의 악마 아자벨 // 지배: 멈춘 칸의 상대에게서 통행료 4"""
    return Die(
        id="demon_azabel",
        name="아자벨의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Domination(toll=4)],
    )


def demon_necros() -> Die:
    """죽음의 악마 네크로스 // 망각: 게임당 1회, 3 내고 상대 주사위를 기본으로"""
    return Die(
        id="demon_necros",
        name="네크로스의 주사위",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Oblivion(cost=3)],
    )


# ── 살로몬 (제단 타일에서만 얻을 수 있음) ──


def salomon() -> Die:
    """72악마의 지배자 살로몬 // 절대 명령(악마 봉인) + 계약(신·악마 보유자에게 조공)"""
    return Die(
        id="salomon",
        name="살로몬의 주사위",
        sides=_plain(2, 3, 4, 4, 5, 6),
        effects=[AbsoluteCommand(cost=2), Covenant(tribute=1)],
    )
