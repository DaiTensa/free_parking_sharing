# Plan Azure Data Lake - Free Parking Sharing (Simplifié)

## Objectif

Déployer **Free Parking Sharing** sur Azure avec **Data Lake Gen2** pour valider Blocs 2 (C8-C12) et 4 (C18-C21) RNCP.

**Architecture simplifiée:** ADLS Gen2 + Airflow (sans Databricks)

---

## Services Azure

| Service | Rôle | Compétence |
|---------|------|------------|
| **ADLS Gen2** | Stockage Medallion Bronze/Silver/Gold | C18, C19, C21 |
| **Airflow (Container App)** | Orchestration + transformations Python | C8, C10, C19 |
| **Key Vault** | Secrets (2-layer SP) | C21 |
| **Azure Monitor** | Monitoring + alerting | C19, C21 |
| **Container Apps** | Backend/Frontend/Airflow | C19 |

---

## Architecture

```
Sources de Données
├─ PostgreSQL (parkings, users, reservations)
├─ Fichiers PBF (géocodage OpenStreetMap)
├─ Logs applicatifs (FastAPI, Streamlit)
└─ Uploads utilisateurs (images profil)
         ↓
    Airflow DAGs (7 DAGs)
    (Container App)
    • pbf_scraper
    • pbf_deployment
    • pbf_to_adls
    • logs_to_adls
    • profile_pictures_to_adls
    • adls_ingestion
    • adls_transformations
         ↓
   ADLS Gen2 Medallion
   🥉Bronze (raw)
     • postgres/ (tables)
     • pbf/ (fichiers + metadata)
     • logs/ (FastAPI, Streamlit)
     • uploads/ (profile pictures)
   🥈Silver (clean)
     • parkings/ (nettoyé)
     • pbf_metadata/ (structuré)
     • logs_structured/ (parsé)
   🥇Gold (analytics)
     • parking_analytics/
     • pbf_usage_stats/
     • api_performance/
         ↓
 FastAPI + Streamlit
```

---

## Infrastructure Terraform

### Architecture Modulaire

> [!IMPORTANT]
> **Configuration validée:**
> - ✅ **3 environnements**: dev, staging, prod
> - ✅ **Backends séparés**: Local pour dev, Azure Storage pour staging/prod
> - ✅ **7 modules réutilisables**

#### Structure des Dossiers

```
infrastructure/
├── environments/
│   ├── dev/
│   │   ├── main.tf          # Appels aux modules
│   │   ├── variables.tf     # Variables spécifiques dev
│   │   ├── provider.tf      # Configuration Azure provider
│   │   ├── outputs.tf       # Outputs pour dev
│   │   ├── backend.tf       # Backend local
│   │   └── terraform.tfvars # Valeurs dev
│   ├── staging/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── provider.tf
│   │   ├── outputs.tf
│   │   ├── backend.tf       # Backend Azure Storage
│   │   └── terraform.tfvars # Valeurs staging
│   └── prod/
│       ├── main.tf
│       ├── variables.tf
│       ├── provider.tf
│       ├── outputs.tf
│       ├── backend.tf       # Backend Azure Storage
│       └── terraform.tfvars # Valeurs prod
└── modules/
    ├── resource_group/
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    ├── networking/      # VNet, subnets, NSG
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    ├── data_lake/       # ADLS Gen2 Medallion
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    ├── database/        # PostgreSQL Flexible Server
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    ├── compute/         # Container Apps + Nominatim VM
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    ├── key_vault/       # Key Vault + Secrets
    │   ├── main.tf
    │   ├── variables.tf
    │   └── outputs.tf
    └── monitoring/      # Log Analytics + Alerts
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

#### Dimensionnement par Environnement

| Composant | Dev | Staging | Prod |
|-----------|-----|---------|------|
| **PostgreSQL** | B_Standard_B1ms | Standard_D2s_v3 | Standard_D4s_v3 |
| **Nominatim VM** | Standard_B2s | Standard_D2s_v3 | Standard_D4s_v3 |
| **Container Apps CPU** | 0.5 vCPU | 1.0 vCPU | 2.0 vCPU |
| **Storage Replication** | LRS | ZRS | GRS |
| **Log Retention** | 30 jours | 60 jours | 90 jours |
| **Backup** | ❌ | ✅ Daily | ✅ Hourly |

#### Configuration des Backends

**Dev - Backend Local:**
```hcl
terraform {
  backend "local" {
    path = "terraform.tfstate"
  }
}
```

**Staging/Prod - Backend Azure Storage:**
```hcl
terraform {
  backend "azurerm" {
    resource_group_name  = "terraform-state-rg"
    storage_account_name = "<tfstate_storage_account>"
    container_name       = "tfstate"
    key                  = "staging.terraform.tfstate"  # ou prod.terraform.tfstate
  }
}
```

**Prérequis Backend Remote:**
```bash
az group create --name terraform-state-rg --location francecentral
az storage account create --name <tfstate_storage_account> \
  --resource-group terraform-state-rg \
  --sku Standard_LRS \
  --encryption-services blob
az storage container create --name tfstate \
  --account-name <tfstate_storage_account>
```

### Exemples de Modules

#### Module: Data Lake (modules/data_lake/main.tf)

Crée ADLS Gen2 avec architecture Medallion (Bronze/Silver/Gold)

```hcl
resource "azurerm_storage_account" "datalake" {
  name                     = var.storage_account_name
  resource_group_name      = var.resource_group_name
  location                 = var.location
  account_tier             = "Standard"
  account_replication_type = var.replication_type  # LRS/ZRS/GRS selon env
  account_kind             = "StorageV2"
  is_hns_enabled           = true
  
  enable_https_traffic_only = true
  min_tls_version          = "TLS1_2"
}

resource "azurerm_storage_data_lake_gen2_filesystem" "bronze" {
  name               = "bronze"
  storage_account_id = azurerm_storage_account.datalake.id
}

resource "azurerm_storage_data_lake_gen2_filesystem" "silver" {
  name               = "silver"
  storage_account_id = azurerm_storage_account.datalake.id
}

resource "azurerm_storage_data_lake_gen2_filesystem" "gold" {
  name               = "gold"
  storage_account_id = azurerm_storage_account.datalake.id
}

# Structure Bronze: postgres/, pbf/, logs/, uploads/
resource "azurerm_storage_data_lake_gen2_path" "bronze_postgres" {
  filesystem_name    = azurerm_storage_data_lake_gen2_filesystem.bronze.name
  storage_account_id = azurerm_storage_account.datalake.id
  path               = "postgres"
  resource           = "directory"
}

resource "azurerm_storage_data_lake_gen2_path" "bronze_pbf" {
  filesystem_name    = azurerm_storage_data_lake_gen2_filesystem.bronze.name
  storage_account_id = azurerm_storage_account.datalake.id
  path               = "pbf"
  resource           = "directory"
}

resource "azurerm_storage_data_lake_gen2_path" "bronze_logs" {
  filesystem_name    = azurerm_storage_data_lake_gen2_filesystem.bronze.name
  storage_account_id = azurerm_storage_account.datalake.id
  path               = "logs"
  resource           = "directory"
}

resource "azurerm_storage_data_lake_gen2_path" "bronze_uploads" {
  filesystem_name    = azurerm_storage_data_lake_gen2_filesystem.bronze.name
  storage_account_id = azurerm_storage_account.datalake.id
  path               = "uploads"
  resource           = "directory"
}
```

#### Module: Compute (modules/compute/main.tf)

Crée Container Apps Environment + Apps + Nominatim VM

```hcl
resource "azurerm_container_registry" "acr" {
  name                = var.acr_name
  resource_group_name = var.resource_group_name
  location            = var.location
  sku                 = "Basic"
  admin_enabled       = true
}

resource "azurerm_container_app_environment" "env" {
  name                       = "${var.project_prefix}-env"
  location                   = var.location
  resource_group_name        = var.resource_group_name
  log_analytics_workspace_id = var.log_analytics_workspace_id
}

resource "azurerm_linux_virtual_machine" "nominatim_vm" {
  name                = "nominatim-vm"
  resource_group_name = var.resource_group_name
  location            = var.location
  size                = var.vm_size  # Variable selon env
  admin_username      = "adminuser"
  admin_password      = var.nominatim_password
  disable_password_authentication = false

  network_interface_ids = [var.network_interface_id]

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "StandardSSD_LRS"
    disk_size_gb         = 64
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "0001-com-ubuntu-server-jammy"
    sku       = "22_04-lts"
    version   = "latest"
  }
}
```

#### Exemple: Environnement Dev (environments/dev/main.tf)

```hcl
data "azurerm_client_config" "current" {}

module "resource_group" {
  source      = "../../modules/resource_group"
  name        = "${var.project_prefix}-rg"
  location    = var.location
  environment = "dev"
}

module "networking" {
  source              = "../../modules/networking"
  resource_group_name = module.resource_group.name
  location            = var.location
  vnet_address_space  = ["10.0.0.0/16"]
}

module "data_lake" {
  source               = "../../modules/data_lake"
  storage_account_name = "${var.project_prefix}datalake"
  resource_group_name  = module.resource_group.name
  location             = var.location
  replication_type     = "LRS"  # Dev: LRS
}

module "database" {
  source              = "../../modules/database"
  name                = "${var.project_prefix}-db"
  resource_group_name = module.resource_group.name
  location            = var.location
  sku_name            = "B_Standard_B1ms"  # Dev: small
  admin_username      = var.db_admin_username
}

module "compute" {
  source                      = "../../modules/compute"
  resource_group_name         = module.resource_group.name
  location                    = var.location
  subnet_id                   = module.networking.subnet_ids["apps"]
  public_ip_id                = module.networking.public_ip_id
  managed_identity_id         = module.key_vault.managed_identity_id
  log_analytics_workspace_id  = module.monitoring.workspace_id
  vm_size                     = "Standard_B2s"  # Dev: small
}
```

---

## DAGs Airflow

### 1. PBF Scraper (pbf_scraper.py)

**Objectif**: Scraping léger et archivage des métadonnées PBF

```python
from airflow.decorators import dag, task
from datetime import datetime, timedelta
import json
import os

@dag(
    dag_id="pbf_scraper",
    description="Scraping et archivage des métadonnées PBF",
    start_date=datetime(2024, 1, 1),
    schedule=None,  # Exécution manuelle
    catchup=False,
    tags=["pbf", "scraper", "metadata"],
)
def pbf_scraper():
    @task()
    def run_scrapy_spider():
        # Exécute le scraper Scrapy
        pass
    
    @task()
    def parse_metadata(metadata_file: str):
        # Parse les métadonnées
        pass
    
    @task()
    def archive_metadata(metadata: dict):
        # Archive en JSON horodaté dans ADLS
        client = get_adls_client()
        fs = client.get_file_system_client("bronze")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = f"pbf/metadata/metadata_{timestamp}.json"
        file = fs.get_file_client(path)
        file.upload_data(json.dumps(metadata), overwrite=True)
        return path
    
    metadata_file = run_scrapy_spider()
    metadata = parse_metadata(metadata_file)
    archive_metadata(metadata)

pbf_scraper()
```

### 2. PBF Deployment (pbf_deployment.py)

**Objectif**: Déploiement PBF et mise à jour Nominatim via Azure API

```python
from airflow.decorators import dag, task
from airflow.operators.empty import EmptyOperator
from azure.identity import DefaultAzureCredential
from azure.mgmt.app import ContainerAppsAPIClient
import os

@dag(
    dag_id="pbf_deployment",
    description="Déploiement PBF et mise à jour Nominatim",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    tags=["pbf", "deployment", "nominatim"],
)
def pbf_deployment():
    
    @task()
    def load_latest_metadata():
        # Lit le dernier fichier de métadonnées depuis ADLS
        client = get_adls_client()
        fs = client.get_file_system_client("bronze")
        paths = fs.get_paths(path="pbf/metadata/")
        files = sorted([p for p in paths if p.name.endswith('.json')], 
                      key=lambda x: x.name, reverse=True)
        latest = files[0]
        file_client = fs.get_file_client(latest.name)
        data = file_client.download_file().readall()
        return json.loads(data)
    
    @task.branch()
    def check_new_version(metadata: dict):
        # Vérifie dans PostgreSQL si nouvelle version
        pass
    
    @task()
    def download_pbf_file(metadata: dict):
        # Télécharge et stocke dans ADLS
        pass
    
    @task()
    def restart_nominatim_azure(file_info: dict):
        """Redémarre Nominatim via Azure Container Apps API"""
        credential = DefaultAzureCredential()
        subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID")
        client = ContainerAppsAPIClient(credential, subscription_id)
        
        # Redémarrer le conteneur Nominatim
        client.container_apps.begin_restart(
            resource_group_name=os.getenv("AZURE_RESOURCE_GROUP"),
            container_app_name="nominatim"
        )
        
        print("Nominatim redémarré via Azure API")
        return file_info
    
    skip_download = EmptyOperator(task_id='skip_download')
    end = EmptyOperator(task_id='end', trigger_rule='none_failed_min_one_success')
    
    metadata = load_latest_metadata()
    branch = check_new_version(metadata)
    download = download_pbf_file(metadata)
    restart = restart_nominatim_azure(download)
    
    branch >> [download, skip_download]
    restart >> end
    skip_download >> end

pbf_deployment()
```

**Important**: Ce DAG utilise l'API Azure au lieu de Docker CLI pour gérer Nominatim.

### 3. Ingestion (adls_ingestion_pipeline.py)

```python
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import pandas as pd
from azure.storage.filedatalake import DataLakeServiceClient
from azure.identity import ClientSecretCredential
import os

def get_adls_client():
    credential = ClientSecretCredential(
        tenant_id=os.getenv("AZURE_TENANT_ID"),
        client_id=os.getenv("AZURE_CLIENT_ID"),
        client_secret=os.getenv("AZURE_CLIENT_SECRET")
    )
    return DataLakeServiceClient(
        account_url=f"https://{os.getenv('ADLS_ACCOUNT_NAME')}.dfs.core.windows.net",
        credential=credential
    )

def upload_to_bronze(local_path, remote_path):
    client = get_adls_client()
    fs = client.get_file_system_client("bronze")
    file = fs.get_file_client(remote_path)
    with open(local_path, "rb") as data:
        file.upload_data(data, overwrite=True)

def export_postgres(**context):
    import psycopg2
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD")
    )
    tables = ["parkings", "users", "reservations", "reviews", "pbf_metadata"]
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    for table in tables:
        df = pd.read_sql(f"SELECT * FROM {table}", conn)
        local = f"/tmp/{table}_{ts}.parquet"
        df.to_parquet(local, index=False)
        remote = f"postgres/{table}/{datetime.now().strftime('%Y/%m/%d')}/{table}_{ts}.parquet"
        upload_to_bronze(local, remote)
    conn.close()

with DAG(
    "adls_ingestion",
    schedule_interval="0 2 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
) as dag:
    PythonOperator(task_id="export_postgres", python_callable=export_postgres)
```

### 2. Transformations (adls_transformations_pipeline.py)

```python
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime
import pandas as pd
from azure.storage.filedatalake import DataLakeServiceClient
from azure.identity import ClientSecretCredential
import os

def get_adls_client():
    credential = ClientSecretCredential(
        tenant_id=os.getenv("AZURE_TENANT_ID"),
        client_id=os.getenv("AZURE_CLIENT_ID"),
        client_secret=os.getenv("AZURE_CLIENT_SECRET")
    )
    return DataLakeServiceClient(
        account_url=f"https://{os.getenv('ADLS_ACCOUNT_NAME')}.dfs.core.windows.net",
        credential=credential
    )

def read_latest_parquet(filesystem, path_pattern):
    """Lit le dernier fichier Parquet d'un dossier"""
    client = get_adls_client()
    fs = client.get_file_system_client(filesystem)
    paths = fs.get_paths(path=path_pattern)
    
    # Trouve le dernier fichier
    files = [p for p in paths if p.name.endswith('.parquet')]
    if not files:
        raise ValueError(f"No parquet files found in {path_pattern}")
    
    latest_file = sorted(files, key=lambda x: x.name, reverse=True)[0]
    file_client = fs.get_file_client(latest_file.name)
    
    # Télécharge et lit
    local_path = f"/tmp/{os.path.basename(latest_file.name)}"
    with open(local_path, "wb") as f:
        data = file_client.download_file()
        f.write(data.readall())
    
    return pd.read_parquet(local_path)

def upload_parquet(df, filesystem, remote_path):
    """Upload DataFrame → Parquet → ADLS"""
    local_path = f"/tmp/temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}.parquet"
    df.to_parquet(local_path, index=False)
    
    client = get_adls_client()
    fs = client.get_file_system_client(filesystem)
    file = fs.get_file_client(remote_path)
    
    with open(local_path, "rb") as data:
        file.upload_data(data, overwrite=True)

def bronze_to_silver(**context):
    """Transformations Bronze → Silver"""
    
    # Parkings
    df_parkings = read_latest_parquet("bronze", "postgres/parkings/")
    df_parkings_clean = df_parkings.drop_duplicates(subset=["id"])
    df_parkings_clean = df_parkings_clean[df_parkings_clean["latitude"].notna()]
    df_parkings_clean["ingestion_ts"] = datetime.now()
    upload_parquet(df_parkings_clean, "silver", "parkings/parkings.parquet")
    
    # Users
    df_users = read_latest_parquet("bronze", "postgres/users/")
    df_users_clean = df_users.drop_duplicates(subset=["id"])
    df_users_clean = df_users_clean.drop(columns=["password"], errors="ignore")
    upload_parquet(df_users_clean, "silver", "users/users.parquet")
    
    # Reservations
    df_reservations = read_latest_parquet("bronze", "postgres/reservations/")
    df_reservations_clean = df_reservations.drop_duplicates(subset=["id"])
    df_reservations_clean["duration_minutes"] = (
        pd.to_datetime(df_reservations_clean["end_time"]) - 
        pd.to_datetime(df_reservations_clean["start_time"])
    ).dt.total_seconds() / 60
    upload_parquet(df_reservations_clean, "silver", "reservations/reservations.parquet")
    
    print("✅ Silver layer updated")

def silver_to_gold(**context):
    """Agrégations Silver → Gold"""
    
    df_parkings = pd.read_parquet("/tmp/parkings_silver.parquet")  # Simplifié
    df_reservations = pd.read_parquet("/tmp/reservations_silver.parquet")
    
    # Merge et agrégation
    df_analytics = df_reservations.groupby("parking_id").agg({
        "id": "count",
        "duration_minutes": "mean",
        "start_time": "max"
    }).rename(columns={
        "id": "total_reservations",
        "duration_minutes": "avg_duration_min",
        "start_time": "last_reservation"
    })
    
    # Join avec parkings pour avoir city/name
    df_analytics = df_analytics.merge(
        df_parkings[["id", "city", "name"]], 
        left_index=True, 
        right_on="id"
    )
    
    upload_parquet(df_analytics, "gold", "parking_analytics/analytics.parquet")
    print("✅ Gold layer updated")

with DAG(
    "adls_transformations",
    schedule_interval="0 3 * * *",  # After ingestion
    start_date=datetime(2024, 1, 1),
    catchup=False,
) as dag:
    
    task_silver = PythonOperator(
        task_id="bronze_to_silver",
        python_callable=bronze_to_silver,
    )
    
    task_gold = PythonOperator(
        task_id="silver_to_gold",
        python_callable=silver_to_gold,
    )
    
    task_silver >> task_gold
```

---

## Configuration Azure RBAC

### Managed Identity pour Airflow

```bash
# Créer Managed Identity
az identity create \
  --name airflow-identity \
  --resource-group free-parking-rg

# Assigner rôle Container Apps Contributor
az role assignment create \
  --role "Container Apps Contributor" \
  --assignee <airflow-identity-principal-id> \
  --scope /subscriptions/<sub-id>/resourceGroups/free-parking-rg

# Assigner rôle Storage Blob Data Contributor
az role assignment create \
  --role "Storage Blob Data Contributor" \
  --assignee <airflow-identity-principal-id> \
  --scope /subscriptions/<sub-id>/resourceGroups/free-parking-rg/providers/Microsoft.Storage/storageAccounts/<storage-name>
```

### Variables d'Environnement Airflow

```bash
# Dans Container App Airflow
AZURE_SUBSCRIPTION_ID=xxx
AZURE_TENANT_ID=xxx
AZURE_RESOURCE_GROUP=free-parking-rg
ADLS_ACCOUNT_NAME=<storage_account_name>
NOMINATIM_CONTAINER_APP_NAME=nominatim

# PostgreSQL
POSTGRES_HOST=<azure-postgres-host>
POSTGRES_PORT=5432
POSTGRES_DB=parking
POSTGRES_AIRFLOW_USER=airflow_user
POSTGRES_AIRFLOW_PASSWORD=<from-key-vault>
```

---

## Validation Compétences

| Compétence | Artefact | Test |
|------------|----------|------|
| **C8** | DAGs Airflow (7 DAGs: pbf_scraper, pbf_deployment, pbf_to_adls, logs_to_adls, profile_pictures_to_adls, ingestion, transformations) | `airflow dags trigger pbf_scraper` |
| **C9** | Queries PostgreSQL + Pandas | Tests existants |
| **C10** | DAG transformations Gold | Validation fichiers Gold |
| **C11** | PostgreSQL models | Tests existants |
| **C12** | FastAPI endpoints | Tests existants |
| **C18** | `azure_data_lake_architecture.md` | Review formateur |
| **C19** | ADLS Gen2 déployé + Airflow | Tests connexion |
| **C20** | Documentation ADLS | Review docs |
| **C21** | Key Vault logs + Alerts | Tests alerting |

---

## État d'Avancement (Mars 2026)

### Infrastructure
- ✅ 9 Modules Terraform (resource_group, networking, data_lake, database, compute, key_vault, monitoring, **rbac**, **vm_nominatim**)
- ✅ 3 Environnements configurés (dev, staging, prod)
- ✅ Backend local (dev) + Azure Storage (staging/prod)
- ✅ ADLS Gen2 (Bronze/Silver/Gold + 4 dossiers Bronze)
- ✅ Groupes Entra ID + RBAC (module `rbac`)
- ✅ VM Ubuntu IaaS pour Nominatim (module `vm_nominatim`)
- ✅ `terraform plan` validé : 41 ressources (0 erreur)

### DAGs Airflow

**Local** (`orchestration/dags/`) — 4 DAGs :
- ✅ `parking_db_connection_test`
- ✅ `database_initialization`
- ✅ `pbf_scraper`
- ✅ `pbf_deployment`

**Cloud** (`orchestration_cloud/dags/`) — 6 DAGs :
- ✅ `database_init_cloud`
- ✅ `pbf_scraper_cloud` (upload ADLS Bronze)
- ✅ `pbf_transform_cloud` (Bronze → Silver)
- ✅ `pbf_deployment_cloud`
- ✅ `reload_nominatim_cloud` (Azure VM runcommand)
- ✅ `openmetadata_ingestion` (catalogue de données)

### Monitoring
- ✅ Log Analytics Workspace
- ✅ Action Groups + Alertes (module `monitoring`)

### Documentation
- ✅ `infrastructure/README.md`
- ✅ `docs/deployment_guide.md`
- ✅ `docs/pbf_orchestration_guide.md`
- ✅ `docs/geolocalization_architecture.md`
- ✅ `docs/specifications_techniques.md`

---

## Commandes de Déploiement

**Dev (local backend):**
```bash
cd infrastructure/environments/dev
terraform init
terraform plan
terraform apply
```

**Staging/Prod (remote backend):**
```bash
cd infrastructure/environments/staging
terraform init \
  -backend-config="resource_group_name=terraform-state-rg" \
  -backend-config="storage_account_name=<tfstate_storage_account>" \
  -backend-config="container_name=tfstate" \
  -backend-config="key=staging.terraform.tfstate"
terraform plan
terraform apply
```

### Commandes de Déploiement

**Dev (local backend):**
```bash
cd infrastructure/environments/dev
terraform init
terraform plan
terraform apply
```

**Staging/Prod (remote backend):**
```bash
cd infrastructure/environments/staging
terraform init \
  -backend-config="resource_group_name=terraform-state-rg" \
  -backend-config="storage_account_name=<tfstate_storage_account>" \
  -backend-config="container_name=tfstate" \
  -backend-config="key=staging.terraform.tfstate"
terraform plan
terraform apply
```
