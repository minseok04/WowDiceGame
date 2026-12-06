이걸 clone했다면 다음을 할 것

1) 명령어 실행 (uv 없으면 적당히 까세요)
uv sync
uv run pre-commit install

2) VSC에서 다음 실행
Ctrl+Shift+P --> Python: Select Interpreter 검색 --> .venv 어쩌고 선택

3) 매 풀 리퀘스트마다 다음 명령어 실행
uv run ruff check . && uv run pyright

해서 에러가 뜨지 않는지 확인한 후 풀리퀘할 것

## 게임 실행

```
uv sync
uv run python -m game.main
```

- **방 만들기**: 닉네임, 인원(2~4명), 보드를 고르고 방을 연다. 참가자가 다 들어올 때까지 대기 화면이 뜬다.
  참가자에게 내 IP를 알려 줄 것 (Windows `ipconfig`, Mac `ifconfig`). 모두 같은 네트워크에 있어야 한다.
  Windows 방화벽 허용 창이 뜨면 **허용**을 눌러야 참가자가 들어올 수 있다.
- **방 참가하기**: 닉네임과 방장 IP를 입력. IP가 틀리거나 방이 없으면 메뉴로 돌아와 이유를 알려 준다.
- 혼자 테스트: 터미널 두 개에서 실행하고, 한쪽은 방 만들기(2명), 다른 쪽은 IP `127.0.0.1`로 참가.
- **모두 같은 버전의 코드**여야 한다. 버전이 다르면 참가가 거절된다.
  포크에서 작업 중이면 `git pull upstream main`으로 팀 저장소의 최신 코드를 받을 것.
