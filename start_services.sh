#!/bin/bash

# Script de démarrage pour l'application Parking Sharing
# Usage: ./start_services.sh

echo "Démarrage des services Parking Sharing..."
echo ""

# Vérifier que l'environnement virtuel existe
if [ ! -d "venv" ]; then
    echo "Erreur: L'environnement virtuel n'existe pas"
    echo "Exécutez d'abord: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

# Vérifier que la base de données existe
if [ ! -f "parking.db" ]; then
    echo "La base de données n'existe pas encore"
    echo "Initialisation de la base de données..."
    ./venv/bin/python scripts/init_db.py
    echo ""
fi

# Demander à l'utilisateur quels services démarrer
echo "Quels services voulez-vous démarrer ?"
read -p "Démarrer l'API FastAPI ? (o/n) [o]: " start_api
start_api=${start_api:-o}

read -p "Démarrer le frontend Streamlit ? (o/n) [o]: " start_streamlit
start_streamlit=${start_streamlit:-o}

echo ""
echo "Note: Nominatim est maintenant géré par Airflow (orchestration/docker-compose.yaml)"
echo ""

# Démarrer l'API FastAPI
if [[ "$start_api" =~ ^[oO]$ ]]; then
    echo "Démarrage de l'API FastAPI (port 8000)..."
    ./venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 > logs/fastapi.log 2>&1 &
    FASTAPI_PID=$!
    echo $FASTAPI_PID > logs/fastapi.pid
    echo "API démarrée (PID: $FASTAPI_PID)"
    echo "Logs: logs/fastapi.log"
else
    echo "Démarrage de l'API ignoré."
fi
echo ""

# Attendre un peu si l'API a été démarrée
if [[ "$start_api" =~ ^[oO]$ ]]; then
    sleep 2
fi

# Démarrer Streamlit
if [[ "$start_streamlit" =~ ^[oO]$ ]]; then
    echo "Démarrage du frontend Streamlit (port 8501)..."
    cd streamlit_app && ../venv/bin/streamlit run app.py --server.port 8501 > ../logs/streamlit.log 2>&1 &
    STREAMLIT_PID=$!
    cd ..
    echo $STREAMLIT_PID > logs/streamlit.pid
    echo "Frontend démarré (PID: $STREAMLIT_PID)"
    echo "Logs: logs/streamlit.log"
else
    echo "Démarrage du frontend ignoré."
fi
echo ""

echo "Opérations terminées !"
echo ""
echo "Accès aux services (si démarrés):"
if [[ "$start_api" =~ ^[oO]$ ]]; then
    echo "• API FastAPI:    http://localhost:8000"
    echo "• Swagger UI:     http://localhost:8000/docs"
fi
echo ""
echo "Commandes utiles:"
echo "• Arrêter:        ./stop_services.sh"
if [[ "$start_api" =~ ^[oO]$ ]]; then
    echo "• Voir les logs API:  tail -f logs/fastapi.log"
fi
if [[ "$start_streamlit" =~ ^[oO]$ ]]; then
    echo "• Voir les logs App:  tail -f logs/streamlit.log"
fi
echo ""
echo "Pour Nominatim et Airflow, utilisez:"
echo "  cd orchestration && docker compose -f ../orchestration/docker-compose.yaml up -d"
echo ""
