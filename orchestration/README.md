# Architecture d'Orchestration - Free Parking Sharing

## Vue d'Ensemble

Ce répertoire contient la configuration Docker Compose unifiée pour tous les services d'orchestration et de géolocalisation du projet.

> [!NOTE]
> Cette configuration Docker Compose est destinée au **développement local**.  
> Pour le déploiement en production sur Azure, consultez [`docs/deployment_guide.md`](../docs/deployment_guide.md).

## Services Déployés

### 1. **Apache Airflow** (Orchestration)
- **Webserver** : Interface web (port 8080)
- **Scheduler** : Planificateur de tâches
- **Worker** : Exécuteur de tâches (Celery)
- **Triggerer** : Gestionnaire de déclencheurs
- **PostgreSQL** : Base de données Airflow
- **Redis** : File de messages Celery

### 2. **Nominatim** (Géolocalisation)
- **API HTTP** : Port 8082
- **PostgreSQL** : Port 5434
- **Données** : OpenStreetMap (région Nord-Pas-de-Calais)

### 3. **Base de Données Parking**
- **PostgreSQL** : Port 5436
- **Données** : Informations des parkings partagés

---

## Démarrage des Services

### Tous les services

```bash
cd /home/dai/Documents/Python_Projects/free_parking_sharing
docker compose -f orchestration/docker-compose.yaml up -d
```

### Services spécifiques

```bash
# Uniquement Airflow
docker compose -f orchestration/docker-compose.yaml up airflow-webserver airflow-scheduler airflow-worker -d

# Uniquement Nominatim
docker compose -f orchestration/docker-compose.yaml up nominatim -d

# Uniquement la base de données parking
docker compose -f orchestration/docker-compose.yaml up parking-postgres -d
```

---

## Arrêt des Services

```bash
# Arrêter tous les services
docker compose -f orchestration/docker-compose.yaml down

# Arrêter et supprimer les volumes ( perte de données)
docker compose -f orchestration/docker-compose.yaml down -v
```

---

## Accès aux Services

| Service | URL | Identifiants |
|---------|-----|--------------|
| **Airflow Web** | http://localhost:8080 | `airflow` / `airflow` |
| **Nominatim API** | http://localhost:8082 | - |
| **PostgreSQL Airflow** | `localhost:5432` | `airflow` / `airflow` |
| **PostgreSQL Parking** | `localhost:5436` | `parking_user` / `parking_secure_2024` |
| **PostgreSQL Nominatim** | `localhost:5434` | `nominatim` / `very_secure_password` |

---

## DAGs Airflow

### `pbf_deployment`
Orchestre le téléchargement et le déploiement des fichiers PBF (OpenStreetMap) pour Nominatim.

**Étapes :**
1. Chargement des métadonnées PBF
2. Vérification de nouvelle version
3. Téléchargement du fichier PBF
4. Vérification d'intégrité (MD5)
5. Archivage de l'ancienne version
6. Mise à jour de la base de données
7. Redémarrage de Nominatim

**Exécution :** Manuelle uniquement

### `pbf_scraper`
Scrape les métadonnées des fichiers PBF depuis Geofabrik.

**Exécution :** Quotidienne à 2h00

---

## Volumes Docker

| Volume | Usage | Taille Approximative |
|--------|-------|---------------------|
| `free_parking_sharing_postgres-db-volume` | Base de données Airflow | ~500 MB |
| `free_parking_sharing_parking-postgres-data` | Base de données parking | Variable |
| `free_parking_sharing_nominatim-data` | Données OpenStreetMap | ~5-10 GB |

---

## Logs

```bash
# Tous les services
docker compose -f orchestration/docker-compose.yaml logs -f

# Service spécifique
docker compose -f orchestration/docker-compose.yaml logs -f nominatim
docker compose -f orchestration/docker-compose.yaml logs -f airflow-webserver
docker compose -f orchestration/docker-compose.yaml logs -f airflow-scheduler
```

---

## Maintenance

### Mise à jour de Nominatim

```bash
# Arrêter et supprimer le conteneur
docker compose -f orchestration/docker-compose.yaml rm -f nominatim

# Supprimer le volume de données
docker volume rm free_parking_sharing_nominatim-data

# Redémarrer (réimporte automatiquement les données)
docker compose -f orchestration/docker-compose.yaml up -d nominatim
```

### Nettoyage des volumes orphelins

```bash
# Supprimer tous les volumes non utilisés
docker volume prune --all -f
```

### Redémarrage complet

```bash
# Arrêter tous les services
docker compose -f orchestration/docker-compose.yaml down

# Redémarrer
docker compose -f orchestration/docker-compose.yaml up -d
```

---

## Architecture Réseau

Tous les services partagent le réseau Docker `free_parking_sharing_default`, permettant la communication inter-services :

- Airflow peut accéder à Nominatim via `http://nominatim:8080` (port interne Docker ; port externe : `localhost:8082`)
- Airflow peut accéder à la base de données parking via `parking-postgres:5432` (port interne Docker ; port externe : `localhost:5436`)
- Les services externes (API FastAPI, navigateur) accèdent via les ports mappés sur `localhost`

---

## Politique de Redémarrage

Tous les services sont configurés avec `restart: "no"` pour éviter le redémarrage automatique au démarrage du système. Cela permet un contrôle manuel du cycle de vie des conteneurs.

---

## Dépannage

### Airflow ne démarre pas

```bash
# Vérifier les logs
docker compose -f orchestration/docker-compose.yaml logs airflow-webserver

# Réinitialiser la base de données Airflow
docker compose -f orchestration/docker-compose.yaml down
docker volume rm free_parking_sharing_postgres-db-volume
docker compose -f orchestration/docker-compose.yaml up -d
```

### Nominatim ne répond pas

```bash
# Vérifier l'état
docker compose -f orchestration/docker-compose.yaml ps nominatim

# Vérifier les logs
docker compose -f orchestration/docker-compose.yaml logs nominatim

# Tester l'API
curl "http://localhost:8082/search?q=Lille&format=json"
```

### Problèmes de réseau

```bash
# Vérifier le réseau
docker network inspect free_parking_sharing_default

# Recréer le réseau
docker compose -f orchestration/docker-compose.yaml down
docker compose -f orchestration/docker-compose.yaml up -d
```

---

## Documentation Complémentaire

- [Guide d'intégration Nominatim](../docs/nominatim_integration_guide.md)
- [Architecture de géolocalisation](../docs/geolocalization_architecture.md)
- [Guide d'orchestration PBF](../docs/pbf_orchestration_guide.md)
- [Troubleshooting Airflow/Nominatim](../docs/troubleshooting_airflow_nominatim.md)
