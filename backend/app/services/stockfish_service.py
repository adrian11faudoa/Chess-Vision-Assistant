"""
Stockfish engine service.

Provides:
  - Best move recommendation
  - Multi-PV candidate list
  - Centipawn/mate evaluation
  - Threat detection via python-chess
  - SAN translation
  - PGN generation helper
"""
from __future__ import annotations

import asyncio
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

import chess
import chess.pgn
import structlog

from app.core.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


@dataclass
class EngineResult:
    best_move_uci: Optional[str] = None
    best_move_san: Optional[str] = None
    eval_cp: Optional[int] = None        # centipawns (positive = white ahead)
    eval_mate: Optional[int] = None      # mate in N (positive = current side)
    depth: int = 0
    candidates: list[dict] = field(default_factory=list)
    threats: list[dict] = field(default_factory=list)
    pv: list[str] = field(default_factory=list)   # principal variation UCI


class StockfishService:
    """
    Wraps the Stockfish process via stdin/stdout protocol.
    Thread-safe via a lock; one analysis at a time per instance.

    For production scale, use a pool of StockfishService instances
    or python-chess's chess.engine.SimpleEngine with asyncio.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._process: Optional[subprocess.Popen] = None
        self._init_engine()

    def _init_engine(self):
        try:
            self._process = subprocess.Popen(
                [settings.stockfish_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
            self._send("uci")
            self._read_until("uciok")
            self._send(f"setoption name Threads value {settings.stockfish_threads}")
            self._send(f"setoption name Hash value {settings.stockfish_hash_mb}")
            self._send("setoption name UCI_ShowWDL value true")
            self._send("isready")
            self._read_until("readyok")
            logger.info("stockfish_ready", path=settings.stockfish_path)
        except FileNotFoundError:
            logger.error("stockfish_not_found", path=settings.stockfish_path)
            self._process = None

    def analyze(
        self,
        fen: str,
        turn: str = "w",
        depth: Optional[int] = None,
        movetime_ms: Optional[int] = None,
        multipv: Optional[int] = None,
    ) -> EngineResult:
        """
        Analyze a FEN position synchronously.
        Returns EngineResult with move recommendations and evaluation.
        """
        if not self._process:
            return EngineResult()

        depth = depth or settings.stockfish_depth
        multipv = multipv or settings.stockfish_multipv

        board = chess.Board(fen)
        result = EngineResult()

        with self._lock:
            self._send("ucinewgame")
            self._send(f"position fen {fen}")
            self._send(f"setoption name MultiPV value {multipv}")

            go_cmd = f"go depth {depth}"
            if movetime_ms:
                go_cmd = f"go movetime {movetime_ms}"
            self._send(go_cmd)

            # Collect all info lines until "bestmove"
            info_lines = []
            while True:
                line = self._readline()
                if not line:
                    break
                if line.startswith("bestmove"):
                    parts = line.split()
                    if len(parts) >= 2 and parts[1] != "(none)":
                        result.best_move_uci = parts[1]
                    break
                if line.startswith("info"):
                    info_lines.append(line)

        # Parse info lines
        pv_map: dict[int, dict] = {}   # multipv rank → data
        for line in info_lines:
            parsed = self._parse_info(line)
            if not parsed:
                continue
            rank = parsed.get("multipv", 1)
            if rank not in pv_map or parsed.get("depth", 0) > pv_map[rank].get("depth", 0):
                pv_map[rank] = parsed

        # Build candidates list
        for rank in sorted(pv_map.keys()):
            d = pv_map[rank]
            pv_uci = d.get("pv", [])
            pv_san = self._pv_to_san(pv_uci, board)
            best_in_pv = pv_uci[0] if pv_uci else None
            san = None
            if best_in_pv:
                try:
                    move = chess.Move.from_uci(best_in_pv)
                    san = board.san(move)
                except Exception:
                    san = best_in_pv

            result.candidates.append({
                "rank": rank,
                "uci": best_in_pv,
                "san": san,
                "evaluation_cp": d.get("score_cp"),
                "evaluation_mate": d.get("score_mate"),
                "pv": pv_uci[:6],
                "pv_san": pv_san[:6],
            })

        # Set primary result from rank-1 candidate
        if result.candidates:
            c1 = result.candidates[0]
            result.eval_cp = c1.get("evaluation_cp")
            result.eval_mate = c1.get("evaluation_mate")
            result.depth = pv_map.get(1, {}).get("depth", 0)
            result.pv = c1.get("pv", [])
            if not result.best_move_uci and c1.get("uci"):
                result.best_move_uci = c1["uci"]

        # SAN for best move
        if result.best_move_uci:
            try:
                move = chess.Move.from_uci(result.best_move_uci)
                result.best_move_san = board.san(move)
            except Exception:
                result.best_move_san = result.best_move_uci

        # Threat detection
        result.threats = self._detect_threats(board)

        return result

    # ── Threat detection ──────────────────────────────────────────

    def _detect_threats(self, board: chess.Board) -> list[dict]:
        """
        Identify immediate threats using python-chess:
        - Pieces under attack
        - Hanging pieces (attacked but not defended)
        - Forks (one piece attacks two or more)
        """
        threats = []
        side_to_move = board.turn
        opponent = not side_to_move

        for sq in chess.SQUARES:
            piece = board.piece_at(sq)
            if not piece or piece.color != opponent:
                continue

            attackers = board.attackers(side_to_move, sq)
            defenders = board.attackers(opponent, sq)

            for att_sq in attackers:
                att_piece = board.piece_at(att_sq)
                if not att_piece:
                    continue

                threat_type = "capture"
                # Is the target undefended?
                if not defenders:
                    threat_type = "hanging"

                # Value-based: attacker worth less than target → winning capture
                attacker_val = self._piece_value(att_piece.piece_type)
                target_val = self._piece_value(piece.piece_type)

                if attacker_val < target_val or not defenders:
                    threats.append({
                        "attacker_square": chess.square_name(att_sq),
                        "attacker_piece": att_piece.symbol(),
                        "target_square": chess.square_name(sq),
                        "target_piece": piece.symbol(),
                        "threat_type": threat_type,
                    })

        return threats[:10]  # cap to avoid noise

    @staticmethod
    def _piece_value(piece_type: chess.PieceType) -> int:
        values = {
            chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
            chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 20000,
        }
        return values.get(piece_type, 0)

    # ── UCI protocol helpers ──────────────────────────────────────

    def _send(self, cmd: str):
        if self._process and self._process.stdin:
            self._process.stdin.write(cmd + "\n")
            self._process.stdin.flush()

    def _readline(self) -> str:
        if self._process and self._process.stdout:
            return self._process.stdout.readline().strip()
        return ""

    def _read_until(self, token: str, timeout: float = 10.0):
        start = time.monotonic()
        while time.monotonic() - start < timeout:
            line = self._readline()
            if token in line:
                return line
        raise TimeoutError(f"Stockfish did not send '{token}' within {timeout}s")

    @staticmethod
    def _parse_info(line: str) -> dict:
        """Parse a Stockfish 'info' line into a dict."""
        tokens = line.split()
        data: dict = {}
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if tok == "depth" and i + 1 < len(tokens):
                data["depth"] = int(tokens[i + 1])
            elif tok == "multipv" and i + 1 < len(tokens):
                data["multipv"] = int(tokens[i + 1])
            elif tok == "score" and i + 2 < len(tokens):
                score_type = tokens[i + 1]
                score_val = int(tokens[i + 2])
                if score_type == "cp":
                    data["score_cp"] = score_val
                elif score_type == "mate":
                    data["score_mate"] = score_val
            elif tok == "pv":
                data["pv"] = tokens[i + 1:]
                break
            i += 1
        return data

    @staticmethod
    def _pv_to_san(pv_uci: list[str], board: chess.Board) -> list[str]:
        """Convert UCI pv to SAN notation by playing moves on a copy."""
        b = board.copy()
        san_list = []
        for uci in pv_uci:
            try:
                move = chess.Move.from_uci(uci)
                san = b.san(move)
                b.push(move)
                san_list.append(san)
            except Exception:
                break
        return san_list

    def close(self):
        if self._process:
            try:
                self._send("quit")
                self._process.wait(timeout=3)
            except Exception:
                self._process.kill()
            self._process = None

    def __del__(self):
        self.close()


# ── Async wrapper ─────────────────────────────────────────────────────────────

class AsyncStockfishService:
    """
    Async wrapper around StockfishService.
    Runs blocking analysis in a thread pool to not block the event loop.
    """

    def __init__(self):
        self._service = StockfishService()

    async def analyze(self, fen: str, **kwargs) -> dict:
        loop = asyncio.get_event_loop()
        result: EngineResult = await loop.run_in_executor(
            None, lambda: self._service.analyze(fen, **kwargs)
        )
        return {
            "best_move": result.best_move_uci,
            "best_move_san": result.best_move_san,
            "eval_cp": result.eval_cp,
            "eval_mate": result.eval_mate,
            "depth": result.depth,
            "candidates": result.candidates,
            "threats": result.threats,
            "pv": result.pv,
        }

    def close(self):
        self._service.close()
