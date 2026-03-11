# Guide d'Orchestration PBF avec Airflow

## Vue d'Ensemble

Ce guide explique les pipelines Airflow qui orchestrent le scraping, le téléchargement et le déploiement des fichiers PBF OpenStreetMap, en local et sur Azure.

---

## Architecture Globale

```
Geofabrik (source)
      ↓
  pbf_scraper         → Scrape métadonnées + archive
      ↓
  pbf_deployment      → Télécharge PBF + redémarre Nominatim
```

**En local** : Nominatim tourne dans un conteneur Docker ; le DAG le redémarre via le Docker socket.

**Sur Azure** : Nominatim tourne sur une VM IaaS Ubuntu ; le DAG envoie un runcommand Azure CLI via `reload_nominatim_cloud`.

---

## DAGs Locaux (`orchestration/dags/`)

L'environnement local (`orchestration/docker-compose.yaml`) contient **4 DAGs** :

| DAG | Objectif | Déclenchement |
|-----|----------|---------------|
| `parking_db_connection_test` | Vérifie la connexion PostgreSQL applicatif | Manuel |
| `database_initialization` | Crée le schéma + données de seed | Manuel |
| `pbf_scraper` | Scrape les métadonnées Geofabrik + archive JSON local | Manuel |
| `pbf_deployment` | Télécharge le PBF + recharge Nominatim Docker | Manuel |

### DAG `pbf_scraper`

**Objectif** : Extraction légère et archivage des métadonnées PBF.

```
pbf_scraper
├── run_scrapy_spider       → Exécute le spider Scrapy (Geofabrik)
├── parse_metadata          → Parse et valide les données
└── archive_metadata        → Archive en JSON horodaté dans data/metadatas/
```

- **Fréquence** : Manuel (pas de schedule)
- **Durée** : ~30 secondes
- **Output** : `data/metadatas/metadata_YYYYMMDD_HHMMSS.json`

### DAG `pbf_deployment`

**Objectif** : Téléchargement conditionnel du PBF et mise à jour Nominatim.

```
pbf_deployment
├── load_latest_metadata    → Lit le dernier fichier archivé
├── check_new_version       → Vérifie si nouvelle version disponible (@task.branch)
│   ├─→ download_pbf_file   → Télécharge le .osm.pbf en streaming (chunks)
│   │   ├─→ verify_file_integrity (hash MD5)
│   │   ├─→ archive_old_version
│   │   ├─→ update_database
│   │   ├─→ create_symlink_for_nominatim
│   │   └─→ restart_nominatim (via Docker socket)
│   └─→ skip_download       → Pas de nouvelle version, fin du DAG
└── end
```

- **Fréquence** : Manuel
- **Durée** : 5-15 minutes (selon taille PBF)
- **Prérequis** : Exécuter `pbf_scraper` d'abord

---

## DAGs Cloud (`orchestration_cloud/dags/`)

L'environnement cloud (`orchestration_cloud/docker-compose.yaml`) contient **6 DAGs** :

| DAG | Objectif | Déclenchement |
|-----|----------|---------------|
| `database_init_cloud` | Initialise PostgreSQL Flexible Server Azure | Manuel |
| `pbf_scraper_cloud` | Scrape + upload métadonnées vers ADLS Gen2 (Bronze) | Manuel |
| `pbf_transform_cloud` | Transformations Pandas : Bronze → Silver | Manuel / Planifié |
| `pbf_deployment_cloud` | Télécharge PBF + upload ADLS | Manuel |
| `reload_nominatim_cloud` | Redémarre Nominatim sur la VM Azure via runcommand | Manuel |
| `openmetadata_ingestion` | Ingestion catalogue de données (OpenMetadata) | Manuel |

### DAG `pbf_scraper_cloud`

Même logique que le scraper local, mais l'archive JSON est uploadée dans ADLS Gen2 :

```
Bronze container
└── pbf/
    └── metadata/
        └── metadata_YYYYMMDD_HHMMSS.json
```

### DAG `pbf_transform_cloud`

Transformations Pandas sur les données PBF de la couche Bronze vers Silver :

```
Bronze → Silver
pbf/metadata/ → pbf_metadata/ (nettoyé, structuré, Parquet)
```

### DAG `reload_nominatim_cloud`

Envoie un `az vm run-command invoke` à la VM Nominatim Azure pour forcer le rechargement des données PBF.

---

## Structure des Fichiers de Données

```
data/
├── metadatas/              # Archives JSON des métadonnées (local)
│   ├── metadata_20260102_192514.json
│   └── metadata_20260102_192627.json
└── pbf/
    ├── current/            # Fichiers PBF actifs
    │   ├── nord-pas-de-calais-latest.osm.pbf
    │   └── latest.osm.pbf  # Symlink → fichier actif
    └── archive/            # Anciennes versions PBF
```

**Sur ADLS Gen2 (cloud)** :

```
bronze/
└── pbf/
    ├── metadata/           # JSON métadonnées horodatés
    └── files/              # Fichiers PBF téléchargés

silver/
└── pbf_metadata/           # Métadonnées nettoyées en Parquet
```

---

## Démarrage des Environnements

### Local

```bash
cd orchestration
docker compose up -d

# Interface Airflow
# http://localhost:8081  (login: airflow / airflow)

# Nominatim
# http://localhost:8082
```

### Cloud

```bash
cd orchestration_cloud
docker compose up -d

# Prérequis : être connecté Azure CLI
az account show
```

> L'authentification Azure se fait via la session `az login` montée en volume :
> `${HOME}/.azure:/home/airflow/.azure:ro`

---

## Workflow Recommandé

### 1. Scraping des métadonnées

**En local** :
1. Interface Airflow → http://localhost:8081
2. DAG `pbf_scraper` → bouton Play
3. Résultat : `data/metadatas/metadata_YYYYMMDD_HHMMSS.json`

**Sur Azure** :
1. Interface Airflow cloud → http://localhost:8081
2. DAG `pbf_scraper_cloud` → bouton Play
3. Résultat : upload dans ADLS `bronze/pbf/metadata/`

### 2. Déploiement conditionnel du PBF

Le DAG `pbf_deployment` vérifie automatiquement si une nouvelle version existe avant de télécharger.

**Prérequis** : Au moins 1 fichier de métadonnées doit exister dans `data/metadatas/`.

### 3. Rechargement Nominatim (Azure)

Après un nouveau déploiement PBF sur ADLS :
1. DAG `reload_nominatim_cloud` → bouton Play
2. La VM Azure reçoit un runcommand pour redémarrer le service Nominatim

---

## Vérification des Résultats

### Via les logs Airflow

```bash
# Local
docker logs orchestration-airflow-scheduler-1 | grep pbf_scraper

# Cloud
docker logs orchestration_cloud-airflow-scheduler-1 | grep pbf_scraper_cloud
```

### Via la base de données

```sql
-- Version actuelle
SELECT * FROM pbf_metadata WHERE is_current = TRUE;

-- Historique des 5 dernières versions
SELECT id, region, last_modified, file_size, scraped_at, is_current
FROM pbf_metadata
ORDER BY scraped_at DESC
LIMIT 5;
```

### Via les fichiers locaux

```bash
# Dernier fichier metadata
ls -lt data/metadatas/ | head -2

# Fichier PBF actif
ls -lh data/pbf/current/

# Vérifier le symlink
ls -l data/pbf/current/latest.osm.pbf
```

---

## Test Nominatim

```bash
# Local (port 8082)
curl "http://localhost:8082/search?q=Lille,France&format=json" | jq

# Azure VM
curl "http://<nominatim_public_ip>:8080/search?q=Lille,France&format=json" | jq
```

---

## Dépannage

### "Aucun fichier de métadonnées trouvé"

**Cause** : `pbf_deployment` lancé avant `pbf_scraper`.

**Solution** : Lancer `pbf_scraper` en premier.

### Le téléchargement PBF échoue

**Causes possibles** :
- Espace disque insuffisant (fichiers ~200-300 MB)
- Connexion instable (le DAG gère les retries Airflow automatiquement)

```bash
# Vérifier l'espace disque
df -h

# Tester manuellement
wget https://download.geofabrik.de/europe/france/nord-pas-de-calais-latest.osm.pbf
```

### Docker socket inaccessible (Nominatim local)

```bash
# Vérifier les permissions
ls -l /var/run/docker.sock
# Résultat souhaité : srw-rw-rw-

# Corriger si nécessaire
sudo chmod 666 /var/run/docker.sock

# Vérifier depuis Airflow
docker exec orchestration-airflow-scheduler-1 docker ps
```

### Erreur de connexion Azure dans les DAGs cloud

```bash
# Vérifier la session Azure CLI
az account show

# Se reconnecter si nécessaire
az login
```
