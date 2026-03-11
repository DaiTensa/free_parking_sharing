# orchestration_cloud - Airflow Local -> Azure

Orchestration Airflow locale ciblee sur les ressources Azure (ADLS Gen2, PostgreSQL Flexible Server, Container Apps).

**Port Airflow** : http://localhost:8083 (Login: airflow / airflow)

---

## Architecture

```
orchestration_cloud/
├── Dockerfile              # Image Airflow + Azure CLI (pour DefaultAzureCredential)
├── docker-compose.yaml     # Stack Airflow cloud (port 8083)
├── .env                    # Variables locales (non commite dans Git)
├── .env.example            # Template
├── requirements.txt        # Dependances Python Azure
└── dags/
    ├── database_init_cloud.py      # Init tables PostgreSQL Azure (une seule fois)
    ├── pbf_scraper_cloud.py        # Scrape metadata PBF -> ADLS Bronze
    ├── pbf_transform_cloud.py      # Transformation Bronze -> Silver (Pandas)
    ├── pbf_deployment_cloud.py     # Download PBF + upload ADLS + update DB
    ├── reload_nominatim_cloud.py   # Restart Nominatim sur VM Azure (runcommand)
    └── openmetadata_ingestion.py   # Ingestion catalogue OpenMetadata
```

---

## Prerequis

1. Infrastructure Azure deployee (voir `infrastructure/environments/dev/`)
2. Azure CLI installe et connecte : `az login`
3. Docker et Docker Compose installes

---

## Demarrage (premier lancement ou apres destroy)

### Etape 1 : Deployer l'infrastructure Azure

```bash
cd infrastructure/environments/dev
./deploy_infra.sh
# ou manuellement :
terraform plan -out=tfplan
terraform apply tfplan
terraform output  # noter les valeurs
```

### Etape 2 : Recuperer les credentials depuis Key Vault

```bash
# Mot de passe PostgreSQL
az keyvault secret show \
  --vault-name <key_vault_name> \
  --name db-password \
  --query value -o tsv

# Nom du storage account (depuis terraform output)
terraform output data_lake_name
```

### Etape 3 : Configurer le fichier .env

```bash
cd orchestration_cloud
cp .env.example .env
# Editer .env et remplir :
#   POSTGRES_AIRFLOW_PASSWORD='<valeur Key Vault entre guillemets simples>'
#   AZURE_STORAGE_ACCOUNT=<valeur terraform output data_lake_name>
```

> **Attention** : le mot de passe genere par Terraform contient des caracteres speciaux.
> Toujours l'entourer de guillemets simples dans le .env : `POSTGRES_AIRFLOW_PASSWORD='C#>4i{...'`

### Etape 4 : Construire et lancer Airflow

```bash
# Construction de l'image (inclut az CLI - environ 2-3 min)
docker compose build

# Lancer les conteneurs
docker compose up -d

# Verifier que tout est sain
docker compose ps
```

### Etape 5 : Lancer les DAGs dans l'ordre

Acceder a http://localhost:8083 (airflow / airflow) et executer dans cet ordre :

| Ordre | DAG | Description | Frequence |
|---|---|---|---|
| 1 | `database_init_cloud` | Cree les tables sur PostgreSQL Azure + donnees exemple | Une seule fois |
| 2 | `pbf_scraper_cloud` | Scrape Geofabrik et upload metadata vers ADLS Bronze | Periodique |
| 3 | `pbf_transform_cloud` | Transformation Bronze → Silver (nettoyage Pandas) | Apres scraper |
| 4 | `pbf_deployment_cloud` | Download PBF + upload ADLS + update DB | Periodique |
| 5 | `reload_nominatim_cloud` | Restart Nominatim sur VM Azure via runcommand | Apres deployment |
| 6 | `openmetadata_ingestion` | Ingestion du catalogue OpenMetadata | Periodique |

---

## Relancer apres une pause (infra encore deployee)

```bash
cd orchestration_cloud
docker compose up -d
# Acceder a http://localhost:8083
```

---

## Arreter proprement

```bash
# Arreter les conteneurs Airflow cloud
cd orchestration_cloud
docker compose down

# Arreter les conteneurs Airflow local (si en cours)
cd ../orchestration
docker compose down

# Detruire l'infrastructure Azure (evite les couts)
cd ../infrastructure/environments/dev
./destroy_infra.sh
```

---

## Authentification Azure

**Methode** : `DefaultAzureCredential` via Azure CLI.

Le Dockerfile installe `az` CLI dans le conteneur Airflow. Le repertoire `~/.azure/` de la machine hote est monte en read-only dans le conteneur (`${HOME}/.azure:/home/airflow/.azure:ro`). `DefaultAzureCredential` detecte automatiquement la session `az login` active.

Aucun Service Principal ni storage key n'est requis dans le `.env`.

> **Note Azure for Students** : La creation de Service Principals via API (Terraform `azuread_`) est bloquee par les restrictions du tenant etudiant. La methode az login est la solution recommandee pour ce contexte.

---

## Variables .env requises

| Variable | Source | Exemple |
|---|---|---|
| `AZURE_STORAGE_ACCOUNT` | `terraform output data_lake_name` | `<storage_account_name>` |
| `POSTGRES_HOST` | `terraform output database_server_fqdn` | `<project_prefix>-db.postgres.database.azure.com` |
| `POSTGRES_AIRFLOW_PASSWORD` | `az keyvault secret show --name db-password` | `'C#>4i{...}'` |
| `POSTGRES_DB` | Fixe | `parking` |
| `POSTGRES_AIRFLOW_USER` | Fixe | `pgadmin` |
| `AZURE_RESOURCE_GROUP` | Fixe | `freeparking-dev-rg` |

---

## Differences avec orchestration/ (local)

| Element | orchestration/ (local) | orchestration_cloud/ |
|---|---|---|
| Base de donnees app | parking-postgres (Docker local) | Azure PostgreSQL Flexible (SSL) |
| Stockage fichiers | `/opt/airflow/data/` (local) | ADLS Gen2 Bronze |
| Nominatim | Container Docker local | Azure Container App |
| Port Airflow UI | 8080 | 8083 |
| Image Docker | `apache/airflow:2.10.4` (officielle) | Build custom (+ az CLI) |
| Auth Azure | N/A | DefaultAzureCredential via az login |
