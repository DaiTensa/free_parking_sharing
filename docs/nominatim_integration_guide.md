# Guide d'Intégration Nominatim

## Vue d'Ensemble

L'application utilise un **serveur Nominatim auto-hébergé** pour convertir des adresses en coordonnées GPS (géocodage direct) et l'inverse (géocodage inverse). Nominatim repose sur les données OpenStreetMap importées au format PBF.

Deux modules l'utilisent :
- **Frontend** : `streamlit_app/utils/geocoding.py`
- **Backend** : `app/utils/geolocation.py`

---

## Architecture

### Local (Docker)

```
Utilisateur Streamlit
      ↓ saisit "Lille"
streamlit_app/pages/1_Carte.py
      ↓ geocode_address()
streamlit_app/utils/geocoding.py
      ↓ GET /search?q=Lille&format=json
Nominatim API (localhost:8082)
      ↓ requêtes SQL
PostgreSQL interne Nominatim (port 5434)
      ↓ JSON [{lat, lon, display_name}]
1_Carte.py
      ↓ GET /api/v1/parkings?lat=...&lon=...&radius=...
FastAPI Backend (localhost:8000)
      ↓ marqueurs Folium
Carte affichée
```

### Azure (VM IaaS)

```
FastAPI / Streamlit (Container Apps)
      ↓ GET /search ou /reverse
Nominatim API (http://<nominatim_public_ip>:8080)
      ↓ requêtes SQL
PostgreSQL interne Nominatim (non exposé)
      ↓ JSON
Réponse géocodée
```

> Sur Azure, Nominatim tourne sur une VM Ubuntu IaaS (Standard_B2s en dev). L'IP publique est disponible via `terraform output nominatim_public_ip`. Le PostgreSQL interne reste non exposé — seul le port 8080 (API HTTP) est accessible.

---

## Flux de Géocodage Direct (Adresse → GPS)

### 1. Saisie utilisateur

**Fichier** : `streamlit_app/pages/1_Carte.py`

```python
location_input = st.text_input(
    "Ville ou lieu",
    placeholder="Ex: Lille, Roubaix, Place de la République Paris"
)
```

### 2. Appel du module de géocodage

```python
if search_button:
    with st.spinner(f"Recherche de '{location_input}'..."):
        lat, lon, full_address = geocode_location(location_input)
```

### 3. Requête HTTP vers Nominatim

**Fichier** : `streamlit_app/utils/geocoding.py`

```python
def geocode_address(query: str) -> Optional[Dict[str, Any]]:
    url = f"{NOMINATIM_BASE_URL}/search"
    params = {
        "format": "json",
        "q": query
    }
    response = requests.get(url, params=params, timeout=TIMEOUT)
```

**Requête réelle** :
```http
GET http://localhost:8082/search?format=json&q=Lille
```

### 4. Traitement interne Nominatim

Nominatim interroge son PostgreSQL avec une requête sur la table `placex` :

```sql
-- Exemple simplifié
SELECT
    osm_type, osm_id, class, type, name,
    ST_Y(centroid) as lat,
    ST_X(centroid) as lon,
    importance
FROM placex
WHERE name->'name' ILIKE '%Lille%'
ORDER BY importance DESC
LIMIT 10;
```

### 5. Réponse JSON

```json
[
  {
    "place_id": 360469,
    "osm_type": "relation",
    "osm_id": 1643919,
    "lat": "50.61806395",
    "lon": "3.045303691127442",
    "display_name": "Lille, Nord, France",
    "class": "boundary",
    "type": "administrative",
    "importance": 0.3233433333333333
  }
]
```

### 6. Extraction du résultat

```python
data = response.json()
if data:
    result = data[0]
    return {
        "lat": float(result["lat"]),
        "lon": float(result["lon"]),
        "display_name": result.get("display_name", "")
    }
```

### 7. Recherche des parkings par rayon

```python
params = {
    "latitude": lat,
    "longitude": lon,
    "radius": radius  # km
}
response = requests.get(
    f"{BACKEND_URL}/api/v1/parkings",
    params=params
)
```

---

## Géocodage Inverse (GPS → Adresse)

Utilisé lors de l'ajout d'un parking : les coordonnées cliquées sur la carte sont converties en adresse lisible.

**Fichier** : `streamlit_app/utils/geocoding.py`

```python
def reverse_geocode(lat: float, lon: float) -> Optional[Dict[str, Any]]:
    url = f"{NOMINATIM_BASE_URL}/reverse"
    params = {
        "lat": lat,
        "lon": lon,
        "format": "json",
        "addressdetails": 1
    }
    response = requests.get(url, params=params, timeout=TIMEOUT)
    data = response.json()
    address = data.get("address", {})

    return {
        "street_number": address.get("house_number", ""),
        "street_name": address.get("road", ""),
        "city": address.get("city") or address.get("town"),
        "postal_code": address.get("postcode", ""),
        "display_name": data.get("display_name", "")
    }
```

**Requête** :
```http
GET http://localhost:8082/reverse?lat=50.6292&lon=3.0573&format=json&addressdetails=1
```

**Réponse** :
```json
{
  "display_name": "Place de la République, Lille, Nord, 59000, France",
  "address": {
    "road": "Place de la République",
    "city": "Lille",
    "postcode": "59000",
    "country": "France"
  }
}
```

---

## Utilisation côté Backend

**Fichier** : `app/utils/geolocation.py`

Le backend utilise également Nominatim pour le géocodage, en complément du calcul Haversine pour la recherche par rayon :

```python
# Calcul de distance Haversine (sans appel Nominatim)
# utilisé dans GET /api/v1/parkings?latitude=...&longitude=...&radius=...

# Géocodage via Nominatim (appel HTTP)
# utilisé pour convertir une adresse en coordonnées lors de la création d'un parking
```

---

## Configuration

### Local — `orchestration/docker-compose.yaml`

```yaml
nominatim:
  image: mediagis/nominatim:4.4
  container_name: nominatim
  ports:
    - "8082:8080"   # API HTTP
    - "5434:5432"   # PostgreSQL interne (DBeaver)
  environment:
    - PBF_PATH=/nominatim/data/latest.osm.pbf
    - IMPORT_WIKIPEDIA=false
    - NOMINATIM_PASSWORD=very_secure_password
  volumes:
    - nominatim-data:/var/lib/postgresql/14/main
    - ${AIRFLOW_PROJ_DIR:-.}/../data/pbf/current:/nominatim/data
  shm_size: 1gb
  restart: "no"
```

### URL Nominatim par environnement

| Environnement | `NOMINATIM_BASE_URL` |
|---------------|----------------------|
| Local | `http://localhost:8082` |
| Azure | `http://<nominatim_public_ip>:8080` |

La variable `NOMINATIM_BASE_URL` est injectée via `.env` (local) ou variables d'environnement des Container Apps (Azure).

### Timeout

```python
TIMEOUT = 5  # secondes
```

### Données importées

| Paramètre | Valeur |
|-----------|--------|
| **Source** | Geofabrik (OpenStreetMap) |
| **Région** | Nord-Pas-de-Calais, France |
| **Format** | `.osm.pbf` |
| **Mise à jour** | Via DAG `pbf_deployment` (local) ou `pbf_deployment_cloud` (Azure) |

---

## Gestion des Erreurs

```python
except requests.exceptions.Timeout:
    raise Exception("Le serveur de géocodage ne répond pas (timeout)")
except requests.exceptions.ConnectionError:
    raise Exception("Impossible de se connecter au serveur de géocodage")
except Exception as e:
    raise Exception(f"Erreur de géocodage : {str(e)}")
```

---

## Commandes de Débogage

```bash
# Tester le géocodage direct
curl "http://localhost:8082/search?q=Lille&format=json" | jq

# Tester le géocodage inverse
curl "http://localhost:8082/reverse?lat=50.6292&lon=3.0573&format=json&addressdetails=1" | jq

# Statut du serveur
curl "http://localhost:8082/status"

# Logs du conteneur
docker logs nominatim --tail 50

# Sur Azure
curl "http://<nominatim_public_ip>:8080/search?q=Lille&format=json" | jq
```

---

## Points Clés

1. **Auto-hébergé** : aucune dépendance à Google Maps / Mapbox, pas de quota, pas de facturation
2. **Communication HTTP** : requêtes GET simples, réponses JSON
3. **Deux sens** : géocodage direct (recherche) et inverse (ajout de parking)
4. **Deux environnements** : Docker local (port 8082) et VM Azure (port 8080)
5. **Mise à jour des données** : orchestrée par Airflow via les DAGs PBF
