#!/usr/bin/env bash
# Hosted start: Django stays private on 127.0.0.1, only Streamlit is public.
set -e
export PORT="${PORT:-10000}"
export OPSPILOT_API_URL=http://127.0.0.1:8000/api
unset GUNICORN_CMD_ARGS  # Render's defaults are meant for a public Django app
python manage.py migrate --noinput
python manage.py index_knowledge_base || echo "WARNING: knowledge base indexing failed"

# Start Django only after Streamlit is listening, so Render picks Streamlit's port.
(
  until (echo > "/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; do sleep 1; done
  exec gunicorn config.wsgi --bind 127.0.0.1:8000 --workers 1 --threads 4 --timeout 240
) &

exec streamlit run frontend/app.py --server.address 0.0.0.0 --server.port "$PORT" --server.headless true
