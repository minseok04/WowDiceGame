"""보드 모음

새 보드를 만들면 core/registry.py의 BOARDS에 등록할 것
0번 칸이 출발, 마지막 칸이 도착. 출발·도착 칸은 일반 칸으로 두는 걸 추천
"""

from game.core.state import Board, Tile

# 보드 설계도에서 쓰는 약어 → TileKind id. 설계도는 약어를 공백으로 구분해서 쓴다
LEGEND: dict[str, str] = {
    ".": "core:normal",
    "c": "wdc:cash_normal",
    "l": "wdc:cash_lucky",
    "b": "wdc:cash_bonus",
    "J": "wdc:cash_jackpot",
    "i": "wdc:cash_invest",
    "t": "wdc:cash_treasure",
    "g": "wdc:cash_blessing",
    "d": "wdc:cash_contract",
    "F": "wdc:event_fate_dice",
    "j": "wdc:event_judgment",
    "T": "wdc:event_temptation",
    "X": "wdc:event_crossroads",
    "R": "wdc:event_time_rift",
    "C": "wdc:event_cursed_contract",
    "L": "wdc:event_lost_treasure",
    "E": "wdc:event_exchange",
    "r": "wdc:event_relic",
    "M": "wdc:event_mischief",
    "S": "wdc:salomon_altar",
    # 행동 (tiles_action.py)
    "+3": "wdc:act_forward3",
    "+5": "wdc:act_forward5",
    "-3": "wdc:act_back3",
    "-5": "wdc:act_back5",
    "R+": "wdc:act_extra_roll",
    "<<": "wdc:act_previous",
    "ST": "wdc:act_start",
    "A+": "wdc:act_all_forward",
    "A-": "wdc:act_all_back",
    "SL": "wdc:act_swap_leader",
    "SB": "wdc:act_swap_last",
    "x2": "wdc:act_double",
    "/2": "wdc:act_half",
    "hi": "wdc:act_high",
    "lo": "wdc:act_low",
    "zz": "wdc:act_freeze",
    "NU": "wdc:act_nullify",
    "P1": "wdc:act_plus",
    "RV": "wdc:act_reverse",
    "SH": "wdc:act_shield",
    "#?": "wdc:act_pick",
    "SW": "wdc:act_swap",
    "MV": "wdc:act_relocate",
    "PU": "wdc:act_push",
    "BI": "wdc:act_bind",
    "DU": "wdc:act_duel",
    # 카지노 (tiles_casino.py)
    "GB": "wdc:casino_gamble",
    "RO": "wdc:casino_roulette",
    "SM": "wdc:casino_slot",
    "BJ": "wdc:casino_blackjack",
    "CP": "wdc:casino_chips",
    "TX": "wdc:casino_tax",
    "PI": "wdc:casino_pot_in",
    "PO": "wdc:casino_jackpot",
    "AI": "wdc:casino_all_in",
    # 모드 (tiles_mode.py)
    "PB": "wdc:paint_bomb",
    "PR": "wdc:paint_road",
    "BL": "wdc:paint_bleach",
    "TM": "wdc:team_rally",
    "HU": "wdc:hunt_chase",
    "TK": "wdc:hunt_tracker",
}


def _kinds(layout: str) -> list[str]:
    return [LEGEND[tok] for tok in layout.split()]


def _snake(layout: str, width: int = 10) -> Board:
    """설계도 문자열을 지그재그 보드로 만든다"""
    kinds = _kinds(layout)
    tiles: list[Tile] = []
    for i, kind in enumerate(kinds):
        row = i // width
        col = i % width if row % 2 == 0 else width - 1 - i % width
        tiles.append(Tile(kind, (col, row)))
    return Board(tiles)


def _spiral(layout: str, size: int) -> Board:
    """설계도 문자열을 size×size 바깥 테두리부터 안쪽으로 감기는 나선 보드로 만든다"""
    kinds = _kinds(layout)
    coords: list[tuple[int, int]] = []
    top, left, bottom, right = 0, 0, size - 1, size - 1
    while top <= bottom and left <= right:
        coords += [(c, top) for c in range(left, right + 1)]
        coords += [(right, r) for r in range(top + 1, bottom + 1)]
        if top < bottom:
            coords += [(c, bottom) for c in range(right - 1, left - 1, -1)]
        if left < right:
            coords += [(left, r) for r in range(bottom - 1, top, -1)]
        top, left, bottom, right = top + 1, left + 1, bottom - 1, right - 1
    if len(kinds) > len(coords):
        raise ValueError(f"칸 {len(kinds)}개는 {size}×{size} 나선에 안 들어감")
    return Board([Tile(kind, coords[i]) for i, kind in enumerate(kinds)])


# 예시 보드
def basic_board() -> Board:
    tiles: list[Tile] = []
    for i in range(30):
        kind = "core:coin" if i % 5 == 4 else "core:normal"
        row = i // 10
        col = i % 10 if row % 2 == 0 else 9 - i % 10
        tiles.append(Tile(kind, (col, row)))
    return Board(tiles)


def wdc_world() -> Board:
    """WDC 기본 보드. 40칸, 캐시와 이벤트가 골고루. 중반에 살로몬의 제단"""
    return _snake(
        """
        . c F l . c j b i .
        . X c t M . c r R L
        . c T S . b E c d .
        J F . C l c M X g .
        """
    )


def wdc_heaven() -> Board:
    """천상. 30칸, 캐시와 축복이 넘치는 평화로운 보드"""
    return _snake(
        """
        . c g . b l j g c .
        t . g L c . b r g J
        . l c g . j b c g .
        """
    )


def wdc_abyss() -> Board:
    """심연. 36칸 나선(6×6), 계약과 유혹, 장난투성이. 정중앙 직전에 살로몬의 제단"""
    return _spiral(
        """
        . T d M C . d F
        T E . M d C R .
        T M d E C F . d
        X M d . S J r .
        L C . .
        """,
        size=6,
    )


def wdc_sprint() -> Board:
    """단판 테스트용. 15칸짜리 짧은 보드에 이벤트를 몰아넣음"""
    return _snake(". F X R M E r T C j L S J t .", width=5)


# ── 모드별 보드 (content/modes.py) ──


def wdc_classic() -> Board:
    """기본 모드. 40칸, 전진·후퇴·교환·선택권이 골고루"""
    return _snake(
        """
        .  +3 c  x2 -3 #? R+ l  SW .
        hi BI SH /2 SL c  DU +5 zz P1
        .  MV A+ lo NU b  PU <<  RV SB
        F  -5 c  A- SW X  ST t  +3 .
        """
    )


def casino_royale() -> Board:
    """카지노 모드. 6×6 나선 36칸. 가장 부자인 사람이 이긴다"""
    return _spiral(
        """
        .  CP GB RO PI SM BJ TX CP
        AI c  RO PI GB SH BJ SM l
        PO CP TX GB #? RO PI BJ AI
        SM J  PO .  .  .  .  .  .
        """,
        size=6,
    )


def territory() -> Board:
    """땅따먹기 모드. 40칸, 2대2. 더 많은 칸을 칠한 팀이 이긴다"""
    return _snake(
        """
        .  .  PB .  zz PR .  BL TM .
        +3 .  -3 PB .  SW BL .  PR .
        TM .  x2 .  PB .  BI .  BL .
        PR .  /2 TM .  PB -3 .  BL .
        """
    )


def museum() -> Board:
    """수집가 모드. 50칸, 거의 모든 종류의 칸이 하나씩. 서로 다른 칸을 가장 많이 밟은 사람이 이긴다"""
    return _snake(
        """
        .  c  +3 l  x2 F  -3 b  #? j
        R+ T  SW i  hi X  BI t  SH R
        DU g  /2 C  SL L  MV E  P1 r
        lo M  NU d  A+ GB PU RO zz SM
        SB BJ +5 CP A- PO -5 J  <<  .
        """
    )


def hunting_ground() -> Board:
    """현상금 사냥 모드. 6×6 나선 36칸. 상대가 있는 칸에 멈추면 현상금"""
    return _spiral(
        """
        .  TK c  HU PU zz TK SW HU
        c  BI .  TK DU HU .  MV c
        HU TK SL .  BI HU PU c  TK
        HU .  DU SW .  .  .  .  .
        """,
        size=6,
    )
