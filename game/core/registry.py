from collections.abc import Callable

from game.content import boards, dice, tiles
from game.core.effect import TileKind
from game.core.state import Board, Die

DICE: dict[str, Callable[[], Die]] = {
    "basic_d6": dice.basic_d6,
    "lucky_d6": dice.lucky_d6,
    # 신
    "god_aurel": dice.god_aurel,
    "god_selenea": dice.god_selenea,
    "god_erdion": dice.god_erdion,
    "god_kronos": dice.god_kronos,
    "god_atherion": dice.god_atherion,
    "god_verdis": dice.god_verdis,
    "god_lumiel": dice.god_lumiel,
    # 악마
    "demon_malzek": dice.demon_malzek,
    "demon_vellos": dice.demon_vellos,
    "demon_ragnar": dice.demon_ragnar,
    "demon_serpen": dice.demon_serpen,
    "demon_morgas": dice.demon_morgas,
    "demon_azabel": dice.demon_azabel,
    "demon_necros": dice.demon_necros,
    # 살로몬 (상점에 없음. 살로몬의 제단 타일로만 획득)
    "salomon": dice.salomon,
}

BOARDS: dict[str, Callable[[], Board]] = {
    "basic": boards.basic_board,
    "wdc_world": boards.wdc_world,
    "wdc_heaven": boards.wdc_heaven,
    "wdc_abyss": boards.wdc_abyss,
    "wdc_sprint": boards.wdc_sprint,
    "wdc_helix": boards.wdc_helix,
}

_TILE_CLASSES: list[type[TileKind]] = [
    tiles.NormalTile,
    tiles.CoinTile,
    # 캐시
    tiles.CashNormal,
    tiles.CashLucky,
    tiles.CashBonus,
    tiles.CashJackpot,
    tiles.CashInvest,
    tiles.CashTreasure,
    tiles.CashBlessing,
    tiles.CashDemonContract,
    # 이벤트
    tiles.EventFateDice,
    tiles.EventJudgment,
    tiles.EventTemptation,
    tiles.EventCrossroads,
    tiles.EventTimeRift,
    tiles.EventCursedContract,
    tiles.EventLostTreasure,
    tiles.EventExchange,
    tiles.EventRelic,
    tiles.EventMischief,
    # 특수
    tiles.SalomonAltar,
]

TILE_KINDS: dict[str, TileKind] = {cls.id: cls() for cls in _TILE_CLASSES}

# 사다리 칸은 보드마다 목적지가 달라서 보드를 훑어 자동 등록 (id: wdc:ladder>목적지)
for _make_board in BOARDS.values():
    for _tile in _make_board().tiles:
        if _tile.kind.startswith(tiles.LADDER_PREFIX) and _tile.kind not in TILE_KINDS:
            TILE_KINDS[_tile.kind] = tiles.Ladder.from_kind(_tile.kind)

SHOP: dict[str, int] = {
    "lucky_d6": 5,
    "god_aurel": 6,
    "god_selenea": 7,
    "god_erdion": 5,
    "god_kronos": 8,
    "god_atherion": 6,
    "god_verdis": 8,
    "god_lumiel": 9,
    "demon_malzek": 8,
    "demon_vellos": 6,
    "demon_ragnar": 7,
    "demon_serpen": 6,
    "demon_morgas": 7,
    "demon_azabel": 8,
    "demon_necros": 9,
}
"""상점에서 파는 주사위 id → 가격"""
