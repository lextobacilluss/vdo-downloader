#!/bin/bash
# ════════════════════════════════════════════════════
#  VDO Downloader — Setup & Run Script
#  Usage:  bash start.sh
# ════════════════════════════════════════════════════
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR="$SCRIPT_DIR/.venv"
PORT="${PORT:-8000}"

echo "🎬  VDO Downloader"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# ── 1. Python venv ────────────────────────────────
if [ ! -d "$VENV_DIR" ]; then
  echo "📦  สร้าง Virtual Environment..."
  python3 -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"

# ── 2. Install / upgrade deps ─────────────────────
echo "📥  ติดตั้ง dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

# ── 3. Check ffmpeg ───────────────────────────────
if ! command -v ffmpeg &>/dev/null; then
  echo "⚠️   ffmpeg ไม่พบ — กำลังติดตั้งด้วย Homebrew..."
  if command -v brew &>/dev/null; then
    brew install ffmpeg
  else
    echo "❌  กรุณาติดตั้ง ffmpeg ก่อน: brew install ffmpeg"
    exit 1
  fi
else
  echo "✅  ffmpeg พร้อมใช้งาน ($(ffmpeg -version 2>&1 | head -1 | awk '{print $3}'))"
fi

# ── 4. Create downloads dir ───────────────────────
mkdir -p "$SCRIPT_DIR/downloads"

# ── 5. Start server ───────────────────────────────
echo ""
echo "🚀  เปิดเซิร์ฟเวอร์ที่  http://localhost:${PORT}"
echo "    กด Ctrl+C เพื่อหยุด"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

exec uvicorn main:app --host 0.0.0.0 --port "$PORT" --reload
