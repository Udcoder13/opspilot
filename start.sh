#!/usr/bin/env bash
# Hosted start: Django stays private on 127.0.0.1, only Streamlit is public.
set -e
export OPSPILOT_API_URL=http://127.0.0.1:8000/api
python manage.py migrate --noinput
python manage.py index_knowledge_base || echo "WARNING: knowledge base indexing failed"
gunicorn config.wsgi --bind 127.0.0.1:8000 --workers 1 --threads 4 --timeout 240 &
exec streamlit run frontend/app.py --server.address 0.0.0.0 --server.port "${PORT:-8501}" --server.headless true
