# Infrastructure Terraform - Free Parking Sharing

Architecture modulaire avec 3 environnements (dev, staging, prod) et 7 modules réutilisables.

> [!NOTE]
> Cette documentation couvre les étapes de création et déploiement de l'infrastructure modulaire Terraform pour le projet Free Parking Sharing.

## Table des Matières

- [Structure](#structure)
- [État Actuel](#état-actuel)
- [Scripts de Déploiement](#scripts-de-déploiement)
- [Guide par Environnement](#guide-par-environnement)
- [Modules](#modules)
- [Dimensionnement](#dimensionnement)
- [Commandes Utiles](#commandes-utiles)

---

## Structure

```
infrastructure/
├── environments/             # Configurations par environnement
│   ├── dev/                  # Developpement
│   │   ├── main.tf           # Orchestration des modules
│   │   ├── variables.tf      # Variables d'entree
│   │   ├── provider.tf       # Configuration Azure provider
│   │   ├── outputs.tf        # Outputs consolides
│   │   ├── backend.tf        # Backend local
│   │   ├── terraform.tfvars  # Valeurs dev (non commite)
│   │   ├── terraform.tfvars.example  # Template
│   │   ├── deploy_infra.sh   # Script de deploiement
│   │   └── destroy_infra.sh  # Script de destruction
│   ├── staging/              # Pre-production (backend Azure Storage)
│   └── prod/                 # Production (backend Azure Storage)
├── modules/                  # Modules reutilisables
│   ├── resource_group/       # Resource Group Azure
│   ├── networking/           # VNet, subnets, NSG, Public IP
│   ├── key_vault/            # Key Vault + Secrets + Managed Identity + SP Airflow
│   ├── monitoring/           # Log Analytics + Alerts
│   ├── data_lake/            # ADLS Gen2 Medallion (Bronze/Silver/Gold)
│   ├── database/             # PostgreSQL Flexible Server
│   └── compute/              # Container Apps + ACR
└── old_monolithic_structure/ # Archive de l'ancienne structure
```

---

## État Actuel

### Modules complétés : 7/7

| Module | Status | Description |
|--------|--------|-------------|
| **resource_group** | | Resource Group avec tags standards |
| **networking** | | VNet, 2 Subnets, NSG, Public IP |
| **key_vault** | | Key Vault, Secrets, Managed Identity |
| **monitoring** | | Log Analytics, Action Groups, Alertes |
| **database** | | PostgreSQL Flexible Server |
| **data_lake** | | ADLS Gen2 (Bronze/Silver/Gold) |
| **compute** | | ACR, Container App Environment, Container App |

### Infrastructure validee

```bash
terraform plan
# Plan: 41 resources to add, 0 to change, 0 to destroy
```

### Outputs apres apply

```
database_server_fqdn       = "freeparking-dev-db.postgres.database.azure.com"
data_lake_name             = "freeparkingdev78658"
data_lake_dfs_endpoint     = "https://freeparkingdev78658.dfs.core.windows.net/"
key_vault_name             = "freeparking-dev-kv"
key_vault_uri              = "https://freeparking-dev-kv.vault.azure.net/"
managed_identity_client_id = "<valeur apres deploy>"
nominatim_public_ip        = "<valeur apres deploy>"
```

> [!NOTE]
> Pour consulter les étapes détaillées de développement, voir [`../etapes_realisees/infrastructure/`](../etapes_realisees/infrastructure/)

---

## Scripts de Déploiement

Pour simplifier le déploiement, trois scripts Bash sont disponibles dans le projet :

### `deploy_infra.sh` - Infrastructure uniquement

**Localisation** : `infrastructure/environments/dev/deploy_infra.sh`

Déploie uniquement l'infrastructure Azure via Terraform.

```bash
cd environments/dev
./deploy_infra.sh
```

**Équivalent manuel** :
```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
terraform output
```

### Workflow recommandé

**Premier déploiement (infrastructure)** :
```bash
cd infrastructure/environments/dev
./deploy_infra.sh
```

**Mises à jour code backend uniquement** :
```bash
cd ../../../  # Retour à la racine du projet
./deploy_backend.sh
```

**Déploiement complet (infra + backend)** :
```bash
./deploy_all.sh  # À la racine du projet
```

> [!TIP]
> Voir [`docs/deployment_guide.md`](../docs/deployment_guide.md) pour plus de détails sur le workflow de déploiement.

---

## Guide par Environnement

### Environnement Dev 🛠️

**Objectif:** Tests rapides et développement local

#### Configuration

| Paramètre | Valeur |
|-----------|--------|
| Préfixe | `freeparking-dev` |
| Location | `northeurope` |
| Backend | Local (`terraform.tfstate`) |
| PostgreSQL | `B_Standard_B1ms` |
| Nominatim VM | `Standard_B2s` |
| Storage | LRS |
| Log Retention | 30 jours |

#### Authentification

**Méthode:** Azure CLI (automatique)

```bash
# Vérifier la connexion
az account show

# Se connecter si nécessaire
az login
```

Terraform utilise automatiquement le token Azure CLI stocké dans `~/.azure/`.

#### Déploiement Complet

```bash
# 1. Naviguer vers l'environnement dev
cd infrastructure/environments/dev

# 2. Initialiser Terraform (télécharge providers)
terraform init

# 3. Formater les fichiers
terraform fmt

# 4. Valider la configuration
terraform validate

# 5. Voir le plan de déploiement (dry-run)
terraform plan

# 6. Sauvegarder le plan
terraform plan -out=tfplan

# 7. Appliquer le plan (crée les ressources)
terraform apply tfplan

# 8. Voir les outputs (IPs, IDs, etc.)
terraform output

# 9. Voir un output spécifique
terraform output nominatim_public_ip
```

#### Vérification sur Azure

Après déploiement, vérifier sur le portail Azure:
- Resource Group: `freeparking-dev-rg` dans northeurope
- VNet: `freeparking-dev-vnet` avec 2 subnets
- NSG: `nominatim-nsg` avec règles HTTP/HTTPS/SSH
- Public IP: `nominatim-public-ip`

#### Destruction

```bash
# Détruire toutes les ressources (IRRÉVERSIBLE)
terraform destroy

# Ou avec confirmation automatique
terraform destroy -auto-approve
```

> [!CAUTION]
> `terraform destroy` supprime TOUTES les ressources creees par Terraform. Le fichier `terraform.tfstate` garde la trace, ne le supprimez pas tant que les ressources existent!

#### Script de destruction recommande

```bash
cd infrastructure/environments/dev
./destroy_infra.sh
# Fait : terraform destroy -> az group delete (fallback) -> nettoyage state local
```

---

### Environnement Staging 🧪

**Objectif:** Tests d'intégration et validation pré-production

#### Configuration

| Paramètre | Valeur |
|-----------|--------|
| Préfixe | `freeparking-stg` |
| Location | `northeurope` |
| Backend | Azure Storage (remote) |
| PostgreSQL | `Standard_D2s_v3` |
| Nominatim VM | `Standard_D2s_v3` |
| Storage | ZRS |
| Log Retention | 60 jours |
| Backup | Daily |

#### Setup Backend (une seule fois)

```bash
# Créer le Resource Group pour le state
az group create \
  --name terraform-state-rg \
  --location northeurope

# Créer le Storage Account
az storage account create \
  --name tfstatefreeparking \
  --resource-group terraform-state-rg \
  --sku Standard_LRS \
  --encryption-services blob

# Créer le container
az storage container create \
  --name tfstate \
  --account-name tfstatefreeparking
```

#### Déploiement

```bash
cd infrastructure/environments/staging

# Initialiser avec backend remote
terraform init \
  -backend-config="resource_group_name=terraform-state-rg" \
  -backend-config="storage_account_name=tfstatefreeparking" \
  -backend-config="container_name=tfstate" \
  -backend-config="key=staging.terraform.tfstate"

# Déployer
terraform plan -out=tfplan
terraform apply tfplan
```

---

### Environnement Prod 

**Objectif:** Application en production avec données réelles

#### Configuration

| Paramètre | Valeur |
|-----------|--------|
| Préfixe | `freeparking-prd` |
| Location | `northeurope` |
| Backend | Azure Storage (remote) |
| PostgreSQL | `Standard_D4s_v3` |
| Nominatim VM | `Standard_D4s_v3` |
| Storage | GRS (géo-répliqué) |
| Log Retention | 90 jours |
| Backup | Hourly |

#### Déploiement

```bash
cd infrastructure/environments/prod

# Initialiser avec backend remote
terraform init \
  -backend-config="resource_group_name=terraform-state-rg" \
  -backend-config="storage_account_name=tfstatefreeparking" \
  -backend-config="container_name=tfstate" \
  -backend-config="key=prod.terraform.tfstate"

# Déployer (avec prudence!)
terraform plan -out=tfplan
terraform apply tfplan
```

> [!WARNING]
> L'environnement prod contient des données réelles. Toujours tester en staging d'abord!

---

## Modules

### Vue d'ensemble

| Module | Ressources Principales | Variables Clés | Outputs |
|--------|----------------------|----------------|---------|
| **resource_group** | Resource Group | name, location, environment | id, name, location |
| **networking** | VNet, Subnets, NSG, Public IP | vnet_address_space, subnets | vnet_id, subnet_ids, public_ip |
| **key_vault** | Key Vault, Secrets, Managed Identity | key_vault_name, secrets | key_vault_uri, secret_ids |
| **monitoring** | Log Analytics, Action Groups | retention_in_days, alert_email | workspace_id |
| **database** | PostgreSQL Flexible Server | sku_name, storage_mb | server_fqdn, database_name |
| **data_lake** | ADLS Gen2, Containers | account_tier, containers | storage_account_name, container_names |
| **compute** | ACR, Container App Environment, Container App | acr_sku, deploy_backend_app | registry_login_server |

### Utilisation

**Exemple d'appel de module** :
```hcl
module "resource_group" {
  source = "../../modules/resource_group"
  
  name        = "freeparking-dev-rg"
  location    = "northeurope"
  environment = "dev"
  
  additional_tags = {
    CostCenter = "Engineering"
  }
}
```

> [!TIP]
> Consultez les fichiers `variables.tf` de chaque module pour la liste complète des paramètres disponibles.

---

## Dimensionnement

| Composant | Dev | Staging | Prod |
|-----------|-----|---------|------|
| **PostgreSQL** | B_Standard_B1ms | Standard_D2s_v3 | Standard_D4s_v3 |
| **Nominatim VM** | Standard_B2s | Standard_D2s_v3 | Standard_D4s_v3 |
| **Container Apps CPU** | 0.5 vCPU | 1.0 vCPU | 2.0 vCPU |
| **Storage Replication** | LRS | ZRS | GRS |
| **Log Retention** | 30 jours | 60 jours | 90 jours |
| **Backup** |  | Daily | Hourly |

---

## Commandes Utiles

### Gestion du State

```bash
# Lister les ressources
terraform state list

# Voir une ressource spécifique
terraform state show module.networking.azurerm_virtual_network.vnet

# Importer une ressource existante
terraform import module.resource_group.azurerm_resource_group.rg /subscriptions/.../resourceGroups/...
```

### Outputs

```bash
# Tous les outputs
terraform output

# Output en JSON
terraform output -json

# Output spécifique
terraform output nominatim_public_ip
```

### Maintenance

```bash
# Mettre à jour les providers
terraform init -upgrade

# Reconfigurer le backend
terraform init -reconfigure

# Formater tout le code
terraform fmt -recursive

# Valider la configuration
terraform validate
```

### Troubleshooting

```bash
# Debug mode
TF_LOG=DEBUG terraform plan

# Forcer le déverrouillage du state
terraform force-unlock <LOCK_ID>

# Vérifier la version du state
terraform state pull | jq '.terraform_version'
```

---

## Fichiers Importants

### `.terraform.lock.hcl`
Fichier de verrouillage des versions de providers.
- À versionner dans Git
- Garantit la reproductibilité
- Créé automatiquement par `terraform init`

### `terraform.tfstate`
Fichier d'état Terraform (backend local dev).
-  NE PAS versionner dans Git
- Contient l'état actuel de l'infrastructure
- Sensible (peut contenir des secrets)

### `terraform.tfvars`
Valeurs des variables pour l'environnement.

> [!IMPORTANT]
> **Ce fichier est maintenant dans `.gitignore`** pour des raisons de sécurité.
> - Ne jamais commiter de secrets (IP, emails, etc.)
> - Utiliser `terraform.tfvars.example` comme template
> - Chaque développeur doit créer son propre `terraform.tfvars` local

**Contenu** :
```hcl
project_prefix = "freeparking-dev"
location       = "northeurope"
environment    = "dev"
created_by     = "Dai"
dev_ip_address = ""  # curl ifconfig.me

# Service Principal Airflow (optionnel - voir section SP ci-dessous)
airflow_sp_client_id     = ""
airflow_sp_client_secret = ""
airflow_sp_object_id     = ""
```

---

## Authentification Airflow -> Azure

### Methode actuelle : az login (Azure for Students)

Le compte Azure for Students ne permet pas de creer des Service Principals via l'API (restriction tenant etudiant). L'authentification se fait via la session `az login` montee dans les conteneurs Docker Airflow.

**Configuration dans `orchestration_cloud/docker-compose.yaml`** :
```yaml
volumes:
  - ${HOME}/.azure:/home/airflow/.azure:ro  # session az login
```

**`DefaultAzureCredential()`** dans les DAGs detecte automatiquement la session CLI.

### Methode alternative : Service Principal (si droits AD disponibles)

Si vous avez un compte avec droits `Application Administrator` :

```bash
# Creer le SP
az ad sp create-for-rbac --name "sp-airflow-orchestrator-dev" --output json

# Recuperer l'object_id
az ad sp show --id <appId> --query id -o tsv

# Renseigner dans terraform.tfvars
# airflow_sp_client_id     = "<appId>"
# airflow_sp_client_secret = "<password>"
# airflow_sp_object_id     = "<object_id>"

# Terraform creera les secrets Key Vault et les RBAC assignments automatiquement
```

---

## État actuel du projet

### Modules complétés

1. **Module resource_group** - Resource Group avec tags
2. **Module networking** - VNet, subnets, NSG, Public IP
3. **Module key_vault** - Key Vault, Secrets, Managed Identity
4. **Module monitoring** - Log Analytics, Action Groups, Alerts
5. **Module database** - PostgreSQL Flexible Server
6. **Module data_lake** - ADLS Gen2 avec architecture Medallion
7. **Module compute** - Container Registry, Container Apps

### Etat actuel

- 7 modules Terraform deployes et valides
- Infrastructure Azure fonctionnelle : PostgreSQL, ADLS Gen2, Container Apps, Key Vault
- Orchestration Airflow locale connectee a Azure (`orchestration_cloud/`)
- RBAC conditionnel pour Service Principal (active si `airflow_sp_object_id` renseigne)
- Secrets geres via Key Vault (db-password, nominatim-password, airflow-db-password)

---

## Git et Versioning

### Stratégie de branches

L'infrastructure Terraform suit une stratégie GitFlow :

```
main (production)
├── develop (intégration)
└── feature/infrastructure-terraform (développement actif)
```

### Workflow recommandé

**Pour commiter l'infrastructure** :
```bash
git checkout -b feature/infrastructure-terraform
git add infrastructure/
git commit -m "feat: Azure infrastructure with Terraform

- Modular Terraform architecture (7 modules)
- PostgreSQL, ACR, Container Apps, Data Lake
- Deployment scripts (deploy_infra.sh, deploy_backend.sh)
- Multi-environment support (dev/staging/prod)"
git push -u origin feature/infrastructure-terraform
```

---

## Documentation complémentaire

- [Guide de déploiement](../docs/deployment_guide.md)
- [README principal](../README.md)
