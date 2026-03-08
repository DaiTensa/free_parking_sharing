#!/bin/bash
# deploy_infra.sh - Déploie l'infrastructure Azure via Terraform

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Déploiement de l'infrastructure Azure..."
echo ""

# 1. Traitement des arguments
DEPLOY_APPS="false"
if [ "$1" == "--apps" ]; then
    echo "Mode Applications activé (Phase 3)"
    DEPLOY_APPS="true"
else
    echo "Mode Infrastructure Core (Phase 1)"
fi

export TF_VAR_deploy_apps=$DEPLOY_APPS

# 2. Validation
echo ""
echo "Validation de la configuration Terraform..."
terraform validate

# 2. Plan
echo ""
echo "Génération du plan Terraform..."
terraform plan -out=tfplan

# 3. Apply
echo ""
echo "Application du plan..."
terraform apply tfplan

# 4. Outputs
echo ""
echo "Outputs de l'infrastructure:"
terraform output

echo ""
echo "Infrastructure déployée avec succès!"
