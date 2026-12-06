"""Pygame presentation layer. Game rules remain in game.core."""

from __future__ import annotations

import functools
import math
import random
from typing import Protocol

import pygame as pg

from game.core.actions import Action, Buy, EndTurn, RollDice, UseActive
from game.core.effect import Effect
from game.core.game import Game, IllegalAction
from game.core.log import LogEntry
from game.core.registry import DICE, SHOP, TILE_KINDS
from game.core.state import Player

W, H = 1440, 960
BG = "#141620"
PANEL = "#211e2a"
INK = "#ede4d3"
MUTED = "#b9afbd"
GOLD = "#d6b66b"
PURPLE = "#51446e"
COLORS = ["#82b9dd", "#cc677e", "#b7a0e2", "#e4c687"]

TEAM_COLORS: dict[str, tuple[int, int, int]] = {"red": (220, 75, 85), "blue": (75, 130, 230)}
TEAM_NAMES: dict[str, str] = {"red": "빨강팀", "blue": "파랑팀"}
ZONE_COLOR = "#f5cd5f"
ZONE_REVERSE = "#b96ef0"


class Transport(Protocol):
    my_pid: str

    def send(self, action: Action) -> None: ...
    def receive(self) -> list[Action]: ...


@functools.cache
def die_name(die_id: str) -> str:
    """주사위 이름 (콘텐츠의 Die.name)"""
    make = DICE.get(die_id)
    return (make().name if make else "") or die_id


@functools.cache
def _effect_names() -> dict[str, str]:
    """효과 id → 이름. 주사위 효과와 플레이어 상태 효과를 모두 모은다"""
    names: dict[str, str] = {}
    stack: list[type[Effect]] = [Effect]
    while stack:  # 불러온 모든 Effect 하위 클래스
        cls = stack.pop()
        if cls.id and cls.name:
            names[cls.id] = cls.name
        stack += cls.__subclasses__()
    return names


def effect_name(effect_id: str) -> str:
    return _effect_names().get(effect_id, effect_id)


_SHOWN_WHEN_HIDDEN = {"turn_start", "rolled", "moved", "bought", "die_replaced", "used", "win"}
"""벨로스의 환영을 가진 상대의 기록 중 다른 플레이어 화면에 보여주는 것 (나머지는 위치가 드러나서 숨김)"""

_YES_NO = {
    "accepted": ("계약 수락", "계약 거절"),
    "passed": ("심판 통과", "심판 실패"),
    "paid": ("지불", "낼 돈이 없음"),
    "appeared": ("살로몬 강림", "자격 부족"),
}
_WORDS = {
    "left": "왼쪽 길",
    "right": "오른쪽 길",
    "move": "한 번 더 이동",
    "rest": "아무 일도 없음",
    "blessing": "축복",
    "time": "시간",
    "judgment": "심판",
    "erosion": "침식",
}


def event_text(d: dict[str, int | str], names: dict[str, str]) -> str:
    """콘텐츠 칸의 event 로그를 한 줄로. 예: 운명의 주사위 · 눈 5"""
    kind = str(d.get("event", ""))
    tk = TILE_KINDS.get(kind)
    parts = [tk.name if tk is not None and tk.name else kind]
    for key, value in d.items():
        if key == "event":
            continue
        if key in _YES_NO:
            parts.append(_YES_NO[key][0 if int(value) else 1])
        elif str(value) in _WORDS:
            parts.append(_WORDS[str(value)])
        elif key in ("roll", "mine"):
            parts.append(f"눈 {value}")
        elif key in ("amount", "bet", "result"):
            parts.append(f"{value} CASH")
        elif key == "dest":
            parts.append(f"{value}번 칸으로")
        elif key == "steps":
            parts.append(f"{value}칸")
        elif key in ("other", "victim", "receiver"):
            parts.append(names.get(str(value), str(value)))
        elif isinstance(value, str) and value:
            parts.append(value)
    return " · ".join(parts)


def action_label(game: Game, action: Action) -> str:
    if isinstance(action, RollDice):
        return "주사위 굴리기"
    if isinstance(action, EndTurn):
        return "턴 종료"
    if isinstance(action, Buy):
        return f"{die_name(action.die_id)} 구매 / {SHOP[action.die_id]} CASH"
    if isinstance(action, UseActive):
        effect = game.current_player().all_effects()[action.effect_index]
        nick = {p.pid: p.nickname for p in game.players}
        if action.target is None:
            return f"{effect.name} 사용"
        if str(action.target) in nick:
            return f"{effect.name} > {nick[str(action.target)]}"
        return f"{effect.name} · {action.target}"  # 선택지 (예: 악마의 유혹 · 수락)
    return str(action)


def _tile_visual(kind: str) -> tuple[tuple[int, int, int], str]:
    """칸 배경색과 칸 위 글자 (콘텐츠의 TileKind.color / label)"""
    tk = TILE_KINDS.get(kind)
    if tk is None:
        return (45, 44, 58), kind.split(":")[-1]
    return tk.color, tk.label


def _tile_tooltip(kind: str) -> tuple[str, str]:
    """툴팁 제목과 설명 (콘텐츠의 TileKind.name / desc)"""
    tk = TILE_KINDS.get(kind)
    if tk is None:
        return kind, "특수 칸입니다."
    return tk.name or kind, tk.desc or "특수 효과가 발동하는 칸입니다."


def _wrap(font: pg.font.Font, text: str, max_w: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if font.size(cur + ch)[0] <= max_w:
            cur += ch
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


class Screen:
    def __init__(self, game: Game, net: Transport) -> None:
        pg.init()
        self.window = pg.display.set_mode((1200, 800), pg.RESIZABLE)
        pg.display.set_caption("WowDiceGame | 운명의 길")
        self.canvas = pg.Surface((W, H))
        self.clock = pg.time.Clock()
        self.game, self.net = game, net
        self.fonts: dict[tuple[int, bool], pg.font.Font] = {}
        self.waiting = False
        self.log_index = 0
        self.face = 0
        self.value: int | None = None
        self.roll_until = 0
        self.visual_rng = random.Random()
        # 벨로스의 환영: 상대 화면에서만 말을 가짜 위치에 그린다 (게임 상태는 그대로, 보이는 것만)
        self.fake_offset: dict[str, int] = {}
        """pid → (보이는 위치 - 실제 위치)"""
        self.fake_roll: set[str] = set()
        self.frozen_coins: dict[str, int] = {}
        """pid → 상대 화면에 멈춰 보이는 CASH (벨로스를 쥔 순간의 값)"""
        """방금 숨겨진 굴림을 한 pid. 다음 이동을 가짜 칸 수로 보여준다"""
        self.messages: list[str] = []
        self.buttons: list[tuple[pg.Rect, Action]] = []
        self.error = ""
        self.offset = 0

        # 특수 보드 및 연출 상태
        self.tile_kinds = [t.kind for t in game.board.tiles]
        self.zone: tuple[int, int, bool] | None = None
        self.teams: dict[str, str] = {}
        self.paint: dict[int, str] = {}
        self.salomon_msg = ""
        self.salomon_until = 0
        self.tile_rects: list[pg.Rect] = []

    def _font(self, size: int, bold: bool = False) -> pg.font.Font:
        key = (size, bold)
        if key not in self.fonts:
            self.fonts[key] = pg.font.SysFont(
                "batang,applemyungjo,nanum myeongjo,noto serif cjk kr,unbatang,malgungothic"
                if size >= 30
                else "malgungothic,applegothic,nanumgothic,noto sans cjk kr,undotum",
                size,
                bold=bold,
            )
        return self.fonts[key]

    def text(
        self,
        text: str,
        x: int,
        y: int,
        size: int = 20,
        color: str | tuple[int, int, int] = INK,
        bold: bool = False,
        center: bool = False,
        max_width: int = 0,
    ) -> None:
        font = self._font(size, bold)
        if max_width:
            while text and font.size(text)[0] > max_width:
                text = text[:-1]
        img = font.render(text, True, color)
        self.canvas.blit(img, img.get_rect(center=(x, y)) if center else (x, y))

    def heading(self, text: str, x: int, y: int, size: int = 20) -> None:
        self.text(" ".join(text) if text.isascii() else text, x, y, size, GOLD)

    def box(
        self,
        rect: tuple[int, int, int, int] | pg.Rect,
        color: str | tuple[int, int, int] = PANEL,
        border: str | tuple[int, int, int] = "#756044",
        radius: int = 5,
        width: int = 1,
    ) -> None:
        pg.draw.rect(self.canvas, color, rect, border_radius=radius)
        pg.draw.rect(self.canvas, border, rect, width, border_radius=radius)

    def shown_pos(self, p: Player) -> int:
        """화면에 그릴 위치. 벨로스를 가진 상대는 가짜 위치, 그 밖에는 실제 위치.
        벨로스를 놓거나 게임이 끝나면 실제 위치로 돌아온다"""
        if not self._hidden_roll(p.pid) or self.game.winner is not None:
            self.fake_offset.pop(p.pid, None)
            return p.pos
        shown = p.pos + self.fake_offset.get(p.pid, 0)
        return max(0, min(self.game.board.goal - 1, shown))

    def shown_coins(self, p: Player) -> int:
        """화면에 보일 CASH. 벨로스를 가진 상대는 벨로스를 쥔 순간의 값에서 멈춰 보인다"""
        if not self._hidden_roll(p.pid) or self.game.winner is not None:
            self.frozen_coins.pop(p.pid, None)
            return p.coins
        return self.frozen_coins.setdefault(p.pid, p.coins)

    def _die_ability(self, entry: LogEntry) -> bool:
        """used 기록이 주사위 능력이면 True (칸에서 받은 선택지·유물이면 False)"""
        roller = next((p for p in self.game.players if p.pid == entry.pid), None)
        return roller is not None and any(
            e.id == entry.data.get("effect") for e in roller.die.effects
        )

    def _hidden_roll(self, pid: str | None) -> bool:
        """벨로스의 환영을 가진 상대의 굴림이면 True (이동 칸 수를 숨긴다)"""
        roller = next((p for p in self.game.players if p.pid == pid), None)
        return (
            roller is not None
            and pid != self.net.my_pid
            and any(e.id == "wdc:illusion" for e in roller.die.effects)
        )

    def collect_logs(self) -> None:
        names = {p.pid: p.nickname for p in self.game.players}
        for entry in self.game.log[self.log_index :]:
            d = entry.data
            name = names.get(entry.pid or "", "")
            k = entry.kind
            if k == "illusion_roll":  # 벨로스로 굴린 굴림: 그 시점 기준으로 숨긴다
                if entry.pid != self.net.my_pid:
                    self.fake_roll.add(entry.pid or "")
                continue
            if k == "rolled":
                self.face, self.value = int(d["face"]), int(d["value"])
                self.roll_until = pg.time.get_ticks() + 650 if self.log_index else 0
                if entry.pid in self.fake_roll:  # 벨로스의 환영: 상대에게는 이동 칸 수를 숨긴다
                    self.value = None
                    msg = f"주사위 {self.face} / 이동값 ?"
                else:
                    msg = f"주사위 {self.face} / 이동값 {self.value}"
            elif k == "moved" and (entry.pid in self.fake_roll or self._hidden_roll(entry.pid)):
                # 벨로스를 가진 상대의 이동(굴림·사다리·순간이동 모두): 실제와 다른 칸 수만큼 움직인 것처럼
                self.fake_roll.discard(entry.pid or "")
                real = int(d["end"]) - int(d["start"])
                fake = self.visual_rng.choice([n for n in range(1, 8) if n != real])
                pid = entry.pid or ""
                self.fake_offset[pid] = self.fake_offset.get(pid, 0) + fake - real
                msg = "어딘가로 이동했다"
            elif k == "moved":
                msg = f"{d['start']}번 → {d['end']}번 칸"
            elif k == "coins":
                msg = f"CASH {int(d['delta']):+d} (잔액 {d['total']})"
            elif k == "turn_end":
                self.fake_roll.discard(entry.pid or "")
                continue
            elif k == "turn_start":
                msg = "턴 시작"
            elif k == "bought":
                msg = f"{die_name(str(d['die']))} 구매"
            elif k == "used":
                msg = f"{effect_name(str(d['effect']))} 사용"
            elif k == "die_replaced":
                msg = f"주사위가 {die_name(str(d['die']))}(으)로 바뀜"
            elif k == "event":
                if self._hidden_roll(entry.pid):  # 위치가 드러나는 값은 빼고
                    d = {key: v for key, v in d.items() if key not in ("dest", "steps")}
                msg = event_text(d, names)
            elif k == "talent":
                msg = f"{effect_name(str(d['talent']))} 발동"
                if d.get("exempt"):
                    msg += " (악마의 주사위라 면제)"
                if "victim" in d:
                    msg += f" → {names.get(str(d['victim']), d['victim'])}"
            elif k == "chose":
                msg = f"{effect_name(str(d['effect']))} · {d['choice']}"
            elif k == "status_added":
                msg = f"상태 효과: {effect_name(str(d['effect']))}"
            elif k == "prophecy":  # 예언 결과는 쓴 사람에게만
                if entry.pid != self.net.my_pid:
                    continue  # 상대에게는 "예언 사용"만 보인다
                msg = f"예언: 다음 굴림은 {d['value']}칸 (눈 {d['face']})"
            elif k in ("time_rewind", "fate_rewrite"):
                title = "시간 역행" if k == "time_rewind" else "운명 개변"
                msg = f"{title}: {d['before']} → {d['after']}"
            elif k == "mimicry":
                src = names.get(str(d["source"]), d["source"])
                msg = f"모방: {src}의 주사위로 {d['after']}"
            elif k == "win":
                msg = "승리!"
            elif k == "tile_changed":
                idx = int(d.get("tile", -1))
                if 0 <= idx < len(self.tile_kinds):
                    self.tile_kinds[idx] = str(d.get("kind", self.tile_kinds[idx]))
                msg = f"{idx}번 칸 속성 변화"
            elif k == "zone_set":
                s, e = int(d.get("start", 0)), int(d.get("end", 0))
                rev = int(d.get("reverse", 0)) == 1
                self.zone = (s, e, rev)
                msg = f"{s}~{e}번 구역 지정" + (" (반전)" if rev else "")
            elif k == "zone_clear":
                self.zone = None
                msg = "특수 구역 해제"
            elif k == "team":
                if entry.pid:
                    self.teams[entry.pid] = str(d.get("team", ""))
                continue
            elif k == "paint":
                idx = int(d.get("tile", -1))
                team = str(d.get("team", ""))
                self.paint[idx] = team
                msg = f"{idx}번 칸 점령 ({TEAM_NAMES.get(team, team)})"
            elif k == "salomon" and self._hidden_roll(entry.pid):
                continue  # 벨로스를 가진 상대: 제단 위치가 드러나니 연출도 숨긴다
            elif k == "salomon":
                self.salomon_msg = str(d.get("desc", "72악마의 지배자, 살로몬이 강림했습니다!"))
                self.salomon_until = pg.time.get_ticks() + 2600 if self.log_index else 0
                msg = f"[살로몬] {self.salomon_msg}"
            else:
                continue
            if self._hidden_roll(entry.pid) and (
                k not in _SHOWN_WHEN_HIDDEN or (k == "used" and not self._die_ability(entry))
            ):
                continue  # 벨로스를 가진 상대: 위치가 드러나는 메시지(캐시, 칸 효과·선택지 등)는 숨긴다
            self.messages.append(f"{name}: {msg}" if name else msg)
        self.log_index = len(self.game.log)
        self.messages = self.messages[-50:]

    def board(self, mouse: tuple[int, int]) -> int | None:
        g = self.game
        self.box((38, 134, 982, 526), "#151620", "#81704e", 9)
        self.heading("운명의 길", 66, 158, 24)

        if self.teams:
            red_cnt = sum(1 for t in self.paint.values() if t == "red")
            blue_cnt = sum(1 for t in self.paint.values() if t == "blue")
            self.text(f"빨강팀 {red_cnt}칸  VS  파랑팀 {blue_cnt}칸", 440, 159, 19, GOLD)

        phase = "굴리는 중" if pg.time.get_ticks() < self.roll_until else "대기"
        self.text(f"TURN {g.turn:02d}  /  {phase}", 795, 159, 20, MUTED)

        cx, cy = 529, 398
        for radius in (185, 204, 211):
            pg.draw.circle(self.canvas, "#302b2b", (cx, cy), radius, 2)
        for angle in (-90, 90):
            points = [
                (
                    cx + int(204 * math.cos(math.radians(angle + k * 120))),
                    cy + int(204 * math.sin(math.radians(angle + k * 120))),
                )
                for k in range(3)
            ]
            pg.draw.polygon(self.canvas, "#302b2b", points, 2)

        tiles = g.board.tiles
        xs = [t.pos[0] for t in tiles]
        ys = [t.pos[1] for t in tiles]
        cols, rows = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        dx, dy = min(92, 920 // cols), min(136, 390 // rows)
        tw, th = dx - 6, min(98, dy - 10)
        small = min(tw, th) < 48  # 칸이 많은 보드(나선 71칸 등): 번호만 작게, 글자·아이콘 생략
        centers = [
            (
                529 + (2 * (t.pos[0] - min(xs)) - cols + 1) * dx // 2,
                398 + (2 * (t.pos[1] - min(ys)) - rows + 1) * dy // 2,
            )
            for t in tiles
        ]
        if len(centers) > 1:
            pg.draw.lines(self.canvas, "#786544", False, centers, 3 if small else 6)

        self.tile_rects = []
        hovered: int | None = None

        for i, (_tile, (x, y)) in enumerate(zip(tiles, centers)):
            kind = self.tile_kinds[i]
            coin = kind == "core:coin"
            start, end = i == 0, i == g.board.goal

            base_rgb, label = _tile_visual(kind)
            if start:
                base_rgb = (53, 73, 84)
            elif end:
                base_rgb = (89, 76, 51)

            if i in self.paint and self.paint[i] in TEAM_COLORS:
                tr, tg, tb = TEAM_COLORS[self.paint[i]]
                base_rgb = (
                    (base_rgb[0] + tr) // 2,
                    (base_rgb[1] + tg) // 2,
                    (base_rgb[2] + tb) // 2,
                )

            r = pg.Rect(x - tw // 2, y - th // 2, tw, th)
            self.tile_rects.append(r)
            is_hover = r.collidepoint(mouse)
            if is_hover:
                hovered = i
                base_rgb = (
                    min(255, base_rgb[0] + 24),
                    min(255, base_rgb[1] + 24),
                    min(255, base_rgb[2] + 24),
                )

            edge: str | tuple[int, int, int] = "#bda267" if (coin or end) else "#77717e"
            border_w = 1
            if self.zone is not None and self.zone[0] <= i <= self.zone[1]:
                edge = ZONE_REVERSE if self.zone[2] else ZONE_COLOR
                border_w = 2
            if is_hover:
                edge = "#f3d999"
                border_w = 2

            self.box(r, base_rgb, edge, 3 if small else 6, border_w)
            if small:
                self.text(
                    "출발" if start else "도착" if end else str(i), x, y, 11, INK, center=True
                )
            else:
                pg.draw.line(self.canvas, edge, (r.x + 7, r.y + 2), (r.right - 7, r.y + 2))
                self.text(
                    "출발" if start else "도착" if end else str(i),
                    x,
                    r.y + 20,
                    17,
                    INK,
                    center=True,
                )

            sy = y + 9
            if small:
                pass  # 칸 이름은 마우스를 올리면 툴팁으로 보인다
            elif coin and not end:
                pg.draw.circle(self.canvas, GOLD, (x, sy), 13, 2)
                for k in range(8):
                    a = k * math.pi / 4
                    pg.draw.line(
                        self.canvas,
                        GOLD,
                        (x + int(20 * math.cos(a)), sy + int(20 * math.sin(a))),
                        (x + int(25 * math.cos(a)), sy + int(25 * math.sin(a))),
                        2,
                    )
            elif not start and not end and kind != "core:normal" and label:
                self.text(label[:5], x, sy + 2, 14, GOLD, bold=True, center=True)
            elif not start:
                pg.draw.polygon(
                    self.canvas,
                    "#8e8799",
                    [(x, sy - 14), (x + 11, sy), (x, sy + 14), (x - 11, sy)],
                    2,
                )

            occupants = [j for j, p in enumerate(g.players) if self.shown_pos(p) == i]
            for k, j in enumerate(occupants):
                if small:  # 칸 네 귀퉁이에 작은 말
                    px, py = x + (2 * (k % 2) - 1) * 7, y + (2 * (k // 2) - 1) * 7
                    outer, inner = 6, 5
                else:
                    px = x + (2 * (k % 2) - 1) * 13 if len(occupants) > 1 else x
                    py = y + 19 + (k // 2) * 19 if len(occupants) > 2 else y + 18
                    outer, inner = 11, 9
                pg.draw.circle(self.canvas, "#171620", (px, py), outer)
                pg.draw.circle(self.canvas, COLORS[j % 4], (px, py), inner)
                pid = g.players[j].pid
                ring = TEAM_COLORS.get(self.teams.get(pid, ""), (237, 228, 211))
                pg.draw.circle(self.canvas, ring, (px, py), inner, 2 if pid in self.teams else 1)

        self.text("칸에 마우스를 올리면 칸 이름과 효과가 보여요", 68, 620, 18, MUTED)
        if self.zone is not None:
            z_txt = f"◆ 구역 활성화 ({self.zone[0]}~{self.zone[1]}번" + (
                " / 반전)" if self.zone[2] else ")"
            )
            self.text(z_txt, 450, 620, 18, ZONE_REVERSE if self.zone[2] else ZONE_COLOR)
        return hovered

    def draw_tooltip(self, idx: int, mouse: tuple[int, int]) -> None:
        kind = self.tile_kinds[idx]
        if idx == 0:
            title, desc = "출발 지점 (START)", "모든 플레이어가 여정을 시작하는 칸입니다."
        elif idx == self.game.board.goal:
            title, desc = "도착 지점 (GOAL)", "이 칸에 도달하면 승리 조건이 판정됩니다."
        else:
            title, desc = _tile_tooltip(kind)

        extras: list[tuple[str, str | tuple[int, int, int]]] = []
        if idx in self.paint and self.paint[idx] in TEAM_NAMES:
            tk = self.paint[idx]
            extras.append((f"■ 점령 팀: {TEAM_NAMES[tk]}", TEAM_COLORS[tk]))
        if self.zone is not None and self.zone[0] <= idx <= self.zone[1]:
            is_rev = self.zone[2]
            extras.append(
                (
                    "◆ 구역 효과 반전 적용 중!" if is_rev else "◆ 특수 구역 지정됨",
                    ZONE_REVERSE if is_rev else ZONE_COLOR,
                )
            )

        font = self._font(16)
        box_w = 290
        wrapped = _wrap(font, desc, box_w - 28)
        box_h = 46 + len(wrapped) * 22 + len(extras) * 22
        tx = min(mouse[0] + 16, W - box_w - 24)
        ty = max(24, mouse[1] - box_h - 12)

        self.box((tx, ty, box_w, box_h), "#191824", GOLD, 8, 2)
        self.text(f"[{idx}번 칸] {title}", tx + 14, ty + 10, 17, GOLD, bold=True)
        cy = ty + 36
        for line in wrapped:
            self.text(line, tx + 14, cy, 16, INK)
            cy += 22
        for ext_txt, ext_col in extras:
            self.text(ext_txt, tx + 14, cy, 16, ext_col)
            cy += 22

    def draw(self, mouse: tuple[int, int]) -> None:
        g = self.game
        for y in range(H):
            pg.draw.line(
                self.canvas, (21 + y * 5 // H, 23 - y * 6 // H, 37 - y * 5 // H), (0, y), (W, y)
            )
        pg.draw.rect(self.canvas, "#a88a50", (14, 14, W - 28, H - 28), 2, border_radius=10)
        self.text("WowDiceGame", W // 2, 53, 46, GOLD, True, True)
        self.text("T H E   D I V I N E   C O V E N A N T", W // 2, 100, 17, "#c5b18c", center=True)
        for x1, x2 in ((46, 480), (960, 1394)):
            pg.draw.line(self.canvas, "#a88a50", (x1, 109), (x2, 109), 2)

        hovered_tile = self.board(mouse)

        self.box((1042, 134, 360, 526), "#1e1c28", "#81704e", 9)
        self.heading("PLAYERS", 1070, 158, 22)
        for i, p in enumerate(g.players):
            y = 200 + i * 108
            active = i == g.current
            self.box(
                (1062, y, 320, 96),
                ["#293745", "#422a35", "#382f4c", "#443c2c"][i % 4] if active else "#282530",
                COLORS[i % 4] if active else "#514452",
                7,
            )
            pg.draw.circle(
                self.canvas, ["#426581", "#793e50", "#59477c", "#81703e"][i % 4], (1101, y + 46), 25
            )
            pg.draw.circle(self.canvas, COLORS[i % 4], (1101, y + 46), 25, 2)
            self.text(str(i + 1), 1101, y + 46, 25, INK, center=True)
            team_tag = f" [{TEAM_NAMES[self.teams[p.pid]]}]" if p.pid in self.teams else ""
            self.text(f"{p.nickname}{team_tag}", 1140, y + 9, 21, INK, max_width=230)
            self.text(f"{self.shown_coins(p)} CASH", 1140, y + 39, 18, GOLD)
            if p.status:  # 휴식, 투자 회수, 계약의 대가 같은 상태 효과
                states = " · ".join(e.name for e in p.status)
                self.text(states, 1250, y + 42, 14, "#c9a6e8", max_width=125)
            self.text(
                f"{self.shown_pos(p)}번 칸  /  {die_name(p.die.id)}",
                1140,
                y + 65,
                14,
                MUTED,
                max_width=230,
            )

        self.box((38, 682, 254, 242), "#1e1c28", "#81704e", 9)
        self.heading("운명의 주사위", 62, 702, 22)
        face = self.visual_rng.randint(1, 6) if pg.time.get_ticks() < self.roll_until else self.face
        self.box((108, 746, 114, 114), "#51446e", "#d7bf8a", 15)
        pg.draw.rect(self.canvas, "#a995c2", (114, 752, 102, 102), 1, border_radius=11)
        spots = {
            1: [(0, 0)],
            2: [(-1, -1), (1, 1)],
            3: [(-1, -1), (0, 0), (1, 1)],
            4: [(-1, -1), (1, -1), (-1, 1), (1, 1)],
            5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)],
            6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)],
        }
        for dx, dy in spots.get(face, []):
            pg.draw.circle(self.canvas, "#f0dfb4", (165 + dx * 29, 803 + dy * 29), 8)
        if face not in spots:
            self.text(str(face) if face else "–", 165, 803, 40, INK, True, True)
        self.text(
            f"이동값: {self.value}" if self.value is not None else "대기",
            165,
            894,
            18,
            MUTED,
            center=True,
        )

        self.box((312, 682, 708, 242), "#1e1c28", "#81704e", 9)
        self.heading("YOUR DESTINY", 340, 702, 22)
        actions = (
            []
            if self.waiting or self.error or pg.time.get_ticks() < self.roll_until
            else g.legal_actions(self.net.my_pid)
        )
        self.buttons = []
        self.offset = min(self.offset, max(0, len(actions) - 6))
        if not actions:
            status = self.error or (
                "게임 종료"
                if g.winner
                else "행동 동기화 대기 중"
                if self.waiting
                else "주사위 굴리는 중"
                if pg.time.get_ticks() < self.roll_until
                else f"{g.current_player().nickname}님의 차례"
            )
            self.text(status, 666, 808, 22, MUTED, center=True, max_width=650)
        for i, a in enumerate(actions[self.offset : self.offset + 6]):
            r = pg.Rect(338 + (i % 2) * 332, 744 + (i // 2) * 54, 316, 46)
            primary = isinstance(a, RollDice)
            hover = r.collidepoint(mouse)
            self.box(
                r,
                ("#d6bb7e" if hover else "#b59a61")
                if primary
                else ("#40374e" if hover else "#2d293a"),
                "#e8d29b" if primary else "#756486",
                6,
            )
            self.text(
                action_label(g, a),
                r.centerx,
                r.centery,
                18,
                BG if primary else INK,
                True,
                True,
                max_width=300,
            )
            self.buttons.append((r, a))
        if len(actions) > 6:
            self.text("스크롤하여 다른 행동 보기", 340, 906, 13, MUTED)

        self.box((1042, 682, 360, 242), "#1e1c28", "#81704e", 9)
        self.heading("CHRONICLE", 1070, 702, 22)
        for i, msg in enumerate(self.messages[-5:]):
            self.text(msg, 1070, 745 + i * 28, 16, MUTED, max_width=310)
        pg.draw.line(self.canvas, "#514452", (1070, 891), (1374, 891))
        self.text("운명의 기록", 1070, 899, 14, GOLD)

        if hovered_tile is not None and not g.winner and pg.time.get_ticks() >= self.salomon_until:
            self.draw_tooltip(hovered_tile, mouse)

        if pg.time.get_ticks() < self.salomon_until:
            shade = pg.Surface((W, H), pg.SRCALPHA)
            shade.fill((10, 8, 16, 155))
            self.canvas.blit(shade, (0, 0))
            self.box((320, 400, 800, 160), "#24201c", "#ebd7a5", 14, 3)
            self.text("★  SALOMON'S DECREE  ★", W // 2, 448, 30, "#f5dc96", True, True)
            self.text(self.salomon_msg, W // 2, 505, 22, INK, center=True, max_width=740)

        if g.winner:
            shade = pg.Surface((W, H), pg.SRCALPHA)
            shade.fill((5, 8, 18, 190))
            self.canvas.blit(shade, (0, 0))
            self.box((420, 330, 600, 300), "#25243e", GOLD, 24)
            winner = next(p.nickname for p in g.players if p.pid == g.winner)
            self.text("VICTORY", 720, 400, 55, GOLD, True, True)
            self.text(winner, 720, 485, 34, INK, True, True, max_width=550)
            self.text("운명의 길을 완주했습니다. / ESC 닫기", 720, 558, 19, MUTED, center=True)

    def run(self) -> None:
        try:
            running = True
            while running:
                if not self.error and not self.game.winner:
                    try:
                        received = self.net.receive()
                        local_pid = self.net.my_pid
                        for action in received:
                            try:
                                self.game.apply(action)
                            except IllegalAction:
                                pass
                        if any(action.pid == local_pid for action in received):
                            self.waiting = False
                    except (OSError, EOFError):
                        self.error = "연결이 끊겼습니다. ESC로 종료하세요."
                self.collect_logs()
                w, h = self.window.get_size()
                scale = min(w / W, h / H)
                dw, dh = max(1, int(W * scale)), max(1, int(H * scale))
                ox, oy = (w - dw) // 2, (h - dh) // 2

                def logical(
                    pos: tuple[int, int], ox: int = ox, oy: int = oy, scale: float = scale
                ) -> tuple[int, int]:
                    return int((pos[0] - ox) / scale), int((pos[1] - oy) / scale)

                self.draw(logical(pg.mouse.get_pos()))
                for event in pg.event.get():
                    if event.type == pg.QUIT or (
                        event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE
                    ):
                        running = False
                    elif event.type == pg.MOUSEWHEEL:
                        self.offset = max(0, self.offset - event.y)
                    elif (
                        event.type == pg.MOUSEBUTTONDOWN
                        and event.button == 1
                        and not self.waiting
                        and not self.game.winner
                    ):
                        for rect, action in self.buttons:
                            if rect.collidepoint(
                                logical(event.pos)
                            ) and action in self.game.legal_actions(self.net.my_pid):
                                try:
                                    self.net.send(action)
                                    self.waiting = True
                                except (OSError, EOFError):
                                    self.error = "연결이 끊겼습니다. ESC로 종료하세요."
                                break
                self.window.fill(BG)
                self.window.blit(pg.transform.smoothscale(self.canvas, (dw, dh)), (ox, oy))
                pg.display.flip()
                self.clock.tick(60)
        finally:
            pg.quit()


def run_screen(game: Game, net: Transport) -> None:
    """Display an existing game using its existing host/guest transport.

    Call from the main thread after game and network initialization.
    Returns when the window is closed.
    """
    Screen(game, net).run()
