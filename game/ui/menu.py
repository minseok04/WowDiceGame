"""Start menu only: returns connection settings, never opens a network socket."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import pygame as pg

from game.core.registry import BOARDS, DICE, SHOP, TILE_KINDS

W, H = 1440, 960
GOLD, INK, MUTED = "#d6b66b", "#ede4d3", "#b9afbd"


@dataclass(frozen=True)
class MenuChoice:
    mode: Literal["host", "join"]
    nickname: str
    player_count: int | None = None
    address: str | None = None
    board: str = "basic"


class Menu:
    def __init__(self, prev: MenuChoice | None = None, error: str = "") -> None:
        self.window = pg.display.set_mode((1200, 800), pg.RESIZABLE)
        pg.display.set_caption("WowDiceGame | THE DIVINE COVENANT")
        self.canvas = pg.Surface((W, H))
        self.background = pg.Surface((W, H))
        self.clock = pg.time.Clock()
        self.fonts: dict[tuple[int, bool, bool], pg.font.Font] = {}
        self.page = "home"
        self.nickname = "Player 1"
        self.address = ""
        self.count = 2
        self.board_ids = list(BOARDS.keys()) or ["basic"]
        # 보드 이름은 콘텐츠의 Board.name (없으면 id)
        self.board_names = {bid: BOARDS[bid]().name or bid for bid in self.board_ids}
        self.board_idx = 0
        self.tab = 0
        self.codex_page = 0
        self.focus: str | None = None
        self.error = ""
        self.buttons: list[tuple[pg.Rect, object]] = []
        self.fields: list[tuple[pg.Rect, str]] = []
        self.mouse = (0.0, 0.0)
        self.result: MenuChoice | None = None
        self.running = True
        # 대기 화면 (run_waiting)
        self.wait_title = ""
        self.wait_status: Callable[[], str] = lambda: ""
        self.cancelled = False
        if prev is not None:  # 접속 실패 후 돌아왔을 때: 입력값 그대로, 같은 화면, 오류 문구
            self.page = prev.mode
            self.nickname = prev.nickname
            self.address = prev.address or ""
            self.count = prev.player_count or self.count
            if prev.board in self.board_ids:
                self.board_idx = self.board_ids.index(prev.board)
        self.error = error
        for y in range(H):
            pg.draw.line(
                self.background, (21 + y * 5 // H, 23 - y * 6 // H, 37 - y * 5 // H), (0, y), (W, y)
            )
        for radius in (328, 372, 396):
            pg.draw.circle(self.background, "#35303a", (720, 480), radius, 2)
        for offset in (0, math.pi):
            pts = [
                (
                    720 + 372 * math.sin(offset + i * 2 * math.pi / 3),
                    480 - 372 * math.cos(offset + i * 2 * math.pi / 3),
                )
                for i in range(3)
            ]
            pg.draw.polygon(self.background, "#35303a", pts, 2)
        for i in range(48):
            a = i * math.tau / 48
            pg.draw.line(
                self.background,
                "#49403e",
                (720 + 382 * math.cos(a), 480 + 382 * math.sin(a)),
                (720 + 396 * math.cos(a), 480 + 396 * math.sin(a)),
                2,
            )
        pg.draw.rect(self.background, "#a88a50", (14, 14, W - 28, H - 28), 2, border_radius=10)
        for x, y, sx, sy in (
            (55, 55, 1, 1),
            (1385, 55, -1, 1),
            (55, 905, 1, -1),
            (1385, 905, -1, -1),
        ):
            pg.draw.lines(
                self.background, GOLD, False, [(x, y + sy * 75), (x, y), (x + sx * 100, y)], 2
            )

    def text(
        self,
        value: object,
        x: int,
        y: int,
        size: int = 24,
        color: str = INK,
        center: bool = False,
        serif: bool = False,
        bold: bool = False,
    ) -> None:
        img = self._font(size, serif, bold).render(str(value), True, color)
        self.canvas.blit(img, img.get_rect(center=(x, y)) if center else (x, y))

    def box(
        self,
        rect: tuple[int, int, int, int] | pg.Rect,
        fill: str = "#211e2a",
        border: str = "#81704e",
    ) -> None:
        pg.draw.rect(self.canvas, fill, rect, border_radius=8)
        pg.draw.rect(self.canvas, border, rect, 2, border_radius=8)

    def button(
        self,
        rect: tuple[int, int, int, int],
        label: str,
        action: object,
        sub: str = "",
        primary: bool = False,
    ) -> None:
        r = pg.Rect(rect)
        hover = r.collidepoint(self.mouse)
        self.box(
            r,
            ("#d6bb7e" if hover else "#b59a61") if primary else ("#40374e" if hover else "#282433"),
            "#e8d29b" if primary else "#88734f",
        )
        color = "#211c1d" if primary else INK
        self.text(label, r.centerx, r.centery - (10 if sub else 0), 28, color, True, bold=True)
        if sub:
            self.text(sub, r.centerx, r.centery + 20, 16, "#51402a" if primary else MUTED, True)
        self.buttons.append((r, action))

    def field(self, name: str, label: str, y: int) -> None:
        self.text(label, 350, y - 38, 22, GOLD)
        r = pg.Rect(350, y, 740, 66)
        self.box(r, "#15141e", GOLD if self.focus == name else "#77647f")
        value = getattr(self, name)
        self.text(
            value or ("방장 IP 주소 입력" if name == "address" else "닉네임 입력"),
            370,
            y + 17,
            26,
            INK if value else MUTED,
        )
        if self.focus == name:
            pg.draw.line(self.canvas, GOLD, (365, y + 52), (1075, y + 52), 1)
        self.fields.append((r, name))

    def title(self, title: str, sub: str) -> None:
        self.text(title, 720, 105, 58, GOLD, True, True, True)
        self.text(sub, 720, 166, 24, MUTED, True)
        for a, b in ((130, 650), (790, 1310)):
            pg.draw.line(self.canvas, "#a88a50", (a, 205), (b, 205), 2)
        pg.draw.polygon(self.canvas, GOLD, [(720, 195), (730, 205), (720, 215), (710, 205)])

    def draw(self) -> None:
        self.canvas.blit(self.background, (0, 0))
        self.buttons = []
        self.fields = []
        if self.page == "home":
            self.title("WowDiceGame", "T H E   D I V I N E   C O V E N A N T")
            for i, (label, sub, action) in enumerate(
                (
                    ("방 만들기", "CREATE ROOM", "host"),
                    ("방 참가하기", "JOIN ROOM", "join"),
                    ("게임 도감", "CODEX", "codex"),
                    ("게임 종료", "EXIT", "exit"),
                )
            ):
                self.button((450, 300 + i * 112, 540, 90), label, action, sub, i == 0)
            self.text("주사위를 굴려 당신의 운명을 결정하세요.", 720, 850, 24, GOLD, True, True)
            return
        if self.page == "waiting":
            self.title(self.wait_title, "잠시만 기다려 주세요")
            self.box((300, 300, 840, 330))
            self.text(self.wait_status(), 720, 400, 30, INK, True, bold=True)
            dots = "·" * (1 + pg.time.get_ticks() // 400 % 3)
            self.text(dots, 720, 460, 40, GOLD, True)
            self.text(
                "ESC 또는 아래 버튼을 누르면 취소하고 메뉴로 돌아갑니다", 720, 540, 22, MUTED, True
            )
            self.button((500, 685, 440, 70), "취소", "cancel")
            return
        if self.page in ("host", "join"):
            host = self.page == "host"
            self.title(
                "CREATE ROOM" if host else "JOIN ROOM",
                "새로운 운명의 여정" if host else "운명의 여정에 합류하세요",
            )
            self.box((300, 250, 840, 535))
            self.field("nickname", "N I C K N A M E", 320)
            if host:
                self.text("P L A Y E R S", 350, 420, 22, GOLD)
                for i, n in enumerate((2, 3, 4)):
                    self.button(
                        (350 + i * 250, 460, 240, 105),
                        str(n),
                        ("count", n),
                        "PLAYERS",
                        self.count == n,
                    )
                self.text("BOARD", 350, 610, 22, GOLD)
                cur_bid = self.board_ids[self.board_idx]
                b_label = self.board_names.get(cur_bid, cur_bid)
                b_rect = pg.Rect(610, 592, 480, 56)
                self.box(b_rect, "#282433", GOLD if b_rect.collidepoint(self.mouse) else "#88734f")
                self.text(f"{b_label} ▸", b_rect.centerx, b_rect.centery, 21, INK, center=True)
                self.buttons.append((b_rect, "next_board"))
            else:
                self.field("address", "H O S T   I P", 475)
                self.text("방장에게 받은 IP 주소를 입력하세요.", 350, 575, 22, MUTED)
            self.button(
                (350, 685, 740, 70), "방 생성하기" if host else "참가하기", "submit", primary=True
            )
            if self.error:
                self.text(self.error, 720, 805, 22, "#e5a2aa", True)
        else:
            self.title("CODEX", "운명의 기록서")
            for i, label in enumerate(("칸", "주사위", "효과", "게임 규칙")):
                self.button((60 + i * 330, 240, 315, 62), label, ("tab", i), primary=i == self.tab)
            self.codex()
        self.button((500, 850, 440, 60), "시작 화면으로 돌아가기", "home")

    def _font(self, size: int, serif: bool = False, bold: bool = False) -> pg.font.Font:
        key = (size, serif, bold)
        if key not in self.fonts:
            names = (
                "batang,applemyungjo,nanum myeongjo,noto serif cjk kr,unbatang,malgungothic"
                if serif
                else "malgungothic,applegothic,nanumgothic,noto sans cjk kr,undotum"
            )
            self.fonts[key] = pg.font.SysFont(names, size, bold=bold)
        return self.fonts[key]

    def wrap(self, text: str, size: int, width: int) -> list[str]:
        """width 안에 들어가게 글자 단위로 줄을 나눈다"""
        font = self._font(size)
        lines: list[str] = []
        cur = ""
        for ch in text:
            if cur and font.size(cur + ch)[0] > width:
                lines.append(cur)
                cur = ch.lstrip()
            else:
                cur += ch
        if cur:
            lines.append(cur)
        return lines

    def entries(self, items: list[tuple[str, str, str]], per_page: int, desc_lines: int) -> None:
        """도감 한 쪽: (제목, 보조 설명, 본문) 목록을 두 줄 칸에 나눠 그리고, 넘치면 쪽을 나눈다"""
        pages = max(1, -(-len(items) // per_page))
        self.codex_page = min(self.codex_page, pages - 1)
        rows = -(-per_page // 2)
        row_h = 400 // rows
        shown = items[self.codex_page * per_page : (self.codex_page + 1) * per_page]
        for i, (title, sub, desc) in enumerate(shown):
            x = 140 + (i % 2) * 610
            y = 350 + (i // 2) * row_h
            self.text(title, x, y, 24, GOLD, bold=True)
            if sub:
                self.text(sub, x + 14 + self._font(24, bold=True).size(title)[0], y + 6, 17, MUTED)
            for k, line in enumerate(self.wrap(desc, 18, 560)[:desc_lines]):
                self.text(line, x, y + 36 + k * 25, 18)
        if pages > 1:
            self.text(f"{self.codex_page + 1} / {pages}", 1180, 768, 20, MUTED, True)
            self.button((1080, 750, 60, 40), "◀", ("page", -1))
            self.button((1220, 750, 60, 40), "▶", ("page", 1))

    def codex(self) -> None:
        """도감. 내용은 전부 콘텐츠(registry)에서 읽어 온다"""
        self.box((100, 330, 1240, 475))
        if self.tab == 0:  # 칸
            items = [
                (t.name or tid, "", t.desc)
                for tid, t in TILE_KINDS.items()
                if t.name and not tid.startswith("wdc:ladder>")
            ]
            items.append(
                (
                    "사다리",
                    "",
                    "멈추면 사다리로 이어진 칸으로 순간이동합니다. 칸 위에 ↑번호로 표시됩니다.",
                )
            )
            self.entries(items, per_page=8, desc_lines=2)
        elif self.tab == 1:  # 주사위
            items: list[tuple[str, str, str]] = []
            for die_id, make in DICE.items():
                die = make()
                price = (
                    f"{SHOP[die_id]} CASH"
                    if die_id in SHOP
                    else "제단에서만"
                    if die_id == "salomon"
                    else "처음 지급"
                )
                faces = " ".join(str(side.value) for side in die.sides)
                talents = " / ".join(f"{e.name}: {e.desc}" for e in die.effects) or "특수 효과 없음"
                items.append((die.name or die_id, f"{price} · 눈 {faces}", talents))
            self.entries(items, per_page=6, desc_lines=3)
        elif self.tab == 2:  # 효과
            seen: dict[str, tuple[str, str, str]] = {}
            for make in DICE.values():
                die = make()
                for e in [*die.effects, *(e for side in die.sides for e in side.effects)]:
                    seen.setdefault(e.id, (e.name, "", e.desc))
            self.entries(list(seen.values()), per_page=8, desc_lines=2)
        else:  # 게임 규칙
            self.entries(
                [
                    (
                        "이동",
                        "",
                        "주사위를 굴려 나온 눈만큼 앞으로 갑니다. 도착 칸에 가장 먼저 닿으면 승리!",
                    ),
                    (
                        "칸",
                        "",
                        "멈춘 칸의 효과가 발동합니다. 칸에 마우스를 올리면 효과를 볼 수 있어요.",
                    ),
                    (
                        "주사위 구매",
                        "",
                        "굴린 뒤 턴당 한 번, CASH로 주사위를 삽니다. 새 주사위 능력은 바로 쓸 수 있어요.",
                    ),
                    (
                        "효과 사용",
                        "",
                        "주사위 능력 중 버튼이 생기는 것은 원할 때 씁니다. 상대를 고르는 능력도 있어요.",
                    ),
                    (
                        "선택지",
                        "",
                        "투자·유혹·갈림길·저주 칸은 그 턴 안에 버튼으로 고릅니다. 안 고르면 기본값.",
                    ),
                    (
                        "상태 효과",
                        "",
                        "휴식, 투자 회수, 계약의 대가는 다음 차례에 적용됩니다. 주사위를 바꿔도 남아요.",
                    ),
                    (
                        "신과 악마",
                        "",
                        "신의 주사위는 나를 돕고, 악마의 주사위는 상대를 방해합니다.",
                    ),
                    (
                        "살로몬",
                        "",
                        "제단 칸에 10 CASH 이상으로 멈추면 강제로 계약해 살로몬의 주사위를 얻습니다.",
                    ),
                ],
                per_page=8,
                desc_lines=2,
            )

    def activate(self, action: object) -> None:
        self.error = ""
        self.focus = None
        pg.key.stop_text_input()
        if isinstance(action, tuple):
            if action[0] == "count" and isinstance(action[1], int):
                self.count = action[1]
            elif action[0] == "page" and isinstance(action[1], int):
                self.codex_page = max(0, self.codex_page + action[1])
            elif isinstance(action[1], int):
                self.tab = action[1]
                self.codex_page = 0
        elif action == "next_board":
            self.board_idx = (self.board_idx + 1) % len(self.board_ids)
        elif action == "exit":
            self.running = False
        elif action == "cancel":
            self.cancelled = True
        elif action == "submit":
            name = self.nickname.strip()
            address = self.address.strip()
            if not name:
                self.error = "닉네임을 입력하세요."
                return
            if self.page == "join" and not address:
                self.error = "방장 IP 주소를 입력하세요."
                return
            chosen_board = self.board_ids[self.board_idx]
            self.result = (
                MenuChoice("host", name, self.count, board=chosen_board)
                if self.page == "host"
                else MenuChoice("join", name, address=address)
            )
            self.running = False
        elif isinstance(action, str):
            self.page = action

    def run(self) -> MenuChoice | None:
        while self.running:
            w, h = self.window.get_size()
            scale = min(w / W, h / H)
            dw, dh = max(1, int(W * scale)), max(1, int(H * scale))
            ox, oy = (w - dw) // 2, (h - dh) // 2

            def logical(
                pos: tuple[int, int], ox: int = ox, oy: int = oy, scale: float = scale
            ) -> tuple[float, float]:
                return ((pos[0] - ox) / scale, (pos[1] - oy) / scale)

            self.mouse = logical(pg.mouse.get_pos())
            self.draw()
            for e in pg.event.get():
                if e.type == pg.QUIT:
                    self.running = False
                elif e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE:
                    if self.page == "home":
                        self.running = False
                    else:
                        self.activate("home")
                elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
                    p = logical(e.pos)
                    field = next((name for r, name in self.fields if r.collidepoint(p)), None)
                    if field:
                        self.focus = field
                        pg.key.start_text_input()
                    else:
                        self.focus = None
                        pg.key.stop_text_input()
                        for r, action in self.buttons:
                            if r.collidepoint(p):
                                self.activate(action)
                                break
                elif e.type == pg.TEXTINPUT and self.focus:
                    limit = 20 if self.focus == "nickname" else 64
                    setattr(self, self.focus, (getattr(self, self.focus) + e.text)[:limit])
                elif e.type == pg.KEYDOWN and self.focus:
                    if e.key == pg.K_BACKSPACE:
                        setattr(self, self.focus, getattr(self, self.focus)[:-1])
                    elif e.key == pg.K_RETURN:
                        self.activate("submit")
                    elif e.key == pg.K_TAB and self.page == "join":
                        self.focus = "address" if self.focus == "nickname" else "nickname"
            self.window.fill("#141620")
            self.window.blit(pg.transform.smoothscale(self.canvas, (dw, dh)), (ox, oy))
            pg.display.flip()
            self.clock.tick(60)
        return self.result


def run_menu(prev: MenuChoice | None = None, error: str = "") -> MenuChoice | None:
    """Call on main thread. Return host/join settings or None on exit.

    Caller owns network connection, waiting and Game.new; no networking here.
    prev/error: 접속에 실패해서 돌아왔을 때, 입력했던 값과 보여줄 오류 문구
    """
    pg.init()
    try:
        return Menu(prev, error).run()
    finally:
        pg.quit()


def run_waiting(title: str, status: Callable[[], str], done: Callable[[], bool]) -> bool:
    """접속·참가자 대기 화면. done()이 True가 되면 True, 사용자가 취소하면 False.
    실제 기다리는 일(네트워크)은 다른 스레드에서 하고, 여기서는 화면만 그린다."""
    pg.init()
    try:
        menu = Menu()
        menu.page, menu.wait_title, menu.wait_status = "waiting", title, status
        while not done():
            w, h = menu.window.get_size()
            scale = min(w / W, h / H)
            dw, dh = max(1, int(W * scale)), max(1, int(H * scale))
            ox, oy = (w - dw) // 2, (h - dh) // 2
            menu.mouse = (
                (pg.mouse.get_pos()[0] - ox) / scale,
                (pg.mouse.get_pos()[1] - oy) / scale,
            )
            menu.draw()
            for e in pg.event.get():
                if e.type == pg.QUIT or (e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE):
                    menu.cancelled = True
                elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
                    p = ((e.pos[0] - ox) / scale, (e.pos[1] - oy) / scale)
                    for r, action in menu.buttons:
                        if r.collidepoint(p):
                            menu.activate(action)
                            break
            if menu.cancelled:
                return False
            menu.window.fill("#141620")
            menu.window.blit(pg.transform.smoothscale(menu.canvas, (dw, dh)), (ox, oy))
            pg.display.flip()
            menu.clock.tick(30)
        return True
    finally:
        pg.quit()
