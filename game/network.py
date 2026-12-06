"""네트워크

host 모든 플레이어의 행동을 모아서 같은 순서로 전원에게 다시 보내는 구조

주고받는 건 전부 JSON (pickle을 쓰지 않는다: 받은 데이터를 코드로 실행할 수 없게)
접속할 때 게임 코드 버전(code_version)을 비교해서, 다르면 참가를 거절한다
  (코드가 다르면 같은 행동을 해도 결과가 달라져서 게임이 조용히 어긋난다)
"""

from __future__ import annotations

import hashlib
import json
import random
from collections.abc import Callable
from dataclasses import asdict
from multiprocessing.connection import Client, Connection, Listener
from pathlib import Path
from typing import Any, cast

from game.core.actions import Action, Buy, EndTurn, RollDice, UseActive

PORT = 47321
KEY = b"wowdice"  # 우리 게임끼리만 접속되게 하는 암호
MAX_MESSAGE = 64 * 1024  # 메시지 하나의 최대 크기 (바이트)

_ACTIONS: dict[str, type[Action]] = {
    cls.__name__: cls for cls in (RollDice, UseActive, Buy, EndTurn)
}


class JoinError(Exception):
    """방 참가가 거절됨 (버전이 다름 등). 메시지는 사용자에게 그대로 보여줄 문장"""


def code_version() -> str:
    """game/core, game/content 코드의 지문. 한 글자라도 다르면 값이 달라진다"""
    root = Path(__file__).parent
    digest = hashlib.sha256()
    for path in sorted([*root.glob("core/*.py"), *root.glob("content/*.py")]):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()[:12]


# ── 메시지 (JSON) ──


def _send(conn: Connection, message: dict[str, Any]) -> None:
    conn.send_bytes(json.dumps(message, ensure_ascii=False).encode())


def _recv(conn: Connection) -> dict[str, Any]:
    data = json.loads(conn.recv_bytes(MAX_MESSAGE).decode())
    if not isinstance(data, dict):
        raise ValueError("잘못된 메시지")  # noqa: TRY004 - 받는 쪽은 ValueError로 한꺼번에 처리
    return cast("dict[str, Any]", data)


def action_to_json(action: Action) -> dict[str, Any]:
    return {"type": type(action).__name__, **asdict(action)}


def action_from_json(data: dict[str, Any]) -> Action:
    """JSON → Action. 모르는 종류나 이상한 값이면 ValueError"""
    cls = _ACTIONS.get(str(data.get("type")))
    pid = data.get("pid")
    if cls is None or not isinstance(pid, str):
        raise ValueError(f"잘못된 행동: {data!r}")
    if cls is UseActive:
        index, target = data.get("effect_index"), data.get("target")
        if not isinstance(index, int) or not (target is None or isinstance(target, (str, int))):
            raise ValueError(f"잘못된 행동: {data!r}")
        return UseActive(pid, index, target)
    if cls is Buy:
        die_id = data.get("die_id")
        if not isinstance(die_id, str):
            raise ValueError(f"잘못된 행동: {data!r}")
        return Buy(pid, die_id)
    return cls(pid)


def _recv_actions(conn: Connection) -> list[Action]:
    actions: list[Action] = []
    while conn.poll():
        try:
            actions.append(action_from_json(_recv(conn)))
        except ValueError:
            pass  # 이상한 메시지는 버린다
    return actions


def _still_waiting(conn: Connection) -> bool:
    """대기 중인 참가자가 아직 있는지. 취소 메시지(bye)를 보냈거나 연결이 끊겼으면 False"""
    try:
        while conn.poll():
            if _recv(conn).get("bye"):
                conn.close()
                return False
    except (OSError, EOFError, ValueError):
        conn.close()
        return False
    return True


# ── 방장 ──


class Host:
    """방장. 다른 사람들이 다 들어올 때까지 기다렸다가 게임을 시작한다.

    1. Host(...)에서 포트를 연다 (이미 쓰이고 있으면 OSError)
    2. wait_for_players()로 인원이 찰 때까지 받는다 (오래 걸림: UI는 다른 스레드에서 부른다)
       참가자의 코드 버전이 다르면 거절하고 계속 기다린다
    3. 다 차면 seed를 정해 모두에게 (pid, seed, players, board)를 보낸다
    """

    my_pid: str
    seed: int
    players: list[tuple[str, str]]  # (pid, 닉네임)
    board: str

    def __init__(self, name: str, player_count: int, board: str) -> None:
        self.my_pid = "p1"
        self.players = [(self.my_pid, name)]
        self.player_count = player_count
        self.board = board
        self.seed = 0
        self.guest_conns: list[Connection] = []
        self.pending_actions: list[Action] = []
        self._cancelled = False
        self._listener = Listener(("", PORT), authkey=KEY)

    def wait_for_players(self, on_progress: Callable[[str], None] | None = None) -> bool:
        """인원이 다 찰 때까지 기다린다. 다 차면 True, cancel()로 취소되면 False"""
        version = code_version()
        names: list[str] = []  # 참가자 닉네임 (guest_conns와 같은 순서)
        try:
            while True:
                if len(names) + 1 >= self.player_count:
                    # 다 찼으면 시작 전에 대기 중 나간 사람이 있는지 확인. 있으면 빼고 계속 기다린다
                    alive = [i for i, conn in enumerate(self.guest_conns) if _still_waiting(conn)]
                    if len(alive) == len(names):
                        break
                    names = [names[i] for i in alive]
                    self.guest_conns = [self.guest_conns[i] for i in alive]
                    if on_progress:
                        on_progress("나간 참가자가 있어서 더 기다려요")
                if on_progress:
                    on_progress(f"참가자 기다리는 중 ({len(names) + 1}/{self.player_count})")
                conn = self._listener.accept()
                if self._cancelled:
                    conn.close()
                    return False
                try:
                    if not conn.poll(5):  # 5초 안에 인사가 없으면 우리 게임이 아니라고 보고 끊는다
                        conn.close()
                        continue
                    hello = _recv(conn)
                except (OSError, EOFError, ValueError):
                    conn.close()
                    continue
                if hello.get("version") != version:
                    _send(conn, {"error": "게임 버전이 방장과 달라요. 최신 코드를 받아 주세요."})
                    conn.close()
                    if on_progress:
                        on_progress("버전이 다른 참가자를 돌려보냈어요")
                    continue
                names.append(str(hello.get("nickname", "")).strip()[:20] or "이름 없음")
                self.guest_conns.append(conn)
        finally:
            self._listener.close()

        self.players += [(f"p{i + 2}", name) for i, name in enumerate(names)]

        self.seed = random.getrandbits(63)
        for i, conn in enumerate(self.guest_conns):
            _send(
                conn,
                {
                    "pid": self.players[i + 1][0],
                    "seed": self.seed,
                    "players": self.players,
                    "board": self.board,
                },
            )
        return True

    def cancel(self) -> None:
        """기다리기 취소 (다른 스레드에서 불러도 됨). 들어와 있던 참가자 연결도 끊는다"""
        self._cancelled = True
        try:  # accept()에서 멈춰 있는 스레드를 깨우려고 나 자신에게 한 번 접속
            Client(("127.0.0.1", PORT), authkey=KEY).close()
        except OSError:
            pass
        for conn in self.guest_conns:
            conn.close()

    def send(self, action: Action) -> None:
        """방장 자신의 행동. 바로 보내지 말고 대기 목록에 넣어둔다"""
        self.pending_actions.append(action)

    def receive(self) -> list[Action]:
        """참가자들이 보낸 행동을 모아 대기 목록에 더하고,
        대기 목록 전체를 모든 참가자에게 보낸 뒤 반환함"""
        for conn in self.guest_conns:
            self.pending_actions += _recv_actions(conn)

        actions_to_send = self.pending_actions
        self.pending_actions = []

        for conn in self.guest_conns:
            for action in actions_to_send:
                _send(conn, action_to_json(action))
        return actions_to_send


# ── 참가자 ──


class Guest:
    """참가자. 내 행동은 방장에게 보내고, 방장이 돌려준 것만 적용한다.

    1. Guest(...)에서 방장에게 접속한다 (실패하면 OSError)
    2. wait_start()로 방장이 인원을 다 모을 때까지 기다린다 (오래 걸림: UI는 다른 스레드에서 부른다)
       방장이 거절하면 JoinError
    3. 기다리다 그만두려면 cancel()
    """

    my_pid: str
    seed: int
    players: list[tuple[str, str]]
    board: str

    def __init__(self, name: str, address: str) -> None:
        self.conn = Client((address, PORT), authkey=KEY)
        _send(self.conn, {"nickname": name, "version": code_version()})
        self.my_pid, self.seed, self.players, self.board = "", 0, [], ""

    def cancel(self) -> None:
        """기다리기 취소 (다른 스레드에서 불러도 됨). 방장에게 알리고 연결을 끊는다"""
        try:
            _send(self.conn, {"bye": True})
        except OSError:
            pass
        self.conn.close()

    def wait_start(self) -> None:
        """방장이 게임을 시작할 때까지 기다린다"""
        start = _recv(self.conn)
        if "error" in start:
            self.conn.close()
            raise JoinError(str(start["error"]))
        self.my_pid = str(start["pid"])
        self.seed = int(start["seed"])
        self.players = [(str(pid), str(nick)) for pid, nick in start["players"]]
        self.board = str(start["board"])

    def send(self, action: Action) -> None:
        _send(self.conn, action_to_json(action))

    def receive(self) -> list[Action]:
        return _recv_actions(self.conn)
