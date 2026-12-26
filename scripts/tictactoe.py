#!/usr/bin/env python3
"""Handles clickable Tic-Tac-Toe moves triggered by GitHub Issues."""
from __future__ import annotations

import json
import os
import random
import re
from pathlib import Path

STATE_PATH = Path("game/tictactoe.json")
README_PATH = Path("README.md")
START_MARKER = "<!-- TICTACTOE:START -->"
END_MARKER = "<!-- TICTACTOE:END -->"
REPO = os.environ.get("GITHUB_REPOSITORY", "mussamazhar/mussamazhar")

LINES = [
    [(0, 0), (0, 1), (0, 2)],
    [(1, 0), (1, 1), (1, 2)],
    [(2, 0), (2, 1), (2, 2)],
    [(0, 0), (1, 0), (2, 0)],
    [(0, 1), (1, 1), (2, 1)],
    [(0, 2), (1, 2), (2, 2)],
    [(0, 0), (1, 1), (2, 2)],
    [(0, 2), (1, 1), (2, 0)],
]


def load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {
        "board": [[" "] * 3 for _ in range(3)],
        "status": "Your turn! Click any empty square below to play as X.",
        "last_player": "",
        "game_over": False,
        "score": {"player_wins": 0, "ai_wins": 0, "draws": 0},
    }


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def winner(board: list[list[str]]) -> str | None:
    for line in LINES:
        vals = [board[r][c] for r, c in line]
        if vals[0] != " " and vals[0] == vals[1] == vals[2]:
            return vals[0]
    return None


def empty_cells(board: list[list[str]]) -> list[tuple[int, int]]:
    return [(r, c) for r in range(3) for c in range(3) if board[r][c] == " "]


def find_winning_move(board: list[list[str]], mark: str) -> tuple[int, int] | None:
    for r, c in empty_cells(board):
        board[r][c] = mark
        won = winner(board) == mark
        board[r][c] = " "
        if won:
            return (r, c)
    return None


def choose_ai_move(board: list[list[str]]) -> tuple[int, int] | None:
    empties = empty_cells(board)
    if not empties:
        return None
    # Win if possible, block immediate player win, else play smartly with a touch of randomness.
    win = find_winning_move(board, "O")
    if win:
        return win
    block = find_winning_move(board, "X")
    if block:
        return block
    if board[1][1] == " " and random.random() < 0.75:
        return (1, 1)
    corners = [(r, c) for r, c in [(0, 0), (0, 2), (2, 0), (2, 2)] if board[r][c] == " "]
    if corners and random.random() < 0.7:
        return random.choice(corners)
    return random.choice(empties)


def issue_url(title: str, body: str) -> str:
    from urllib.parse import quote
    return f"https://github.com/{REPO}/issues/new?title={quote(title)}&body={quote(body)}"


def render_board_markdown(state: dict) -> str:
    board = state["board"]
    score = state["score"]
    game_over = state["game_over"]

    cell_rows = []
    for r in range(3):
        cols = []
        for c in range(3):
            v = board[r][c]
            if v == "X":
                cols.append(" ❌ ")
            elif v == "O":
                cols.append(" ⭕ ")
            elif game_over:
                cols.append(" ⬜ ")
            else:
                url = issue_url(
                    f"tictactoe:move:{r}:{c}",
                    "Just hit **Submit new issue** — GitHub Actions will play your move and update the README automatically! 🎮",
                )
                cols.append(f" [⬜]({url}) ")
        cell_rows.append("|" + "|".join(cols) + "|")

    reset_url = issue_url(
        "tictactoe:reset",
        "Just hit **Submit new issue** — GitHub Actions will start a brand-new game! 🔄",
    )
    last = f" · Last move by **@{state['last_player']}**" if state.get("last_player") else ""
    lines = [
        "| | | |",
        "|:---:|:---:|:---:|",
        *cell_rows,
        "",
        f"**{state['status']}**{last}",
        "",
        f"Scoreboard — **Visitors (❌):** `{score['player_wins']}` · **AI (⭕):** `{score['ai_wins']}` · **Draws:** `{score['draws']}` · [🔄 New Game]({reset_url})",
    ]
    return "\n".join(lines)


def update_readme(state: dict) -> None:
    text = README_PATH.read_text(encoding="utf-8")
    if START_MARKER not in text or END_MARKER not in text:
        raise RuntimeError("README markers missing")
    block = f"{START_MARKER}\n{render_board_markdown(state)}\n{END_MARKER}"
    updated = re.sub(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}",
        block,
        text,
        flags=re.DOTALL,
    )
    README_PATH.write_text(updated, encoding="utf-8")


def apply_action(title: str, player: str) -> str:
    state = load_state()
    safe_player = re.sub(r"[^A-Za-z0-9-]", "", player) or "visitor"
    t = title.strip().lower()

    if t == "tictactoe:reset":
        state["board"] = [[" "] * 3 for _ in range(3)]
        state["game_over"] = False
        state["last_player"] = safe_player
        state["status"] = "Fresh board! Click any empty square to play as ❌."
        save_state(state)
        update_readme(state)
        return f"🔄 @{safe_player} reset the board! Refresh the profile README to start playing."

    m = re.fullmatch(r"tictactoe:move:([0-2]):([0-2])", t)
    if not m:
        return "Invalid move command. Please click a square directly on the profile README."

    r, c = int(m.group(1)), int(m.group(2))
    if state["game_over"]:
        return "This game is already finished — click **New Game** on the profile README to start another round!"
    if state["board"][r][c] != " ":
        return f"Square ({r}, {c}) is already taken! Pick an empty square on the profile README."

    state["board"][r][c] = "X"
    state["last_player"] = safe_player

    w = winner(state["board"])
    if w == "X":
        state["game_over"] = True
        state["score"]["player_wins"] += 1
        state["status"] = f"🎉 @{safe_player} defeated the AI!"
        reply = f"🎉 Nice move @{safe_player}! You won the game — README updated!"
    elif not empty_cells(state["board"]):
        state["game_over"] = True
        state["score"]["draws"] += 1
        state["status"] = "🤝 It's a draw! Start a new game?"
        reply = f"🤝 Good game @{safe_player}! It ended in a draw — README updated!"
    else:
        ai_move = choose_ai_move(state["board"])
        if ai_move:
            ar, ac = ai_move
            state["board"][ar][ac] = "O"
        w2 = winner(state["board"])
        if w2 == "O":
            state["game_over"] = True
            state["score"]["ai_wins"] += 1
            state["status"] = f"🤖 AI wins! Rematch, @{safe_player}?"
            reply = f"🤖 Good try @{safe_player} — the AI claimed victory! Click **New Game** for a rematch."
        elif not empty_cells(state["board"]):
            state["game_over"] = True
            state["score"]["draws"] += 1
            state["status"] = "🤝 It's a draw! Start a new game?"
            reply = f"🤝 Good game @{safe_player}! It ended in a draw — README updated!"
        else:
            state["status"] = "Your turn! Click any empty square below to play as ❌."
            reply = f"🎮 Move ({r}, {c}) played by @{safe_player}! The AI countered — check the updated README."

    save_state(state)
    update_readme(state)
    return reply


def main() -> None:
    title = os.environ.get("ISSUE_TITLE", "")
    author = os.environ.get("ISSUE_AUTHOR", "visitor")
    reply = apply_action(title, author)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"reply={reply}\n")
    else:
        print(reply)


if __name__ == "__main__":
    main()
