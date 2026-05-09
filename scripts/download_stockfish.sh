#!/usr/bin/env bash
# Download Stockfish 16 binary for Linux/macOS
set -e

STOCKFISH_VERSION="16"
OS=$(uname -s)
ARCH=$(uname -m)
DEST="./docker/stockfish"

mkdir -p "$DEST"

if [[ "$OS" == "Linux" ]]; then
    if [[ "$ARCH" == "x86_64" ]]; then
        URL="https://github.com/official-stockfish/Stockfish/releases/download/sf_${STOCKFISH_VERSION}/stockfish-ubuntu-x86-64-avx2.tar"
    else
        URL="https://github.com/official-stockfish/Stockfish/releases/download/sf_${STOCKFISH_VERSION}/stockfish-ubuntu-x86-64.tar"
    fi
elif [[ "$OS" == "Darwin" ]]; then
    URL="https://github.com/official-stockfish/Stockfish/releases/download/sf_${STOCKFISH_VERSION}/stockfish-macos-m1-apple-silicon.tar"
fi

echo "Downloading Stockfish ${STOCKFISH_VERSION} from ${URL}..."
curl -L "$URL" -o /tmp/stockfish.tar
tar -xf /tmp/stockfish.tar -C /tmp/
find /tmp -name "stockfish*" -type f -perm /111 | head -1 | xargs -I{} cp {} "$DEST/stockfish"
chmod +x "$DEST/stockfish"
rm /tmp/stockfish.tar

echo "✅ Stockfish installed at $DEST/stockfish"
"$DEST/stockfish" bench 128 1 5 default time 2>&1 | tail -5
