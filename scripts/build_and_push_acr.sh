#!/bin/bash
# build_and_push_acr.sh - Build, Push et Redéploiement des images vers Azure Container Registry
#
# Pré-requis : Phase 1 du Terraform doit être déployée (Core Infra)
#
# SOLUTION au problème "latest ne force pas de nouvelle révision" :
# On tague chaque build avec un timestamp unique (ex: 20260308-143022).
# Azure voit un nouveau tag → crée une nouvelle révision → pull vraiment la nouvelle image.
# On pousse aussi le tag "latest" pour rester compatible avec Terraform.

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# Tag unique basé sur la date et l'heure — garanti différent à chaque build
BUILD_TAG=$(date +"%Y%m%d-%H%M%S")

echo "=========================================="
echo "Build et Push des Images Docker vers Azure"
echo "Tag de build : $BUILD_TAG"
echo "=========================================="
echo ""

# 1. Récupération du login server ACR et du resource group via Terraform
echo "Récupération de l'ACR depuis Terraform..."
cd infrastructure/environments/dev
ACR_LOGIN_SERVER=$(terraform output -raw container_registry_login_server 2>/dev/null || echo "")
RESOURCE_GROUP=$(terraform output -raw resource_group_name 2>/dev/null || echo "")

if [ -z "$ACR_LOGIN_SERVER" ]; then
    echo "Erreur: Impossible de récupérer le nom de l'ACR."
    echo "Assurez-vous d'avoir exécuté ./deploy_infra.sh au moins une fois (Phase 1)."
    exit 1
fi

ACR_NAME=$(echo "$ACR_LOGIN_SERVER" | cut -d'.' -f1)
cd "$PROJECT_ROOT"

echo "Registry trouvé : $ACR_LOGIN_SERVER"
echo "Resource Group  : $RESOURCE_GROUP"
echo ""

# 2. Authentification Azure CLI vers l'ACR
echo "Connexion à ACR ($ACR_NAME)..."
az acr login --name "$ACR_NAME"

echo ""
echo "Démarrage des builds..."

# 3. Backend (FastAPI)
echo "------------------------------------------"
echo "1/2 - Build BACKEND"
echo "------------------------------------------"
docker build -f Dockerfile.backend -t parking-backend:latest .
# On pousse DEUX tags : latest (pour Terraform) + timestamp (pour forcer le redéploiement)
docker tag parking-backend:latest "$ACR_LOGIN_SERVER/backend:latest"
docker tag parking-backend:latest "$ACR_LOGIN_SERVER/backend:$BUILD_TAG"
docker push "$ACR_LOGIN_SERVER/backend:latest"
docker push "$ACR_LOGIN_SERVER/backend:$BUILD_TAG"
echo "  backend poussé : latest + $BUILD_TAG"

# 4. Streamlit (Frontend)
echo "------------------------------------------"
echo "2/2 - Build STREAMLIT FRONTEND"
echo "------------------------------------------"
docker build -f Dockerfile.streamlit -t parking-frontend:latest .
docker tag parking-frontend:latest "$ACR_LOGIN_SERVER/frontend:latest"
docker tag parking-frontend:latest "$ACR_LOGIN_SERVER/frontend:$BUILD_TAG"
docker push "$ACR_LOGIN_SERVER/frontend:latest"
docker push "$ACR_LOGIN_SERVER/frontend:$BUILD_TAG"
echo "  frontend poussé : latest + $BUILD_TAG"

echo ""
echo "=========================================="
echo "Images poussées — Forçage du redéploiement"
echo "=========================================="
echo ""
echo "Le tag '$BUILD_TAG' est unique → Azure crée une nouvelle révision → pull garanti."
echo ""

# 5. Redéploiement avec le tag UNIQUE (pas latest !)
# Par défaut on ne redéploie QUE le frontend — le backend ne change presque jamais
# Pour redéployer le backend aussi : ./scripts/build_and_push_acr.sh --all
REDEPLOY_BACKEND=false
if [ "$1" == "--all" ]; then
    REDEPLOY_BACKEND=true
    echo "Mode --all : redéploiement backend + frontend"
else
    echo "Mode par défaut : redéploiement frontend uniquement (--all pour inclure le backend)"
fi
echo ""

if [ -n "$RESOURCE_GROUP" ]; then
    if [ "$REDEPLOY_BACKEND" == "true" ]; then
        BACKEND_EXISTS=$(az containerapp show --name "backend-api" --resource-group "$RESOURCE_GROUP" --query "name" -o tsv 2>/dev/null || echo "")
        if [ -n "$BACKEND_EXISTS" ]; then
            echo "Redéploiement backend-api avec tag $BUILD_TAG..."
            az containerapp update \
                --name "backend-api" \
                --resource-group "$RESOURCE_GROUP" \
                --image "$ACR_LOGIN_SERVER/backend:$BUILD_TAG" \
                --output none
            echo "  backend-api redéployé"
        else
            echo "  backend-api non trouvé (pas encore déployé via Terraform)"
        fi
    fi

    FRONTEND_EXISTS=$(az containerapp show --name "frontend-streamlit" --resource-group "$RESOURCE_GROUP" --query "name" -o tsv 2>/dev/null || echo "")
    if [ -n "$FRONTEND_EXISTS" ]; then
        echo "Redéploiement frontend-streamlit avec tag $BUILD_TAG..."
        az containerapp update \
            --name "frontend-streamlit" \
            --resource-group "$RESOURCE_GROUP" \
            --image "$ACR_LOGIN_SERVER/frontend:$BUILD_TAG" \
            --output none
        echo "  frontend-streamlit redéployé"
    else
        echo "  frontend-streamlit non trouvé (pas encore déployé via Terraform)"
    fi

    echo ""
    echo "Attente que la nouvelle révision soit active..."
    sleep 10
    az containerapp revision list \
        --name "frontend-streamlit" \
        --resource-group "$RESOURCE_GROUP" \
        --query "[].{revision:name, created:properties.createdTime, active:properties.active, traffic:properties.trafficWeight}" \
        -o table 2>/dev/null || true
else
    echo "Resource group non trouvé — lancez manuellement : ./deploy_infra.sh --apps"
fi

echo ""
echo "=========================================="
echo "Terminé ! Actualisez le navigateur (Ctrl+Shift+R)"
echo "=========================================="
