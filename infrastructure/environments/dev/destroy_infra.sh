#!/bin/bash
# destroy_infra.sh - Destruction de l'infrastructure via Terraform uniquement
#
# IMPORTANT : utiliser exclusivement terraform destroy pour garder le state
# synchronise avec Azure. Ne jamais supprimer le Resource Group manuellement
# via az group delete, cela desynchronise terraform.tfstate.

set -e

echo "=========================================="
echo "Destruction de l'infrastructure Azure"
echo "=========================================="
echo ""

# Recuperer le nom du Resource Group depuis terraform.tfvars
RG_NAME=$(grep 'project_prefix' terraform.tfvars | cut -d'"' -f2)-rg

echo "Resource Group cible : $RG_NAME"
echo ""

# Confirmation obligatoire
read -p "Voulez-vous vraiment detruire toute l'infrastructure ? (yes/no): " CONFIRM
if [ "$CONFIRM" != "yes" ]; then
    echo "Destruction annulee"
    exit 0
fi

echo ""
echo "=========================================="
echo "Destruction via Terraform"
echo "=========================================="
echo ""

terraform destroy -auto-approve

echo ""
echo "=========================================="
echo "Destruction terminee"
echo "=========================================="
echo ""
echo "Etat : infrastrucure supprimee, state Terraform a jour"
echo ""
echo "Pour redéployer : ./deploy_infra.sh"
echo ""
