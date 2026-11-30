from collections.abc import Callable

from game.content import boards, dice, tiles, tiles_action, tiles_casino, tiles_mode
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
    # 굴림 패턴
    "echo_d6": dice.echo_d6,
    "mirror_d6": dice.mirror_d6,
    "genesis_d6": dice.genesis_d6,
    "leap_d6": dice.leap_d6,
    "twin_d6": dice.twin_d6,
    # 선택
    "rigged_d6": dice.rigged_d6,
    "switch_d6": dice.switch_d6,
    "shackle_d6": dice.shackle_d6,
    "duel_d6": dice.duel_d6,
    "aegis_d6": dice.aegis_d6,
    # 모드 전용
    "high_roller_d6": dice.high_roller_d6,
    "brush_d6": dice.brush_d6,
    "hunter_d6": dice.hunter_d6,
}

BOARDS: dict[str, Callable[[], Board]] = {
    "basic": boards.basic_board,
    "wdc_world": boards.wdc_world,
    "wdc_heaven": boards.wdc_heaven,
    "wdc_abyss": boards.wdc_abyss,
    "wdc_sprint": boards.wdc_sprint,
    # 모드별 (content/modes.py)
    "wdc_classic": boards.wdc_classic,
    "casino_royale": boards.casino_royale,
    "territory": boards.territory,
    "museum": boards.museum,
    "hunting_ground": boards.hunting_ground,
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
    # 행동
    tiles_action.Forward3,
    tiles_action.Forward5,
    tiles_action.Back3,
    tiles_action.Back5,
    tiles_action.ExtraRoll,
    tiles_action.PreviousPosition,
    tiles_action.BackToStart,
    tiles_action.AllForward2,
    tiles_action.AllBack2,
    tiles_action.SwapLeader,
    tiles_action.SwapLast,
    tiles_action.Double,
    tiles_action.Half,
    tiles_action.Advantage,
    tiles_action.Disadvantage,
    tiles_action.Freeze,
    tiles_action.Nullify,
    tiles_action.PlusTwoTurns,
    tiles_action.ReverseDirection,
    tiles_action.Shield,
    tiles_action.PickNumber,
    tiles_action.SwapChoice,
    tiles_action.RelocateChoice,
    tiles_action.PushChoice,
    tiles_action.BindChoice,
    tiles_action.DuelChoice,
    # 카지노
    tiles_casino.GambleDice,
    tiles_casino.Roulette,
    tiles_casino.SlotMachine,
    tiles_casino.Blackjack,
    tiles_casino.Chips,
    tiles_casino.HouseTax,
    tiles_casino.PotIn,
    tiles_casino.Jackpot,
    tiles_casino.AllIn,
    # 모드
    tiles_mode.PaintBomb,
    tiles_mode.PaintRoad,
    tiles_mode.Bleach,
    tiles_mode.TeamRally,
    tiles_mode.Chase,
    tiles_mode.Tracker,
]

TILE_KINDS: dict[str, TileKind] = {cls.id: cls() for cls in _TILE_CLASSES}

SHOP: dict[str, int] = {
    "lucky_d6": 5,
    "god_aurel": 800,
    "god_selenea": 900,
    "god_erdion": 700,
    "god_kronos": 1000,
    "god_atherion": 800,
    "god_verdis": 1000,
    "god_lumiel": 1200,
    "demon_malzek": 1000,
    "demon_vellos": 700,
    "demon_ragnar": 900,
    "demon_serpen": 800,
    "demon_morgas": 900,
    "demon_azabel": 1000,
    "demon_necros": 1200,
    "echo_d6": 500,
    "mirror_d6": 400,
    "genesis_d6": 600,
    "leap_d6": 400,
    "twin_d6": 700,
    "rigged_d6": 800,
    "switch_d6": 600,
    "shackle_d6": 700,
    "duel_d6": 500,
    "aegis_d6": 600,
    "high_roller_d6": 500,
    "brush_d6": 600,
    "hunter_d6": 600,
}
"""상점에서 파는 주사위 id → 가격"""
