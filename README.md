# ♟ AI Chess Vision Assistant

Production-grade chess position analysis from board photos — digital or real-world.

## Features
- Drag-and-drop image upload (screenshots, photos, URLs)
- Automatic board detection with perspective correction
- YOLOv8 piece recognition (13 classes: 6 white + 6 black + empty)
- FEN reconstruction + validation via python-chess
- Stockfish 16 integration — depth 20+, multi-PV, NNUE
- Best move overlay on board visualization
- Evaluation bar + candidate move list
- Threat detection and PGN export
- Live screen monitoring mode (WebSocket)
- Supports chess.com, lichess, OTB photos

## Tech Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js 14, React 18, TypeScript, TailwindCSS, Zustand |
| Backend | FastAPI, Celery, Redis |
| AI/CV | YOLOv8, OpenCV, Pillow, NumPy |
| Chess | python-chess, Stockfish 16 |
| DB | PostgreSQL, Redis, S3 |
| Infra | Docker Compose, Nginx, GitHub Actions |

## Quick Start

```bash
# 1. Clone & configure
cp .env.example .env

# 2. Download Stockfish binary
./scripts/download_stockfish.sh

# 3. Download/train YOLOv8 model
./scripts/download_model.sh

# 4. Start all services
docker compose up -d

# 5. Frontend dev
cd frontend && npm install && npm run dev
```

Open http://localhost:3000

## API Docs
FastAPI auto-docs: http://localhost:8000/docs

## Architecture
See `docs/architecture.md` for full system design.
