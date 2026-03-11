# Guide du Catalogue de Données — OpenMetadata

## Vue d'ensemble

Le catalogue de données est déployé via **OpenMetadata 1.5.5** (stack complète Docker Compose). Il centralise les métadonnées de toutes les sources du projet :
- **PostgreSQL Azure** : tables applicatives (`users`, `parkings`, `reservations`, `reviews`, `pbf_metadata`)
- **ADLS Gen2** : containers Bronze, Silver, Gold (architecture Medallion)

Interface web : `http://localhost:8585` (admin / admin)

---

## Démarrage

```bash
cd infrastructure/catalog
docker compose -f docker-compose.catalog.yml up -d

# Vérifier l'état des services (~3-5 min de démarrage)
docker compose -f docker-compose.catalog.yml ps

# Arrêter (libère ~2 Go RAM)
docker compose -f docker-compose.catalog.yml down
```

**Services démarrés :**

| Service | Container | Port | RAM |
|---|---|---|---|
| Base interne | `openmetadata_mysql` | 3306 | — |
| Moteur de recherche | `openmetadata_elasticsearch` | 9200 | 512 Mo |
| Serveur UI | `openmetadata_server` | 8585, 8586 | 1 Go |
| Orchestrateur ingestion | `openmetadata_ingestion` | 8084 | ~500 Mo |

> Le port 8084 est utilisé car 8083 est occupé par l'Airflow principal (`orchestration_cloud`).

---

## Sources Connectées

### PostgreSQL Azure

- **Service OpenMetadata** : `freeparking-postgresql`
- **Type** : Database Service → PostgreSQL
- **Host** : `<project_prefix>-db.postgres.database.azure.com:5432`
- **Base** : `parking`
- **Ingestion** : via pipeline UI OpenMetadata (connecteur natif)

**Tables ingérées :**

| Table | Description | Tags |
|---|---|---|
| `users` | Comptes utilisateurs, données PII | `PII.Sensitive` |
| `parkings` | Places de parking géospatiales | — |
| `reservations` | Historique des réservations | — |
| `reviews` | Avis et notations | — |
| `pbf_metadata` | Traçabilité imports PBF | — |

### ADLS Gen2 — Architecture Medallion

- **Service OpenMetadata** : `freeparking-datalake`
- **Type** : Database Service → Datalake
- **Compte Azure** : `<storage_account_name>`
- **Authentification** : Service Principal `openmetadata-adls-reader` (rôle `Storage Blob Data Reader`)
- **Ingestion** : CLI `metadata ingest` depuis le container `openmetadata_ingestion`

**Containers ingérés :**

| Container | Contenu | Rétention archives |
|---|---|---|
| `bronze` | Fichiers PBF bruts + métadonnées JSON Geofabrik | 90 jours |
| `silver` | Réservé aux transformations futures | — |
| `gold` | PBF filtré osmium (~50 Mo) | 90 jours |

---

## Procédure d'Ingestion ADLS Gen2 (CLI)

L'UI OpenMetadata 1.5.5 ne propose pas de connecteur "Azure Data Lake Storage" dans Storage Services. L'ingestion se fait via la CLI depuis le container `openmetadata_ingestion`.

### Pré-requis

Le Service Principal `openmetadata-adls-reader` doit exister :

```bash
# Créer le SP (une seule fois)
az ad sp create-for-rbac \
  --name "openmetadata-adls-reader" \
  --role "Storage Blob Data Reader" \
  --scopes "/subscriptions/<SUB_ID>/resourceGroups/<resource_group>/providers/Microsoft.Storage/storageAccounts/<storage_account_name>"
# Conserver : appId, password, tenant
```

### Récupérer un JWT Token

```bash
PW=$(echo -n "admin" | base64)
JWT=$(curl -s -X POST http://localhost:8585/api/v1/users/login \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"admin@open-metadata.org\",\"password\":\"$PW\"}" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['accessToken'])")
```

### Créer et exécuter la config d'ingestion

```bash
# Créer le YAML (remplacer les valeurs SP)
cat > /tmp/adls_bronze.yaml << EOF
source:
  type: datalake
  serviceName: <openmetadata_service_name>
  serviceConnection:
    config:
      type: Datalake
      configSource:
        securityConfig:
          clientId: "<SP_APP_ID>"
          clientSecret: "<SP_PASSWORD>"
          tenantId: "<TENANT_ID>"
          accountName: "<storage_account_name>"
      bucketName: "bronze"
  sourceConfig:
    config:
      type: DatabaseMetadata
sink:
  type: metadata-rest
  config: {}
workflowConfig:
  openMetadataServerConfig:
    hostPort: "http://openmetadata_server:8585/api"
    authProvider: openmetadata
    securityConfig:
      jwtToken: "$JWT"
EOF

# Copier et exécuter dans le container
docker cp /tmp/adls_bronze.yaml openmetadata_ingestion:/tmp/adls_bronze.yaml
docker exec openmetadata_ingestion bash -c "metadata ingest -c /tmp/adls_bronze.yaml"

# Répéter pour silver et gold (changer bucketName)
```

---

## Gouvernance RGPD dans l'UI

### Tags PII

1. **Explore → Databases → postgres → parking → public → users**
2. Colonne `email` → **Add Tag** → `PII.Sensitive`
3. Colonne `hashed_password` → **Add Tag** → `PII.Sensitive`

### Descriptions des tables

| Table | Description |
|---|---|
| `users` | Comptes utilisateurs de l'application. Contient des données personnelles (PII). |
| `parkings` | Places de parking gratuites partagées par les utilisateurs. |
| `reservations` | Réservations de places entre utilisateurs. Historique complet. |
| `reviews` | Avis et notations entre utilisateurs. |
| `pbf_metadata` | Métadonnées des fichiers OSM PBF : source Geofabrik, date, taille, région. |

### Ownership

Assigner `admin` comme propriétaire sur `parkings`, `users`, `reservations`, `reviews`, `pbf_metadata`.

---

## Commandes Utiles

```bash
# Voir les logs du serveur
docker compose -f docker-compose.catalog.yml logs openmetadata_server --tail 30

# Voir les logs de l'ingestion
docker compose -f docker-compose.catalog.yml logs openmetadata_ingestion --tail 30

# Recréer le serveur (après modif du docker-compose)
docker compose -f docker-compose.catalog.yml up -d --force-recreate openmetadata

# Vérifier les variables d'env chargées
docker inspect openmetadata_server | python3 -c "
import sys,json; env=json.load(sys.stdin)[0]['Config']['Env']
[print(e) for e in env if 'PIPELINE' in e]"
```

---

## Architecture Réseau

Le réseau Docker `om_network` (externe) permet la communication entre :
- `openmetadata_server` ↔ `openmetadata_ingestion` (pipelines internes)
- `openmetadata_server` ↔ Airflow `orchestration_cloud` (port 8083) pour le lineage des DAGs

```bash
# Créer le réseau si nécessaire
docker network create om_network
```

---

## Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| Bouton "Add Ingestion" grisé | Airflow ingestion non joignable | Vérifier `PIPELINE_SERVICE_CLIENT_ENDPOINT` dans docker-compose, forcer `--force-recreate` |
| Login UI échoue | Trop de tentatives (rate limit) | Redémarrer le container pour vider le cache en mémoire |
| `metadata ingest` : type non reconnu | Extras Azure non installés | `docker exec openmetadata_ingestion pip install 'azure-storage-blob' 'azure-identity'` |
| Token JWT expiré (ingestion CLI) | Token valide 1h seulement | Regénérer via `POST /api/v1/users/login` |
