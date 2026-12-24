#!/bin/bash
# Starts the API. The host can set PORT; the default is 8080.
PORT=${PORT:-8080}

echo "Starting application on port $PORT"

# Run uvicorn
exec uvicorn app.main:app --host 0.0.0.0 --port $PORT
