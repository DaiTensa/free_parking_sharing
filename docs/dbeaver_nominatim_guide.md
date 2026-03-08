# Configuration DBeaver pour Nominatim - Guide Rapide

## Paramètres de Connexion

Nominatim expose son PostgreSQL interne sur le **port 5434** (local) via `orchestration/docker-compose.yaml`.

### Environnements

| Environnement | Host | Port PostgreSQL | Port API HTTP |
|---------------|------|-----------------|---------------|
| **Local (Docker)** | `localhost` | `5434` | `8082` |
| **Azure (VM IaaS)** | `<nominatim_public_ip>` | Non exposé | `8080` |

> Sur Azure, la base PostgreSQL interne de Nominatim n'est pas exposée à l'extérieur. Utiliser l'API HTTP pour les requêtes de géocodage.

---

## Connexion DBeaver — Local

### Étape 1 : Créer une Nouvelle Connexion

1. Ouvrez **DBeaver**
2. Cliquez sur `Database` → `New Database Connection`
3. Sélectionnez **PostgreSQL**
4. Cliquez sur `Next`

### Étape 2 : Configurer la Connexion

| Paramètre | Valeur |
|-----------|--------|
| **Host** | `localhost` |
| **Port** | `5434` |
| **Database** | `nominatim` |
| **Username** | `nominatim` |
| **Password** | `very_secure_password` |

Le port est **5434** car le port 5432 est déjà utilisé (Airflow metadata DB) et le port 5436 par le PostgreSQL applicatif (parkings).

### Étape 3 : Tester et Finaliser

1. Cliquez sur **Test Connection** (DBeaver télécharge le driver PostgreSQL si nécessaire)
2. Vous devriez voir : **"Connected"**
3. Cliquez sur **Finish**

---

## Structure de la Base de Données

### Tables Principales

| Table | Description | Entrées (approx.) |
|-------|-------------|-------------------|
| **placex** | Lieux géocodés principaux | Plusieurs milliers |
| **location_property_osmline** | Adresses interpolées | Variable |
| **search_name** | Index de recherche full-text | Plusieurs milliers |
| **word** | Tokens de recherche | Plusieurs milliers |
| **country_name** | Noms des pays | ~250 |
| **import_status** | Statut et date d'importation | 1 |

---

## Requêtes SQL Utiles

### 1. Voir les Types de Lieux Disponibles

```sql
SELECT DISTINCT class, type, COUNT(*) as count
FROM placex
GROUP BY class, type
ORDER BY count DESC
LIMIT 20;
```

### 2. Rechercher des Lieux (ex: Lille)

```sql
SELECT
    osm_type,
    osm_id,
    class,
    type,
    name->'name' as nom,
    ST_Y(centroid) as latitude,
    ST_X(centroid) as longitude
FROM placex
WHERE name->'name' ILIKE '%Lille%'
LIMIT 10;
```

### 3. Statistiques Générales

```sql
SELECT
    COUNT(*) as total_places,
    COUNT(DISTINCT class) as distinct_classes,
    COUNT(DISTINCT type) as distinct_types
FROM placex;
```

### 4. Voir les Données d'une Ville Spécifique

```sql
SELECT
    class,
    type,
    name->'name' as nom,
    ST_Y(centroid) as lat,
    ST_X(centroid) as lon
FROM placex
WHERE name->'name' = 'Lille'
AND class IN ('place', 'boundary')
ORDER BY importance DESC;
```

### 5. Reverse Geocoding par Coordonnées

```sql
SELECT
    name->'name' as nom,
    class,
    type,
    ST_Distance(
        centroid::geography,
        ST_SetSRID(ST_MakePoint(3.0573, 50.6292), 4326)::geography
    ) as distance_meters
FROM placex
WHERE ST_DWithin(
    centroid::geography,
    ST_SetSRID(ST_MakePoint(3.0573, 50.6292), 4326)::geography,
    1000
)
ORDER BY distance_meters
LIMIT 10;
```

### 6. Taille de la Base de Données

```sql
SELECT pg_size_pretty(pg_database_size('nominatim')) as database_size;
```

### 7. Vérifier le Statut d'Importation

```sql
SELECT * FROM import_status;
```

---

## Informations sur le Conteneur

| Paramètre | Valeur |
|-----------|--------|
| **Image** | `mediagis/nominatim:4.4` |
| **Données PBF** | `data/pbf/current/latest.osm.pbf` |
| **Région importée** | Nord-Pas-de-Calais (Geofabrik) |
| **Volume données** | `free_parking_sharing_nominatim-data` |
| **Mémoire partagée** | `shm_size: 1gb` |

---

## Commandes Docker Utiles

Toutes les commandes utilisent `orchestration/docker-compose.yaml` depuis la **racine du projet**.

```bash
# Démarrer Nominatim (et tous les services)
docker compose -f orchestration/docker-compose.yaml up -d nominatim

# Voir les logs
docker compose -f orchestration/docker-compose.yaml logs -f nominatim

# Redémarrer
docker compose -f orchestration/docker-compose.yaml restart nominatim

# Arrêter
docker compose -f orchestration/docker-compose.yaml stop nominatim

# Accès direct à PostgreSQL (sans DBeaver)
docker exec -it nominatim su - postgres -c "psql -d nominatim"

# Lister les tables
docker exec nominatim su - postgres -c "psql -d nominatim -c '\dt'"
```

---

## Ports du Projet (Récapitulatif)

Pour éviter les confusions entre les différentes bases PostgreSQL du projet :

| Service | Port local | Base de données |
|---------|------------|-----------------|
| Airflow (metadata) | `5432` | `airflow` |
| Nominatim (interne) | `5434` | `nominatim` |
| Application (parkings) | `5436` | `parking` |

---

## Dépannage

### Erreur "Connection refused"

```bash
# Vérifier que le conteneur est actif
docker ps | grep nominatim

# Vérifier les ports exposés
docker port nominatim
```

### Erreur "Authentication failed"

Vérifiez :
- Mot de passe : `very_secure_password`
- Utilisateur : `nominatim`
- Port : `5434`
- Database : `nominatim`

### Nominatim pas encore initialisé

Le premier démarrage importe le fichier PBF — cela peut prendre **15-30 minutes**. Vérifier la progression :

```bash
docker compose -f orchestration/docker-compose.yaml logs -f nominatim | grep -i import
```

L'import est terminé quand les logs affichent `nominatim_api` ou `Nominatim is ready`.

### Mettre à jour les données cartographiques

```bash
# Supprimer le conteneur et le volume
docker compose -f orchestration/docker-compose.yaml rm -f nominatim
docker volume rm free_parking_sharing_nominatim-data

# Placer le nouveau fichier PBF
# (via le DAG pbf_deployment ou manuellement)
cp nouveau_fichier.osm.pbf data/pbf/current/latest.osm.pbf

# Redémarrer (réimporte automatiquement)
docker compose -f orchestration/docker-compose.yaml up -d nominatim
```
