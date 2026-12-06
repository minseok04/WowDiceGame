"""보드 모음

새 보드를 만들면 core/registry.py의 BOARDS에 등록할 것
0번 칸이 출발, 마지막 칸이 도착. 출발·도착 칸은 일반 칸으로 두는 걸 추천

칸 배치 규칙: 연속한 두 칸은 가로나 세로로 붙어 있어야 한다 (대각선으로 꼭짓점만 닿으면 안 됨).
check_board()로 확인할 수 있다.
"""

import functools
from collections.abc import Callable

from game.content.tiles import LADDER_PREFIX
from game.core.state import Board, Tile

# 보드 설계도에서 쓰는 한 글자 약어 → TileKind id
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
}


def _named(name: str) -> Callable[[Callable[[], Board]], Callable[[], Board]]:
    """보드 함수에 UI(메뉴)에 보일 이름을 붙인다. 예: @_named("세계 · 40칸")"""

    def wrap(make: Callable[[], Board]) -> Callable[[], Board]:
        @functools.wraps(make)
        def named() -> Board:
            board = make()
            board.name = name
            return board

        return named

    return wrap


def check_board(board: Board) -> None:
    """칸 배치 검사. 문제가 있으면 ValueError
    - 연속한 두 칸은 가로/세로로 딱 한 칸 차이 (대각선 이동 금지)
    - 같은 좌표에 칸 두 개 금지
    - 사다리는 출발·도착 칸이 아니고, 자기보다 뒤(큰 번호)의 사다리 아닌 칸으로만 이어짐"""
    tiles = board.tiles
    seen: set[tuple[int, int]] = set()
    for i, t in enumerate(tiles):
        if t.pos in seen:
            raise ValueError(f"{i}번 칸 좌표 {t.pos}가 다른 칸과 겹침")
        seen.add(t.pos)
        if i > 0:
            (x0, y0), (x1, y1) = tiles[i - 1].pos, t.pos
            if abs(x0 - x1) + abs(y0 - y1) != 1:
                raise ValueError(
                    f"{i - 1}번 {tiles[i - 1].pos} → {i}번 {t.pos}: 변으로 붙어 있지 않음"
                )
    for src, dst in ladders(board):
        if not 0 < src < dst < board.goal and dst != board.goal:
            raise ValueError(f"사다리 {src} → {dst}: 앞으로만, 출발·도착 칸 제외")
        if tiles[dst].kind.startswith(LADDER_PREFIX):
            raise ValueError(f"사다리 {src} → {dst}: 목적지가 또 사다리")


def ladders(board: Board) -> list[tuple[int, int]]:
    """보드의 사다리 목록 [(시작 칸, 목적지 칸)]. UI가 사다리를 그릴 때 쓰면 됨"""
    return [
        (i, int(t.kind.removeprefix(LADDER_PREFIX)))
        for i, t in enumerate(board.tiles)
        if t.kind.startswith(LADDER_PREFIX)
    ]


def _stair(a: tuple[int, int], b: tuple[int, int]) -> list[tuple[int, int]]:
    """a → b를 가로·세로 한 칸씩 번갈아 가는 계단으로 잇는다 (a 제외, b 포함)"""
    (x, y), (tx, ty) = a, b
    out: list[tuple[int, int]] = []
    turn = 0
    while (x, y) != (tx, ty):
        dx, dy = tx - x, ty - y
        if dx and (not dy or turn % 2 == 0):
            x += 1 if dx > 0 else -1
        else:
            y += 1 if dy > 0 else -1
        turn += 1
        out.append((x, y))
    return out


def _route(waypoints: list[tuple[int, int]], layout: str, ladder_map: dict[int, int]) -> Board:
    """경유점을 계단식으로 이어 길을 만들고, 설계도대로 칸을 채운다.
    설계도에서 H는 사다리 자리. ladder_map[칸 번호] = 목적지 칸 번호"""
    coords = [waypoints[0]]
    for w in waypoints[1:]:
        coords += _stair(coords[-1], w)
    marks = [ch for ch in layout if not ch.isspace()]
    if len(marks) != len(coords):
        raise ValueError(f"설계도 {len(marks)}칸 ≠ 경로 {len(coords)}칸")
    holes = {i for i, ch in enumerate(marks) if ch == "H"}
    if holes != set(ladder_map):
        raise ValueError(f"설계도의 H 위치 {sorted(holes)} ≠ 사다리 {sorted(ladder_map)}")
    tiles = [
        Tile(f"{LADDER_PREFIX}{ladder_map[i]}" if ch == "H" else LEGEND[ch], coords[i])
        for i, ch in enumerate(marks)
    ]
    board = Board(tiles)
    check_board(board)
    return board


def _snake(layout: str, width: int = 10) -> Board:
    """설계도 문자열을 지그재그 보드로 만든다. 공백·줄바꿈은 무시"""
    kinds = [LEGEND[ch] for ch in layout if not ch.isspace()]
    tiles: list[Tile] = []
    for i, kind in enumerate(kinds):
        row = i // width
        col = i % width if row % 2 == 0 else width - 1 - i % width
        tiles.append(Tile(kind, (col, row)))
    return Board(tiles)


def _spiral(layout: str, size: int) -> Board:
    """설계도 문자열을 size×size 바깥 테두리부터 안쪽으로 감기는 나선 보드로 만든다"""
    kinds = [LEGEND[ch] for ch in layout if not ch.isspace()]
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
@_named("운명의 길 · 기본 보드")
def basic_board() -> Board:
    tiles: list[Tile] = []
    for i in range(30):
        kind = "core:coin" if i % 5 == 4 else "core:normal"
        row = i // 10
        col = i % 10 if row % 2 == 0 else 9 - i % 10
        tiles.append(Tile(kind, (col, row)))
    return Board(tiles)


@_named("세계 · 40칸")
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


@_named("천상 · 30칸")
def wdc_heaven() -> Board:
    """천상. 30칸, 캐시와 축복이 넘치는 평화로운 보드"""
    return _snake(
        """
        . c g . b l j g c .
        t . g L c . b r g J
        . l c g . j b c g .
        """
    )


@_named("심연 · 36칸 나선")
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


@_named("질주 · 15칸")
def wdc_sprint() -> Board:
    """단판 테스트용. 15칸짜리 짧은 보드에 이벤트를 몰아넣음"""
    return _snake(". F X R M E r T C j L S J t .", width=5)


# 나선 보드 경유점 (x, y). y는 아래로 갈수록 큼. 경유점 사이는 계단식으로 자동 연결
# fmt: off
_HELIX_PATH: list[tuple[int, int]] = [
    (6, 30), (4, 30), (1, 27), (1, 25),              # 출발 → 아래 고리 왼쪽
    (4, 24), (8, 21), (10, 20), (11, 20), (11, 18),  # 아래 가닥 ↗
    (10, 18), (6, 15), (3, 14), (2, 13), (1, 13),    # 가운데 가닥 ↖
    (1, 11), (2, 10), (4, 10), (5, 9), (9, 9),       # 허리
    (10, 7), (11, 7), (11, 2), (10, 2), (10, 1),     # 위 고리 오른쪽
    (8, 1), (8, 0), (6, 0),                          # 꼭대기 → 도착
]
# fmt: on


@_named("나선(DNA) · 71칸 사다리")
def wdc_helix() -> Board:
    """나선(DNA) 보드. 71칸, 사다리 7개
    아래 가운데 출발 → 아래 고리 → 지그재그 가닥 두 번 → 허리 → 위 고리 오른쪽 → 꼭대기 가운데 도착
    오른쪽 긴 사다리(25 → 59)는 그림의 오른쪽 세로 사다리"""
    board = _route(
        waypoints=_HELIX_PATH,
        layout="""
        . H c l H F c t j c
        b T c X l c R g c M
        i c L d c H E c F b
        C H l c r g c T H c
        X b M c t l j c d F
        c H S c R g L H c b
        E c T l r c J C g M .
        """,
        ladder_map={1: 16, 4: 13, 25: 59, 31: 41, 38: 47, 51: 66, 57: 63},
    )
    # 게임 화면의 보드 영역이 가로로 넓어서(약 920×390) 세로로 긴 그림을 눕혀서 배치한다.
    # 출발이 왼쪽, 도착이 오른쪽. 90도 회전이라 가로·세로 이웃 관계는 그대로 유지된다.
    top = max(t.pos[1] for t in board.tiles)
    board.tiles = [Tile(t.kind, (top - t.pos[1], t.pos[0])) for t in board.tiles]
    check_board(board)
    return board
