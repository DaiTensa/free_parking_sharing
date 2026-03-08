#!/bin/bash
# setup_orchestration_env.sh - Génère le fichier .env pour Airflow depuis Terraform

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$PROJECT_ROOT/orchestration_cloud/.env"

echo "=========================================="
echo "⚙️ Génération automatique de l'environnement Airflow"
echo "=========================================="
echo ""

cd "$PROJECT_ROOT/infrastructure/environments/dev"

echo "🔍 Récupération des outputs Terraform..."
DB_HOST=$(terraform output -raw database_server_fqdn)
DB_NAME=$(terraform output -raw database_name)
KV_NAME=$(terraform output -raw key_vault_name)
STORAGE_ACCOUNT=$(terraform output -raw data_lake_name)
RG_NAME=$(terraform output -raw resource_group_name)
NOMINATIM_VM_NAME=$(terraform output -raw nominatim_vm_name 2>/dev/null || echo "freeparking-dev-nominatim-vm")

if [ -z "$DB_HOST" ] || [ -z "$KV_NAME" ]; then
    echo "❌ Erreur: Impossible de lire le state Terraform. Lancez ./deploy_infra.sh d'abord."
    exit 1
fi

echo "🔑 Récupération des secrets depuis Azure Key Vault ($KV_NAME)..."
DB_PASS=$(az keyvault secret show --name db-password --vault-name "$KV_NAME" --query value -o tsv)

echo "☁️ Récupération de la clé du compte de stockage ($STORAGE_ACCOUNT)..."
STORAGE_KEY=$(az storage account keys list --account-name "$STORAGE_ACCOUNT" --query "[0].value" -o tsv)

echo "📝 Écriture du fichier $ENV_FILE..."

cat > "$ENV_FILE" << EOF
# FICHIER GÉNÉRÉ AUTOMATIQUEMENT PAR setup_orchestration_env.sh
AIRFLOW_UID=1000
AIRFLOW__CORE__LOAD_EXAMPLES=False

# --- Connexion Azure Storage (ADLS Gen2) ---
AZURE_STORAGE_ACCOUNT=$STORAGE_ACCOUNT
AZURE_STORAGE_KEY=$STORAGE_KEY

# --- PostgreSQL Azure Flexible Server ---
POSTGRES_HOST=$DB_HOST
POSTGRES_PORT=5432
POSTGRES_DB=$DB_NAME
POSTGRES_AIRFLOW_USER=pgadmin
POSTGRES_AIRFLOW_PASSWORD='$DB_PASS'

# --- Azure (VM Nominatim IaaS) ---
AZURE_RESOURCE_GROUP=$RG_NAME
NOMINATIM_VM_NAME=$NOMINATIM_VM_NAME

# --- Airflow Admin ---
AIRFLOW_WWW_USER_USERNAME=airflow
AIRFLOW_WWW_USER_PASSWORD=airflow
EOF

echo "✅ Fichier .env généré avec succès !"
echo ""
echo "🚀 Vous pouvez maintenant lancer Airflow :"
echo "cd orchestration_cloud"
echo "docker-compose up -d"
