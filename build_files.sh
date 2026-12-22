#!/bin/bash
set -euo pipefail

PYTHON_BIN="python3.12"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  PYTHON_BIN="python3"
fi

echo "Instalando dependencias con $PYTHON_BIN..."
"$PYTHON_BIN" -m pip install -r requirements.txt

echo "Recolectando archivos estaticos..."
"$PYTHON_BIN" manage.py collectstatic --noinput --clear

if [ "${RUN_MIGRATIONS_ON_BUILD:-0}" = "1" ] && [ -n "${DATABASE_URL:-}" ]; then
  echo "Aplicando migraciones..."
  "$PYTHON_BIN" manage.py migrate --noinput
fi

echo "Build finalizado."
