#!/bin/bash
# ═══════════════════════════════════════════════════════
#  Robot de Trading Pédagogique — Lanceur Mac/Linux
#  Rendre exécutable : chmod +x start.sh
#  Puis double-clic ou ./start.sh
# ═══════════════════════════════════════════════════════

cd "$(dirname "$0")"
python3 launcher.py &
