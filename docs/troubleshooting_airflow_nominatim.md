# Dépannage du Déploiement Airflow et Nominatim

Ce document résume les problèmes rencontrés lors du déploiement de la stack Airflow/Nominatim et les solutions appliquées.

## 1. Conflit de Port 8080

### Le Problème
Au démarrage de `docker compose up -d`, une erreur indiquait que le port 8080 était déjà utilisé.
```
Error response from daemon: ... Bind for 0.0.0.0:8080 failed: port is already allocated
```

### La Cause
Une ancienne instance d'Airflow (projet `orchestration_b0cece`) tournait encore en arrière-plan, utilisant le port 8080.

### La Solution
Arrêt des anciens processus et nettoyage de Docker.

### Commandes de Debug
```bash
# Identifier ce qui utilise le port 8080
docker ps | grep 8080

# Arrêter les conteneurs spécifiques
docker stop orchestration-airflow-webserver-1 ...

# Nettoyage complet (contient la solution finale)
docker system prune -f --filter "label=com.docker.compose.project=orchestration_b0cece"
```

---

## 2. Erreur d'Authentification PostgreSQL

### Le Problème
Le DAG `pbf_deployment` échouait avec :
```
psycopg2.OperationalError: FATAL: password authentication failed for user "airflow_user"
```

### La Cause
Le DAG était configuré (via `.env`) pour utiliser `airflow_user`, mais le conteneur `parking-postgres` n'avait que l'utilisateur par défaut `parking_user`.

### La Solution
Création d'un script d'initialisation SQL (`init-db.sql`) monté dans `/docker-entrypoint-initdb.d/` pour créer l'utilisateur `airflow_user` automatiquement.

**Note** : Comme le volume existait déjà, le script ne s'est pas lancé tout seul. L'utilisateur a probablement été créé lors d'un `docker compose down -v` ou manuellement.

### Commandes de Debug
```bash
# Vérifier les logs de la tâche Airflow (interface web ou CLI)
# Vérifier si l'utilisateur existe dans la DB
docker exec parking-postgres psql -U parking_user -d parking -c "\du"
```

---

## 3. Permission Denied sur le Socket Docker

### Le Problème
La tâche `restart_nominatim` échouait à redémarrer le conteneur :
```
dial unix /var/run/docker.sock: connect: permission denied
```

### La Cause
Le conteneur Airflow tourne avec l'UID `50000` (airflow user). Le socket Docker sur l'hôte appartient à `root:docker` (GID `999`). L'utilisateur Airflow n'avait pas les droits d'accès au groupe `docker`.

### La Solution
Modification du `docker-compose.yaml` pour ajouter le groupe `999` (docker) aux groupes supplémentaires du conteneur, tout en gardant le GID principal à `0` (root) pour satisfaire les exigences de l'image Airflow.

```yaml
  user: "${AIRFLOW_UID:-50000}:0"
  group_add:
    - "999"
```

### Commandes de Debug
```bash
# Vérifier les permissions du socket sur l'hôte
ls -la /var/run/docker.sock

# Vérifier l'ID du groupe docker
getent group docker | cut -d: -f3  # Résultat: 999

# Vérifier les logs du conteneur quand il échoue (boucle de restart)
docker logs free_parking_sharing-airflow-webserver-1
```
