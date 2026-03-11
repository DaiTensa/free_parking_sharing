# Guide de déploiement

Ce guide explique comment déployer l'infrastructure et les applications sur Azure.

## Vue d'ensemble

Le projet suit une approche en 3 étapes :
1. **Infrastructure** (Terraform) — créée une seule fois
2. **Applications** (Docker → ACR → Container Apps) — à chaque mise à jour du code
3. **Orchestration cloud** (Airflow cloud) — démarrée séparément

## Prérequis

- Azure CLI installé et connecté (`az login`)
- Terraform installé (v1.0+)
- Docker installé
- Souscription Azure (Azure for Students recommandé)

## Dockerfiles

Le projet contient 2 Dockerfiles applicatifs :

| Fichier | Service | Port |
|---------|---------|------|
| `Dockerfile.backend` | API FastAPI (multi-stage build) | 8000 |
| `Dockerfile.streamlit` | Frontend Streamlit | 8501 |

> Nominatim tourne sur une **VM Ubuntu IaaS** (Standard_B2s en dev, D2s_v3 en staging/prod) — pas dans un conteneur Azure.
> Airflow cloud est démarré via `orchestration_cloud/docker-compose.yaml` en local avec les credentials Azure CLI.

---

## Scripts de déploiement

### 1. `deploy_infra.sh` — Infrastructure Terraform

**Localisation** : `infrastructure/environments/dev/deploy_infra.sh`

Déploie l'infrastructure Azure complète via 9 modules Terraform :

| Module | Ressources créées |
|--------|-------------------|
| `resource_group` | Resource Group Azure |
| `networking` | VNet 10.0.0.0/16, 2 subnets, NSG, Public IP |
| `key_vault` | Key Vault, Secrets (DB/JWT/Nominatim), Managed Identity |
| `monitoring` | Log Analytics Workspace, Action Groups, Alertes |
| `database` | PostgreSQL Flexible Server |
| `data_lake` | ADLS Gen2, containers Bronze/Silver/Gold |
| `compute` | ACR (Basic), Container App Environment, Backend + Frontend apps |
| `vm_nominatim` | VM Ubuntu 22.04 (IaaS) pour Nominatim |
| `rbac` | Groupes Entra ID, assignments de rôles Storage/Key Vault/ACR |

**Usage** :
```bash
cd infrastructure/environments/dev
./deploy_infra.sh

# Avec déploiement des Container Apps (phase 2)
./deploy_infra.sh --apps
```

**Durée** : 15-20 minutes

**Equivalents manuels** :
```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
terraform output
```

### 2. `build_and_push_acr.sh` — Build et push Docker

**Localisation** : `scripts/build_and_push_acr.sh`

Orchestre :
1. Build + push Docker → ACR (frontend Streamlit par défaut)
2. Avec `--all` : build + push backend ET frontend

**Usage** :
```bash
# Frontend seulement (99% des cas)
./scripts/build_and_push_acr.sh

# Backend + frontend
./scripts/build_and_push_acr.sh --all
```

**Durée** : 5-10 minutes

### 3. Déploiement Airflow cloud

Airflow cloud s'exécute en local et se connecte à Azure via les credentials `az login` :

```bash
cd orchestration_cloud
docker compose up -d
```

Accéder à l'interface : http://localhost:8081

---

## Configuration Terraform

### Fichier `terraform.tfvars`

**Localisation** : `infrastructure/environments/dev/terraform.tfvars` (non commité)

```hcl
project_prefix = "freeparking-dev"
location       = "northeurope"
environment    = "dev"
created_by     = "Dai"
dev_ip_address = ""  # curl ifconfig.me

# Service Principal Airflow (optionnel — az login utilisé par défaut)
airflow_sp_client_id     = ""
airflow_sp_client_secret = ""
airflow_sp_object_id     = ""
```

> **Remarque** : La région `northeurope` est requise pour Azure for Students (restriction de politique régionale).

### Obtenir votre IP publique

```bash
curl ifconfig.me
```

---

## Workflow recommandé

### Premier déploiement

```bash
# 1. Infrastructure
cd infrastructure/environments/dev
./deploy_infra.sh

# 2. Vérifier les outputs (IPs, URLs)
terraform output

# 3. Build et push des images Docker
cd ../../..
./scripts/build_and_push_acr.sh --all

# 4. Démarrer l'orchestration cloud
cd orchestration_cloud
docker compose up -d
```

### Mises à jour du code backend uniquement

Le script `build_and_push_acr.sh` gère le re-build et le push vers ACR.

### Développement local

#### Prérequis

L'API utilise PostgreSQL (port **5436**) fourni par Docker via `orchestration/docker-compose.yaml`.
**PostgreSQL doit être démarré avant l'API**, sinon FastAPI plante au démarrage avec `ConnectionRefusedError`.

#### Procédure complète

```bash
# 1. Démarrer le conteneur PostgreSQL parking (port 5436)
cd orchestration
docker compose up -d parking-postgres
cd ..

# 2. Vérifier que le conteneur est bien démarré
docker ps | grep parking-postgres

# 3. Lancer l'API et le frontend de façon interactive
./start_services.sh

# 4. Accès aux services
#    API FastAPI :    http://localhost:8000
#    Swagger UI :     http://localhost:8000/docs
#    Frontend :       http://localhost:8501

# Arrêt des services
./stop_services.sh

# Arrêt du conteneur PostgreSQL (optionnel)
cd orchestration && docker compose stop parking-postgres
```

> **Note :** Le fichier `.env` à la racine doit contenir `DATABASE_URL=postgresql+asyncpg://parking_user:parking_secure_2024@localhost:5436/parking`.
> Si `parking.db` est absent, `start_services.sh` tentera d'initialiser une DB SQLite — ce comportement est ignoré quand PostgreSQL est configuré dans `.env`.

---

## Vérification du déploiement

### Infrastructure

```bash
cd infrastructure/environments/dev
terraform output
```

Outputs disponibles après `apply` :

```
database_server_fqdn       = "<project_prefix>-db.postgres.database.azure.com"
data_lake_name             = "<storage_account_name>"
data_lake_dfs_endpoint     = "https://<storage_account_name>.dfs.core.windows.net/"
key_vault_name             = "<project_prefix>-kv"
key_vault_uri              = "https://<project_prefix>-kv.vault.azure.net/"
managed_identity_client_id = "<valeur après deploy>"
nominatim_public_ip        = "<valeur après deploy>"
```

### API Backend

```bash
az containerapp show \
  --name backend-api \
  --resource-group freeparking-dev-rg \
  --query "properties.configuration.ingress.fqdn" -o tsv
```

L'API est accessible à : `https://<fqdn>/docs`

### Nominatim (VM)

```bash
# Tester le géocodage
curl "http://<nominatim_public_ip>:8080/search?q=Lille,France&format=json" | jq

# Statut de la VM
az vm show \
  --name nominatim-vm \
  --resource-group freeparking-dev-rg \
  --show-details --query powerState
```

---

## Environnements

| Paramètre | Dev | Staging | Prod |
|-----------|-----|---------|------|
| **Backend Terraform** | Local | Azure Storage | Azure Storage |
| **PostgreSQL** | B_Standard_B1ms | Standard_D2s_v3 | Standard_D4s_v3 |
| **Nominatim VM** | Standard_B2s | Standard_D2s_v3 | Standard_D4s_v3 |
| **Container Apps CPU** | 0.5 vCPU | 1.0 vCPU | 2.0 vCPU |
| **Storage Replication** | LRS | ZRS | GRS |
| **Log Retention** | 30 jours | 60 jours | 90 jours |
| **Backup** | — | Daily | Hourly |

### Déploiement Staging/Prod (backend remote)

```bash
cd infrastructure/environments/staging

terraform init \
  -backend-config="resource_group_name=terraform-state-rg" \
  -backend-config="storage_account_name=<tfstate_storage_account>" \
  -backend-config="container_name=tfstate" \
  -backend-config="key=staging.terraform.tfstate"

terraform plan -out=tfplan
terraform apply tfplan
```

---

## Authentification Airflow → Azure

**Méthode par défaut (Azure for Students)** : La session `az login` est montée en volume dans les conteneurs Airflow.

```yaml
# orchestration_cloud/docker-compose.yaml
volumes:
  - ${HOME}/.azure:/home/airflow/.azure:ro
```

`DefaultAzureCredential()` dans les DAGs détecte automatiquement la session CLI.

**Méthode alternative (Service Principal)** : Si les droits `Application Administrator` sont disponibles, renseigner `airflow_sp_*` dans `terraform.tfvars`. Terraform crée automatiquement les secrets Key Vault et les RBAC assignments.

---

## Destruction des ressources

```bash
cd infrastructure/environments/dev
./destroy_infra.sh
# Fait : terraform destroy → az group delete (fallback) → nettoyage state local

# Ou directement
terraform destroy -auto-approve
```

> **Attention** : Cette action est irréversible et supprime toutes les données.

---

## Dépannage courant

### Région non autorisée

**Symptôme** : `RequestDisallowedByAzure`

**Solution** : Utiliser `northeurope` ou `westeurope` dans `terraform.tfvars`.

### ACR non trouvé lors du build Docker

**Solution** : Déployer l'infrastructure d'abord avec `deploy_infra.sh`.

### Nominatim OOM Kill sur Container Apps

**Cause** : Container Apps est limité à 4 Go RAM ; Nominatim nécessite ~8 Go pendant l'ingestion PBF.

**Solution** : Nominatim tourne sur une VM IaaS (Standard_B2s minimum). Ne pas tenter de le déplacer vers Container Apps.

### Subscription désactivée

**Symptôme** : `ReadOnlyDisabledSubscription`

**Solution** : `az account show` pour vérifier le statut.
