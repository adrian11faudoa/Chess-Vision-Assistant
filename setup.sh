#!/usr/bin/env bash
# Chess Vision Assistant — One-command setup
# Works fully offline after first docker pull
set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC} $1"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

echo ""
echo "♟  Chess Vision Assistant — Setup"
echo "=================================="
echo ""

# 1. Check Docker
command -v docker >/dev/null 2>&1 || error "Docker not found. Install from https://docs.docker.com/get-docker/"
command -v docker compose >/dev/null 2>&1 || error "Docker Compose not found."
info "Docker found: $(docker --version)"

# 2. Check model file
MODEL_PATH="./backend/models/chess_yolov8.pt"
if [ ! -f "$MODEL_PATH" ]; then
  warn "YOLOv8 model not found at $MODEL_PATH"
  warn "Run: bash scripts/download_model.sh  (see file for instructions)"
  warn "The app will start but piece recognition will not work without the model."
  echo ""
fi

# 3. Download Stockfish if not present in Docker layer (it's installed via apt in Dockerfile)
info "Stockfish will be installed inside Docker via apt-get."

# 4. Build images
info "Building Docker images..."
docker compose -f docker-compose.offline.yml build

# 5. Start services
info "Starting all services..."
docker compose -f docker-compose.offline.yml up -d

# 6. Wait for DB and run migrations
info "Waiting for database..."
sleep 8
docker compose -f docker-compose.offline.yml exec api alembic upgrade head || \
  warn "Migrations may have already run or DB not ready yet — retry with: docker compose exec api alembic upgrade head"

echo ""
echo "=================================="
info "Chess Vision Assistant is running!"
echo ""
echo "  Frontend:  http://localhost:3000"
echo "  API docs:  http://localhost:8000/docs"
echo "  MinIO UI:  http://localhost:9001  (minioadmin / minioadmin)"
echo "  Celery:    http://localhost:5555  (if flower is running)"
echo ""
echo "  Stop:  docker compose -f docker-compose.offline.yml down"
echo "  Logs:  docker compose -f docker-compose.offline.yml logs -f"
echo ""
