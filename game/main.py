import errno
import socket
import threading
from multiprocessing import AuthenticationError

from game.core.game import Game
from game.network import PORT, Guest, Host, JoinError
from game.ui.menu import MenuChoice, run_menu, run_waiting
from game.ui.screen import run_screen

START_DIE = "basic_d6"
START_COINS = 3


def error_message(error: BaseException) -> str:
    """접속 오류 → 사용자에게 보여줄 문장"""
    if isinstance(error, JoinError):
        return str(error)
    if isinstance(error, AuthenticationError):
        return "WowDiceGame 방이 아니에요. IP를 확인해 주세요."
    if isinstance(error, socket.gaierror):
        return "IP 주소 형식이 잘못됐어요. 예: 192.168.0.12"
    if isinstance(error, ConnectionRefusedError):
        return "방을 찾을 수 없어요. 방장 IP와 방이 열려 있는지 확인해 주세요."
    if isinstance(error, (TimeoutError, socket.timeout)):
        return "방장 컴퓨터가 응답하지 않아요. 같은 네트워크인지 확인해 주세요."
    if isinstance(error, OSError) and error.errno in (errno.EADDRINUSE, 10048):
        return f"이 컴퓨터에서 이미 방이 열려 있어요 (포트 {PORT} 사용 중)."
    if isinstance(error, (EOFError, ConnectionError)):
        return "연결이 끊겼어요. 다시 시도해 주세요."
    return f"접속하지 못했어요: {error}"


def connect(choice: MenuChoice) -> Host | Guest | None:
    """방을 열거나 참가한다. 기다리는 동안 대기 화면을 띄운다.
    취소하면 None, 실패하면 예외 (error_message로 문장으로 바꾼다)"""
    status = ["접속 중"]
    result: list[Host | Guest] = []
    failure: list[BaseException] = []
    cancelled: list[bool] = []
    joining: list[Guest] = []  # 참가자: 접속이 되면 여기 담는다 (취소할 때 쓰려고)

    if choice.mode == "host":
        host = Host(choice.nickname, choice.player_count or 2, choice.board)

        def work() -> None:
            try:
                if host.wait_for_players(lambda text: status.__setitem__(0, text)):
                    result.append(host)
            except Exception as e:  # noqa: BLE001 - 어떤 오류든 메뉴에 보여준다
                failure.append(e)

        title = "방을 열었어요"
        status[0] = f"참가자 기다리는 중 (1/{choice.player_count})"
    else:

        def work() -> None:
            try:
                guest = Guest(choice.nickname, choice.address or "")
                joining.append(guest)
                status[0] = "방장이 인원을 다 모으면 시작해요"
                guest.wait_start()
                result.append(guest)
            except Exception as e:  # noqa: BLE001
                if not cancelled:
                    failure.append(e)

        title = "방에 참가하는 중"
        host = None

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    finished = run_waiting(title, lambda: status[0], lambda: not thread.is_alive())
    if not finished:
        cancelled.append(True)
        if host is not None:
            host.cancel()
        else:
            for guest in joining:
                guest.cancel()
        return None
    if failure:
        raise failure[0]
    return result[0] if result else None


def main() -> None:
    prev: MenuChoice | None = None
    error = ""
    while True:
        choice = run_menu(prev, error)
        if choice is None:
            return
        prev, error = choice, ""
        try:
            net = connect(choice)
        except Exception as e:  # noqa: BLE001 - 메뉴로 돌아가 문장으로 알려준다
            error = error_message(e)
            continue
        if net is None:
            error = "취소했어요."
            continue
        break

    game = Game.new(net.seed, net.players, net.board, START_DIE, start_coins=START_COINS)
    run_screen(game, net)


if __name__ == "__main__":
    main()
