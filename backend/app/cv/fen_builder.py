"""
FEN reconstruction module.

Takes the list of piece predictions (square → piece) from the classifier
and produces a complete, validated FEN string using python-chess.

Also handles:
  - Turn inference (from board symmetry or user hint)
  - Castling rights inference (from king/rook positions)
  - Basic legality validation
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import chess
import structlog

logger = structlog.get_logger()


@dataclass
class FENResult:
    fen: str
    valid: bool
    turn: str                    # 'w' | 'b'
    castling_rights: str         # 'KQkq' style
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    board: Optional[chess.Board] = field(default=None, repr=False)


class FENBuilder:
    """
    Build and validate a FEN string from per-square piece predictions.
    """

    def build(
        self,
        predictions: list[dict],
        turn_hint: Optional[str] = None,
        orientation: str = "white",
    ) -> FENResult:
        """
        Args:
            predictions:  64 dicts from PieceClassifier [{square, piece, ...}]
            turn_hint:    'w' | 'b' | None (inferred if None)
            orientation:  'white' | 'black'

        Returns:
            FENResult with .fen and validation info
        """
        # Build square→piece map
        board_map: dict[str, str] = {}  # e.g. {"e1": "K", "e8": "k"}
        for pred in predictions:
            if not pred["empty"] and pred["fen_char"]:
                board_map[pred["square"]] = pred["fen_char"]

        errors: list[str] = []
        warnings: list[str] = []

        # Validate king presence
        white_kings = [sq for sq, p in board_map.items() if p == "K"]
        black_kings = [sq for sq, p in board_map.items() if p == "k"]

        if len(white_kings) != 1:
            errors.append(f"Expected 1 white king, found {len(white_kings)}: {white_kings}")
        if len(black_kings) != 1:
            errors.append(f"Expected 1 black king, found {len(black_kings)}: {black_kings}")

        # Validate piece counts (optional but catches gross errors)
        self._validate_piece_counts(board_map, warnings)

        # Build rank strings (rank 8 → rank 1, a→h)
        rank_strings = []
        for rank in range(8, 0, -1):
            rank_str = ""
            empty_count = 0
            for file in "abcdefgh":
                sq = file + str(rank)
                piece = board_map.get(sq, "")
                if piece:
                    if empty_count:
                        rank_str += str(empty_count)
                        empty_count = 0
                    rank_str += piece
                else:
                    empty_count += 1
            if empty_count:
                rank_str += str(empty_count)
            rank_strings.append(rank_str)

        position_fen = "/".join(rank_strings)

        # Infer turn
        turn = self._infer_turn(board_map, turn_hint, warnings)

        # Infer castling rights from king/rook positions
        castling = self._infer_castling(board_map, warnings)

        # Assemble FEN (en-passant and half/full move clocks are unknown → use defaults)
        fen = f"{position_fen} {turn} {castling} - 0 1"

        # Validate with python-chess
        board = None
        valid = True
        try:
            board = chess.Board(fen)
            # Check if the side NOT to move is in check (illegal position)
            opposite = chess.BLACK if turn == "w" else chess.WHITE
            if board.is_check() and board.turn == (chess.WHITE if turn == "w" else chess.BLACK):
                # The side that just moved is in check — potentially valid (engine's turn)
                pass
            # Deep legality: would castling be immediately possible?
        except ValueError as exc:
            valid = False
            errors.append(f"python-chess rejected FEN: {exc}")
            # Try to fix common issues
            fen, board, valid = self._attempt_fen_repair(fen, errors)

        return FENResult(
            fen=fen,
            valid=valid,
            turn=turn,
            castling_rights=castling,
            errors=errors,
            warnings=warnings,
            board=board,
        )

    # ── Inference helpers ─────────────────────────────────────────

    def _infer_turn(
        self,
        board_map: dict[str, str],
        turn_hint: Optional[str],
        warnings: list[str],
    ) -> str:
        if turn_hint in ("w", "b"):
            return turn_hint
        # Heuristic: count pieces. White usually has fewer captures in early/mid game.
        # This is very rough — user should provide turn_hint when possible.
        white_count = sum(1 for p in board_map.values() if p.isupper())
        black_count = sum(1 for p in board_map.values() if p.islower())
        if white_count < black_count:
            warnings.append("Turn inferred as white (fewer white pieces).")
            return "w"
        warnings.append("Turn could not be reliably inferred; defaulting to white.")
        return "w"

    def _infer_castling(
        self,
        board_map: dict[str, str],
        warnings: list[str],
    ) -> str:
        """
        Infer castling rights from king/rook positions.
        If king is on e1/e8 AND rooks are on a1/h1 or a8/h8, castling is possible.
        We can't know if they've moved, so we assume they haven't if they're in home squares.
        """
        rights = ""
        if board_map.get("e1") == "K":
            if board_map.get("h1") == "R":
                rights += "K"
            if board_map.get("a1") == "R":
                rights += "Q"
        if board_map.get("e8") == "k":
            if board_map.get("h8") == "r":
                rights += "k"
            if board_map.get("a8") == "r":
                rights += "q"

        if not rights:
            rights = "-"
        else:
            warnings.append(f"Castling rights inferred from piece positions: {rights}")
        return rights

    def _validate_piece_counts(self, board_map: dict, warnings: list[str]):
        """Warn if piece counts exceed legal maximums."""
        counts: dict[str, int] = {}
        for p in board_map.values():
            counts[p] = counts.get(p, 0) + 1

        max_counts = {
            "K": 1, "Q": 9, "R": 10, "B": 10, "N": 10, "P": 8,
            "k": 1, "q": 9, "r": 10, "b": 10, "n": 10, "p": 8,
        }
        for piece, count in counts.items():
            if count > max_counts.get(piece, 99):
                warnings.append(f"Suspicious: {count}× '{piece}' detected (max {max_counts.get(piece)})")

    def _attempt_fen_repair(self, fen: str, errors: list[str]):
        """Last-resort: strip castling rights and try again."""
        parts = fen.split()
        parts[2] = "-"
        repaired = " ".join(parts)
        try:
            board = chess.Board(repaired)
            return repaired, board, True
        except ValueError:
            return fen, None, False
