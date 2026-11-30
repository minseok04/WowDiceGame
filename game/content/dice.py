"""주사위 모음

id 규칙: 신의 주사위는 god_*, 악마의 주사위는 demon_*, 살로몬은 salomon
(효과들이 id 앞부분으로 신/악마를 구분하니까 꼭 지킬 것)
새 주사위를 만들면 core/registry.py의 DICE에 등록하고, 상점에서 팔려면 SHOP에도 넣을 것

주사위는 꼭 _die()로 만들 것. 상태이상 관리자(Status)를 자동으로 붙여준다 (content/common.py)
  effects: Status보다 먼저 처리되는 효과 (보통 여기)
  post:    Status 다음에 처리되는 효과 (후퇴 빚 등이 다 반영된 최종 값을 보고 싶을 때. 예: 도약)
"""

from game.content.common import Status
from game.content.effects import (
    AbsoluteCommand,
    Aegis,
    Boost,
    Brush,
    Challenge,
    CoinOnEven,
    Covenant,
    Domination,
    Erosion,
    FateRewrite,
    Genesis,
    HighRoller,
    Hunt,
    Illusion,
    Insight,
    Judgment,
    Leap,
    Mimicry,
    Mirror,
    Oblivion,
    Plunder,
    Prophecy,
    Radiance,
    Regeneration,
    Resonance,
    Rigged,
    Shackle,
    Switch,
    TimeRewind,
    Twin,
    Wrath,
)
from game.core.effect import Effect
from game.core.state import Die, Side


def _die(
    id: str, sides: list[Side], effects: list[Effect], post: list[Effect] | None = None
) -> Die:
    return Die(id=id, sides=sides, effects=[*effects, Status(), *(post or [])])


def _plain(*values: int) -> list[Side]:
    """효과 없는 면 여러 개"""
    return [Side(v, []) for v in values]


# ── 기본 ──


def basic_d6() -> Die:
    """기본 주사위. 1~6, 효과 없음. 게임 시작 주사위"""
    return _die(id="basic_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[])


def lucky_d6() -> Die:  # 개쩌는 주사위
    return _die(
        id="lucky_d6",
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
    """빛의 신 아우렐 // 광휘: 지나치는 캐시 칸마다 +100"""
    return _die(id="god_aurel", sides=_plain(1, 2, 3, 4, 5, 6), effects=[Radiance(bonus=100)])


def god_selenea() -> Die:
    """달의 신 셀레네아 // 예언으로 다음 눈을 보고, 마음에 안 들면 달빛(200 내고 +2)"""
    return _die(
        id="god_selenea",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Prophecy(), Boost(cost=200, amount=2)],
    )


def god_erdion() -> Die:
    """생명의 신 에르디온 // 재생: 턴 시작 시 캐시 300 미만이면 +200"""
    return _die(
        id="god_erdion",
        sides=_plain(2, 2, 3, 4, 5, 5),
        effects=[Regeneration(threshold=300, amount=200)],
    )


def god_kronos() -> Die:
    """시간의 신 크로노스 // 시간 역행: 3 미만이 나오면 다시 굴림 (게임당 5회)"""
    return _die(
        id="god_kronos",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[TimeRewind(below=3, charges=5)],
    )


def god_atherion() -> Die:
    """지혜의 신 아테리온 // 통찰: 선두와 8칸 이상 차이 나면 +3"""
    return _die(
        id="god_atherion",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Insight(gap=8, bonus=3)],
    )


def god_verdis() -> Die:
    """정의의 신 베르디스 // 심판: 부자에게서 격차의 절반(최대 500)을 가져옴"""
    return _die(
        id="god_verdis",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Judgment(cap=500)],
    )


def god_lumiel() -> Die:
    """운명의 신 루미엘 // 운명 개변: 1은 6으로, 2는 5로 바뀐다"""
    return _die(
        id="god_lumiel",
        sides=[
            Side(1, [FateRewrite(to=6)]),
            Side(2, [FateRewrite(to=5)]),
            *_plain(3, 4, 5, 6),
        ],
        effects=[],
    )


# ── 악마의 주사위 (상대를 괴롭히는 쪽, 눈이 들쭉날쭉) ──


def demon_malzek() -> Die:
    """탐욕의 악마 말제크 // 약탈: 턴당 1회 상대 캐시 300 강탈"""
    return _die(
        id="demon_malzek",
        sides=_plain(1, 1, 3, 4, 6, 6),
        effects=[Plunder(amount=300)],
    )


def demon_vellos() -> Die:
    """기만의 악마 벨로스 // 환영: 눈과 실제 이동 칸 수가 다르다"""
    return _die(id="demon_vellos", sides=_plain(1, 2, 3, 4, 5, 6), effects=[Illusion()])


def demon_ragnar() -> Die:
    """분노의 악마 라그나르 // 격노: 지나치거나 멈춘 칸의 상대 캐시 -200"""
    return _die(
        id="demon_ragnar",
        sides=_plain(2, 3, 4, 5, 6, 7),
        effects=[Wrath(burn=200)],
    )


def demon_serpen() -> Die:
    """질투의 악마 세르펜 // 모방: 100 내고 상대 주사위로 굴림"""
    return _die(
        id="demon_serpen",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Mimicry(cost=100)],
    )


def demon_morgas() -> Die:
    """절망의 악마 모르가스 // 침식: 내 턴 끝날 때 최고 부자 캐시 -20%"""
    return _die(
        id="demon_morgas",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Erosion(percent=20)],
    )


def demon_azabel() -> Die:
    """오만의 악마 아자벨 // 지배: 멈춘 칸의 상대에게서 통행료 400"""
    return _die(
        id="demon_azabel",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Domination(toll=400)],
    )


def demon_necros() -> Die:
    """죽음의 악마 네크로스 // 망각: 게임당 1회, 300 내고 상대 주사위를 기본으로"""
    return _die(
        id="demon_necros",
        sides=_plain(1, 2, 3, 4, 5, 6),
        effects=[Oblivion(cost=300)],
    )


# ── 살로몬 (제단 타일에서만 얻을 수 있음) ──


def salomon() -> Die:
    """72악마의 지배자 살로몬 // 절대 명령(악마 봉인) + 계약(신·악마 보유자에게 조공)"""
    return _die(
        id="salomon",
        sides=_plain(2, 3, 4, 4, 5, 6),
        effects=[AbsoluteCommand(cost=200), Covenant(tribute=100)],
    )


# ── 굴림 패턴 주사위 ──


def echo_d6() -> Die:
    """공명의 주사위 // 같은 눈이 연속 두 번 → 선두보다 앞쪽 무작위 칸의 효과를 받는다"""
    return _die(id="echo_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[Resonance()])


def mirror_d6() -> Die:
    """거울의 주사위 // 같은 눈이 연속 두 번 → 앞쪽 무작위 칸의 효과를 반대로 받는다
    면이 1~3뿐이라 연속이 잘 나온다"""
    return _die(id="mirror_d6", sides=_plain(1, 2, 3, 1, 2, 3), effects=[Mirror()])


def genesis_d6() -> Die:
    """창세의 주사위 // 1~6이 차례대로 나오면 다른 모든 플레이어를 출발 칸으로"""
    return _die(id="genesis_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[Genesis()])


def leap_d6() -> Die:
    """도약의 주사위 // 도착할 칸에 다른 플레이어가 있으면 한 칸 더"""
    return _die(id="leap_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[], post=[Leap()])


def twin_d6() -> Die:
    """쌍둥이 주사위 // 언제나 두 번 굴려 높은 쪽. 대신 눈이 1~5"""
    return _die(id="twin_d6", sides=_plain(1, 1, 2, 3, 4, 5), effects=[Twin()])


# ── 선택 주사위 ──


def rigged_d6() -> Die:
    """조작된 주사위 // 게임당 3번, 다음 굴림을 원하는 숫자로"""
    return _die(id="rigged_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[Rigged(charges=3)])


def switch_d6() -> Die:
    """바꿔치기 주사위 // 게임당 1번, 원하는 상대와 자리 교환"""
    return _die(id="switch_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[Switch()])


def shackle_d6() -> Die:
    """족쇄의 주사위 // 턴당 1번, 200 내고 상대 한 명 다음 턴 이동 불가"""
    return _die(id="shackle_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[Shackle(cost=200)])


def duel_d6() -> Die:
    """결투가의 주사위 // 턴당 1번, 원하는 상대와 주사위 대결 (승자 3칸 전진)"""
    return _die(id="duel_d6", sides=_plain(2, 3, 3, 4, 4, 5), effects=[Challenge()])


def aegis_d6() -> Die:
    """수호의 주사위 // 매 턴 방패 충전 (불리한 효과 1회 무효)"""
    return _die(id="aegis_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[Aegis()])


# ── 모드 전용 주사위 ──


def high_roller_d6() -> Die:
    """카지노 // 하이롤러: 6이면 캐시 1.5배, 1이면 캐시 절반"""
    return _die(id="high_roller_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[HighRoller()])


def brush_d6() -> Die:
    """땅따먹기 // 붓: 지나가는 칸도 우리 팀 색으로"""
    return _die(id="brush_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[], post=[Brush()])


def hunter_d6() -> Die:
    """현상금 사냥 // 사냥꾼: 6칸 안쪽 앞의 상대를 골라 정확히 그 칸으로"""
    return _die(id="hunter_d6", sides=_plain(1, 2, 3, 4, 5, 6), effects=[Hunt()])
