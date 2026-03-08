#!/bin/bash

# Script d'arrêt pour l'application Parking Sharing
# Usage: ./stop_services.sh

echo "Arrêt des services Parking Sharing..."
echo ""

# Arrêter FastAPI
if [ -f "logs/fastapi.pid" ]; then
    FASTAPI_PID=$(cat logs/fastapi.pid)
    if ps -p $FASTAPI_PID > /dev/null 2>&1; then
        echo "Arrêt de l'API FastAPI (PID: $FASTAPI_PID)..."
        kill $FASTAPI_PID
        echo "API arrêtée"
    else
        echo "API déjà arrêtée"
    fi
    rm logs/fastapi.pid
else
    echo "Aucun PID trouvé pour l'API"
    # Essayer de tuer par nom de processus
    pkill -f "uvicorn app.main:app" && echo "API arrêtée (par nom)"
fi

echo ""

# Arrêter Streamlit
if [ -f "logs/streamlit.pid" ]; then
    STREAMLIT_PID=$(cat logs/streamlit.pid)
    if ps -p $STREAMLIT_PID > /dev/null 2>&1; then
        echo "Arrêt du frontend Streamlit (PID: $STREAMLIT_PID)..."
        kill $STREAMLIT_PID
        echo "Frontend arrêté"
    else
        echo "Frontend déjà arrêté"
    fi
    rm logs/streamlit.pid
else
    echo "Aucun PID trouvé pour le frontend"
    # Essayer de tuer par nom de processus
    pkill -f "streamlit run" && echo "Frontend arrêté (par nom)"
fi

echo ""
echo "Note: Nominatim est géré par Airflow (orchestration/docker-compose.yaml)"
echo "Pour arrêter Nominatim et Airflow:"
echo "  docker compose -f orchestration/docker-compose.yaml down"
echo ""
echo "Tous les services sont arrêtés"
echo ""
