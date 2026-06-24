import random
import string
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import streamlit as st


BOARD_SIZE = 15
EMPTY = 0
BLACK = 1
WHITE = 2
STONE_LABEL = {BLACK: "흑", WHITE: "백"}
STONE_ICON = {EMPTY: " ", BLACK: "●", WHITE: "○"}
WIN_LENGTH = 5


@dataclass
class Room:
    code: str
    board: List[List[int]] = field(
        default_factory=lambda: [[EMPTY for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
    )
    players: Dict[int, Optional[str]] = field(default_factory=lambda: {BLACK: None, WHITE: None})
    turn: int = BLACK
    winner: int = EMPTY
    winning_line: List[Tuple[int, int]] = field(default_factory=list)
    last_move: Optional[Tuple[int, int]] = None
    move_count: int = 0
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


@st.cache_resource
def get_rooms() -> Dict[str, Room]:
    return {}


def make_room_code(existing_codes: set[str]) -> str:
    alphabet = string.ascii_uppercase + string.digits
    while True:
        code = "".join(random.choice(alphabet) for _ in range(5))
        if code not in existing_codes:
            return code


def reset_room(room: Room) -> None:
    room.board = [[EMPTY for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
    room.turn = BLACK
    room.winner = EMPTY
    room.winning_line = []
    room.last_move = None
    room.move_count = 0
    room.updated_at = time.time()


def find_win(board: List[List[int]], row: int, col: int) -> Tuple[int, List[Tuple[int, int]]]:
    stone = board[row][col]
    if stone == EMPTY:
        return EMPTY, []

    directions = [(1, 0), (0, 1), (1, 1), (1, -1)]
    for dr, dc in directions:
        line = [(row, col)]

        for sign in (1, -1):
            nr = row + dr * sign
            nc = col + dc * sign
            while 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE and board[nr][nc] == stone:
                line.append((nr, nc))
                nr += dr * sign
                nc += dc * sign

        if len(line) >= WIN_LENGTH:
            line.sort()
            return stone, line

    return EMPTY, []


def place_stone(room: Room, row: int, col: int) -> None:
    if room.winner or room.board[row][col] != EMPTY:
        return

    room.board[row][col] = room.turn
    room.last_move = (row, col)
    room.move_count += 1
    winner, winning_line = find_win(room.board, row, col)
    room.winner = winner
    room.winning_line = winning_line
    if not winner:
        room.turn = WHITE if room.turn == BLACK else BLACK
    room.updated_at = time.time()


def current_player_key(room_code: str) -> str:
    return f"player_id_{room_code}"


def role_key(room_code: str) -> str:
    return f"role_{room_code}"


def get_player_id() -> str:
    if "player_id" not in st.session_state:
        st.session_state.player_id = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(16))
    return st.session_state.player_id


def join_room(room: Room, requested_role: str) -> int:
    player_id = get_player_id()
    key = current_player_key(room.code)

    for stone, existing_player in room.players.items():
        if existing_player == player_id:
            st.session_state[key] = stone
            return stone

    if requested_role == "흑돌":
        desired = BLACK
    elif requested_role == "백돌":
        desired = WHITE
    else:
        desired = BLACK if room.players[BLACK] is None else WHITE

    if room.players[desired] is None:
        room.players[desired] = player_id
        st.session_state[key] = desired
        room.updated_at = time.time()
        return desired

    other = WHITE if desired == BLACK else BLACK
    if requested_role == "빈 자리 자동" and room.players[other] is None:
        room.players[other] = player_id
        st.session_state[key] = other
        room.updated_at = time.time()
        return other

    st.session_state[key] = EMPTY
    return EMPTY


def leave_room(room: Room) -> None:
    player_id = get_player_id()
    for stone, existing_player in list(room.players.items()):
        if existing_player == player_id:
            room.players[stone] = None
    st.session_state.pop(current_player_key(room.code), None)
    room.updated_at = time.time()


def board_cell_label(room: Room, row: int, col: int) -> str:
    stone = room.board[row][col]
    label = STONE_ICON[stone]
    if (row, col) == room.last_move:
        label = f"{label}*"
    if (row, col) in room.winning_line:
        label = f"[{label.strip() or ' '}]" 
    return label


def render_board(room: Room, my_role: int) -> None:
    can_play = my_role == room.turn and not room.winner
    cols = st.columns(BOARD_SIZE, gap="small")
    for col in range(BOARD_SIZE):
        cols[col].caption(str(col + 1))

    for row in range(BOARD_SIZE):
        cols = st.columns(BOARD_SIZE, gap="small")
        for col in range(BOARD_SIZE):
            occupied = room.board[row][col] != EMPTY
            disabled = occupied or not can_play
            label = board_cell_label(room, row, col)
            help_text = f"{row + 1}행 {col + 1}열"
            if cols[col].button(
                label,
                key=f"{room.code}-{row}-{col}-{room.move_count}",
                disabled=disabled,
                help=help_text,
                use_container_width=True,
            ):
                place_stone(room, row, col)
                st.rerun()


def room_summary(room: Room) -> str:
    black = "참가" if room.players[BLACK] else "빈 자리"
    white = "참가" if room.players[WHITE] else "빈 자리"
    return f"흑: {black} / 백: {white} / 수순: {room.move_count}"


def prune_old_rooms(rooms: Dict[str, Room]) -> None:
    now = time.time()
    old_codes = [code for code, room in rooms.items() if now - room.updated_at > 60 * 60 * 6]
    for code in old_codes:
        del rooms[code]


def main() -> None:
    st.set_page_config(page_title="온라인 오목", page_icon="●", layout="wide")

    rooms = get_rooms()
    prune_old_rooms(rooms)

    st.title("온라인 오목")
    st.caption("DB 없이 Streamlit 서버 메모리로 방을 공유합니다. 서버가 재시작되면 진행 중인 방은 사라집니다.")

    with st.sidebar:
        st.header("방")
        if st.button("새 방 만들기", use_container_width=True):
            code = make_room_code(set(rooms))
            rooms[code] = Room(code=code)
            st.session_state.room_code = code
            st.session_state.pop(current_player_key(code), None)
            st.rerun()

        room_code_input = st.text_input("방 코드", value=st.session_state.get("room_code", "")).strip().upper()
        if st.button("방 입장", use_container_width=True):
            if room_code_input in rooms:
                st.session_state.room_code = room_code_input
                st.rerun()
            else:
                st.error("존재하지 않는 방 코드입니다.")

        st.divider()
        if rooms:
            st.subheader("열린 방")
            for code, room in sorted(rooms.items(), key=lambda item: item[1].updated_at, reverse=True):
                st.write(f"`{code}` - {room_summary(room)}")
        else:
            st.write("열린 방이 없습니다.")

    room_code = st.session_state.get("room_code")
    if not room_code or room_code not in rooms:
        st.info("왼쪽에서 새 방을 만들거나 방 코드로 입장하세요.")
        return

    room = rooms[room_code]

    top_cols = st.columns([2, 2, 2, 2])
    top_cols[0].metric("방 코드", room.code)
    top_cols[1].metric("현재 차례", STONE_LABEL.get(room.turn, "-"))
    top_cols[2].metric("진행 수", room.move_count)
    top_cols[3].metric("상태", f"{STONE_LABEL[room.winner]} 승리" if room.winner else "진행 중")

    stored_role = st.session_state.get(current_player_key(room.code))
    if stored_role in (BLACK, WHITE):
        my_role = stored_role
    else:
        join_cols = st.columns([1, 1, 2])
        requested_role = join_cols[0].selectbox("참가 방식", ["빈 자리 자동", "흑돌", "백돌"])
        if join_cols[1].button("플레이어로 참가", use_container_width=True):
            my_role = join_room(room, requested_role)
            st.rerun()
        else:
            my_role = EMPTY

    if my_role in (BLACK, WHITE):
        st.success(f"내 돌: {STONE_LABEL[my_role]}")
    else:
        st.warning("관전 중입니다. 빈 플레이어 자리가 있으면 참가할 수 있습니다.")

    status_cols = st.columns([1, 1, 1, 3])
    status_cols[0].write(f"흑돌: {'참가 중' if room.players[BLACK] else '빈 자리'}")
    status_cols[1].write(f"백돌: {'참가 중' if room.players[WHITE] else '빈 자리'}")
    if status_cols[2].button("새로고침", use_container_width=True):
        st.rerun()

    with status_cols[3]:
        if my_role in (BLACK, WHITE) and my_role != room.turn and not room.winner:
            st.write("상대 차례입니다. 새로고침으로 상태를 갱신하세요.")
        elif my_role == room.turn and not room.winner:
            st.write("내 차례입니다.")
        elif room.winner:
            st.write(f"{STONE_LABEL[room.winner]}돌이 승리했습니다.")

    render_board(room, my_role)

    action_cols = st.columns([1, 1, 4])
    if action_cols[0].button("재시작", use_container_width=True):
        reset_room(room)
        st.rerun()
    if action_cols[1].button("방 나가기", use_container_width=True):
        leave_room(room)
        st.session_state.pop("room_code", None)
        st.rerun()

    st.caption("표시: `*`는 마지막 수, 대괄호는 승리 라인입니다.")


if __name__ == "__main__":
    main()
