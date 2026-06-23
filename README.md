# ♟ Chess Vision Assistant

AI-powered chess position analysis from board photos — digital or real-world. Fully offline capable.

## Quick Start (Offline)

```bash
# 1. Run setup (builds Docker images, starts all services, runs migrations)
bash setup.sh

# 2. Open the app
open http://localhost:3000
```

That's it. No external API keys required to run the app.

## Model Setup (Required for piece recognition)

The YOLOv8 chess piece model is NOT included — it must be trained or downloaded separately:

```bash
bash scripts/download_model.sh   # shows instructions
```

Or train your own:
```bash
python scripts/prepare_dataset.py --src data/raw --dst data/chess_pieces --augment
python scripts/train_model.py --epochs 100 --device cuda
# Model saves to: backend/models/chess_yolov8.pt
```

## Services

| Service    | URL                          | Credentials          |
|------------|------------------------------|----------------------|
| App        | http://localhost:3000        | —                    |
| API docs   | http://localhost:8000/docs   | —                    |
| MinIO UI   | http://localhost:9001        | minioadmin/minioadmin|
| PostgreSQL | localhost:5432               | chess/chess          |
| Redis      | localhost:6379               | —                    |

## Commands

```bash
# Start
docker compose -f docker-compose.offline.yml up -d

# Stop
docker compose -f docker-compose.offline.yml down

# Logs
docker compose -f docker-compose.offline.yml logs -f api
docker compose -f docker-compose.offline.yml logs -f worker

# Run migrations manually
docker compose -f docker-compose.offline.yml exec api alembic upgrade head

# Run tests
docker compose -f docker-compose.offline.yml exec api pytest tests/ -v
```

## Tech Stack

| Layer    | Tech                                          |
|----------|-----------------------------------------------|
| Frontend | Next.js 14, React 18, TypeScript, TailwindCSS |
| Backend  | FastAPI, Celery, Redis                        |
| AI/CV    | YOLOv8, OpenCV, Pillow, NumPy                 |
| Chess    | python-chess, Stockfish 16                    |
| Storage  | PostgreSQL, Redis, MinIO (S3-compatible)       |
| Infra    | Docker Compose, Nginx                         |
