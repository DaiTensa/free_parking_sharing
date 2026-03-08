# Architecture du Serveur de Géolocalisation

Ce document décrit l'architecture et le fonctionnement du serveur de géocodage auto-hébergé utilisé par l'application.

## Vue d'Ensemble

Le système utilise **Nominatim**, un serveur de géocodage open-source basé sur les données OpenStreetMap. Cette approche garantit l'indépendance vis-à-vis des API tierces payantes et assure la confidentialité des données.

Nominatim tourne :
- **En local** : dans un conteneur Docker, intégré dans `orchestration/docker-compose.yaml`
- **Sur Azure** : sur une **VM Ubuntu IaaS** (Standard_B2s en dev, Standard_D2s_v3 en staging/prod)

---

## Architecture Locale (Docker)

### Configuration

- **Image** : `mediagis/nominatim:4.4` (Nominatim + PostgreSQL optimisé)
- **Ports** :
  - API HTTP : `8082:8080`
  - PostgreSQL interne : `5434:5432`
- **Données** : Volume persistent `free_parking_sharing_nominatim-data`
- **Ressources** : Mémoire partagée `shm_size: 1gb` pour PostgreSQL
- **Réseau** : Partagé avec Airflow et les autres services

### Démarrage

```bash
# Depuis la racine du projet
docker compose -f orchestration/docker-compose.yaml up -d nominatim

# Ou avec l'ensemble des services
docker compose -f orchestration/docker-compose.yaml up -d
```

### Test

```bash
# Géocodage direct
curl "http://localhost:8082/search?q=Lille,France&format=json" | jq

# Géocodage inverse
curl "http://localhost:8082/reverse?lat=50.6292&lon=3.0573&format=json" | jq
```

---

## Architecture Azure (VM IaaS)

### Pourquoi une VM et non Container Apps ?

Nominatim nécessite **~8 Go de RAM stable** pendant la phase d'ingestion PBF. Azure Container Apps est limité à 4 Go dans le profil standard et provoque un OOM Kill du noyau. Une VM IaaS (Standard_B2s, 8 Go RAM) donne le contrôle complet du Disk IO et de la mémoire pour environ 1/3 du coût.

### Configuration Terraform

Module `vm_nominatim` dans `infrastructure/modules/` :

| Paramètre | Dev | Staging/Prod |
|-----------|-----|-------------|
| **VM Size** | Standard_B2s | Standard_D2s_v3 |
| **OS** | Ubuntu 22.04 LTS | Ubuntu 22.04 LTS |
| **Disk** | StandardSSD 64 Go | StandardSSD 64 Go |
| **IP** | Publique (NSG) | Publique (NSG) |

### Outputs Terraform

```bash
terraform output nominatim_public_ip
# → Adresse IP publique de la VM
```

### Test (Azure)

```bash
curl "http://<nominatim_public_ip>:8080/search?q=Lille,France&format=json" | jq
```

### Redémarrage via Airflow (DAG `reload_nominatim_cloud`)

Le DAG envoie un `az vm run-command invoke` à la VM pour recharger Nominatim après un nouveau déploiement PBF :

```bash
az vm run-command invoke \
  --resource-group freeparking-dev-rg \
  --name nominatim-vm \
  --command-id RunShellScript \
  --scripts "sudo systemctl restart nominatim"
```

---

## Flux de Données PBF

1. **Source** : Données téléchargées depuis Geofabrik (format `.osm.pbf`)
2. **Orchestration locale** : DAG `pbf_deployment` gère le téléchargement et redémarre le conteneur Nominatim via Docker socket
3. **Orchestration cloud** : DAGs `pbf_deployment_cloud` + `reload_nominatim_cloud` uploadent le PBF dans ADLS Gen2, puis rechargent la VM
4. **Mise à jour** : Le fichier PBF est rechargé mensuellement (region Nord-Pas-de-Calais)

### Intégrité des Téléchargements

- Téléchargement en streaming par *chunks* (pas de saturation RAM)
- Écriture d'abord dans un fichier `.tmp`
- Vérification du hash MD5 après téléchargement complet
- Remplacement de l'ancienne version uniquement après validation
- Retries automatiques gérés par Airflow

---

## Services de Géocodage

L'interface avec l'application est gérée par :
- **Backend** : `app/utils/geolocation.py`
- **Frontend** : `streamlit_app/utils/geocoding.py`

### 1. Géocodage Inverse (Reverse Geocoding)

Convertit des coordonnées GPS en adresse lisible.

- **Endpoint** : `GET /reverse`
- **Paramètres** : `lat`, `lon`, `format=json`
- **Utilisation** : Afficher l'adresse d'un parking à partir de sa position sur la carte

### 2. Géocodage Direct (Forward Geocoding)

Convertit une adresse textuelle en coordonnées GPS.

- **Endpoint** : `GET /search`
- **Paramètres** : `q` (query), `format=json`
- **Utilisation** : Permettre à un utilisateur de saisir une adresse pour créer un nouveau parking

---

## Avantages de l'Auto-hébergement

1. **Illimité** : Aucune limite de quota ou de facturation par requête
2. **Performance** : Latence réduite (réseau local Docker ou réseau Azure interne)
3. **Confidentialité** : Les adresses des utilisateurs ne sont pas envoyées à Google/Mapbox
4. **Disponibilité** : Fonctionne sans Internet une fois les données chargées

---

## Maintenance (Local)

### Logs

```bash
docker compose -f orchestration/docker-compose.yaml logs -f nominatim
```

### Mise à jour des données cartographiques

```bash
# 1. Arrêter et supprimer le conteneur
docker compose -f orchestration/docker-compose.yaml rm -f nominatim

# 2. Supprimer le volume de données
docker volume rm free_parking_sharing_nominatim-data

# 3. Redémarrer (réingère automatiquement le PBF configuré)
docker compose -f orchestration/docker-compose.yaml up -d nominatim
```

### Statut du service

```bash
docker compose -f orchestration/docker-compose.yaml ps nominatim
```
