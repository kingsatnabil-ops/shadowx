#!/usr/bin/env bash
# ShadowX — installeur local facile (Linux / macOS)
# Idempotent : relançable sans danger, ne réinstalle rien d'inutile.
# Ne fait AUCUNE installation globale / système :
#   - python3 et ffmpeg doivent déjà être présents (on te dit comment les
#     obtenir s'ils manquent, on ne les installe pas à ta place) ;
#   - la seule dépendance Python requise par le code est Pillow
#     (voir requirements.txt) ; si elle est déjà là, on ne crée même pas
#     d'environnement virtuel. Sinon, on crée un venv LOCAL (.venv/)
#     dans ce dossier et on y installe Pillow, rien d'autre.
# Usage :
#   ./install.sh            installation (ou simple vérification si tout est là)
#   ./install.sh --check    vérification seulement, n'écrit rien, n'installe rien
#   ./install.sh --dry-run  idem --check
set -u
cd "$(dirname "$0")" || exit 1

MODE="install"
case "${1:-}" in
  --check|--dry-run) MODE="check" ;;
  "" ) ;;
  -h|--help)
    echo "Usage : ./install.sh [--check|--dry-run]"
    echo "  (sans option)  installe ce qui manque, en local uniquement"
    echo "  --check        vérifie seulement, n'écrit et n'installe rien"
    exit 0 ;;
  *) echo "Option inconnue : $1 (essaie --help)"; exit 2 ;;
esac

echo "=== ShadowX — installation locale ==="
[ "$MODE" = "check" ] && echo "(mode vérification : rien ne sera écrit ni installé)"
echo

MANQUE=0

# --- 1. Python 3 -------------------------------------------------------------
PY=""
if command -v python3 >/dev/null 2>&1; then
  PY="python3"
  echo "[OK]      Python : $(python3 --version 2>&1) ($(command -v python3))"
  if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)'; then
    echo "[ATTENTION] Python 3.9 ou plus récent est recommandé."
  fi
else
  echo "[MANQUE]  python3 introuvable."
  echo "          Installe Python 3 depuis https://www.python.org/downloads/"
  echo "          (Linux : sudo apt install python3 python3-venv ; macOS : brew install python)"
  MANQUE=1
fi

# --- 2. ffmpeg + ffprobe ------------------------------------------------------
for OUTIL in ffmpeg ffprobe; do
  if command -v "$OUTIL" >/dev/null 2>&1; then
    echo "[OK]      $OUTIL : $("$OUTIL" -version 2>/dev/null | head -n 1)"
  else
    echo "[MANQUE]  $OUTIL introuvable (requis pour lire/personnaliser les vidéos)."
    echo "          Linux : sudo apt install ffmpeg ; macOS : brew install ffmpeg ;"
    echo "          Windows : winget install Gyan.FFmpeg — puis relance ce script."
    MANQUE=1
  fi
done

# --- 3. Pillow, seule dépendance Python requise -------------------------------
# (segno est optionnel : QR code, sinon repli texte — on ne l'installe pas.)
PILLOW_OK=0
PYTHON_A_UTILISER=""
if [ -n "$PY" ] && python3 -c 'import PIL' >/dev/null 2>&1; then
  PILLOW_OK=1
  PYTHON_A_UTILISER="python3"
  echo "[OK]      Pillow déjà installé : $(python3 -c 'import PIL; print(PIL.__version__)') — rien à installer."
elif [ -x ".venv/bin/python" ] && .venv/bin/python -c 'import PIL' >/dev/null 2>&1; then
  PILLOW_OK=1
  PYTHON_A_UTILISER=".venv/bin/python"
  echo "[OK]      Pillow présent dans l'environnement local .venv/ — rien à installer."
fi

if [ "$PILLOW_OK" -eq 0 ]; then
  if [ "$MODE" = "check" ]; then
    echo "[MANQUE]  Pillow absent : ./install.sh créera un venv local (.venv/)"
    echo "          et y installera Pillow (gratuit, ~quelques Mo). Rien en global."
    MANQUE=1
  elif [ -n "$PY" ]; then
    if [ ! -x ".venv/bin/python" ]; then
      echo "[..]      Création de l'environnement local .venv/ ..."
      if ! python3 -m venv .venv; then
        echo "[ERREUR]  Création du venv impossible."
        echo "          Linux : sudo apt install python3-venv, puis relance ce script."
        exit 1
      fi
    else
      echo "[OK]      Environnement local .venv/ déjà présent (réutilisé)."
    fi
    echo "[..]      Installation de Pillow dans .venv/ (seule dépendance requise) ..."
    if .venv/bin/python -m pip install --quiet --upgrade pip Pillow \
       && .venv/bin/python -c 'import PIL' >/dev/null 2>&1; then
      PILLOW_OK=1
      PYTHON_A_UTILISER=".venv/bin/python"
      echo "[OK]      Pillow installé dans .venv/ : $(.venv/bin/python -c 'import PIL; print(PIL.__version__)')"
    else
      echo "[ERREUR]  Installation de Pillow échouée (réseau ?). Réessaie, ou :"
      echo "          .venv/bin/python -m pip install Pillow"
      exit 1
    fi
  fi
fi

echo
if [ "$MANQUE" -ne 0 ] || [ "$PILLOW_OK" -eq 0 ]; then
  echo "=== Il manque encore quelque chose (voir ci-dessus). ==="
  echo "Corrige le point [MANQUE], puis relance : ./install.sh"
  exit 1
fi

echo "=== ShadowX est prêt. Prochaines étapes (2 minutes) ==="
echo "  1. Voir le catalogue :   $PYTHON_A_UTILISER shadowx.py list"
echo "  2. Chercher un clip :    $PYTHON_A_UTILISER shadowx.py search \"bijou tennis\""
echo "  3. Voir les compteurs :  $PYTHON_A_UTILISER shadowx.py stats"
echo "Guide complet pour testeurs : README-TESTEURS.md"
echo "Agent IA (Claude MCP / ChatGPT API / CLI) : AGENT-ACCESS.md"
echo "  $PYTHON_A_UTILISER shadowx_agent.py capabilities"
exit 0
