"""
DAG de déploiement PBF et mise à jour Nominatim.

Ce DAG automatise :
1. La lecture du dernier fichier de métadonnées archivé
2. La vérification de nouvelle version dans PostgreSQL
3. Le téléchargement du fichier .osm.pbf si nouvelle version
4. La mise à jour de la base de données
5. Le redémarrage de Nominatim
"""
from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator
from airflow.operators.empty import EmptyOperator
from datetime import datetime, timedelta
import json
import os
import requests
import hashlib
import psycopg2
from pathlib import Path
import shutil



@dag(
    dag_id="pbf_deployment",
    description="Déploiement PBF et mise à jour Nominatim",
    start_date=datetime(2024, 1, 1),
    schedule=None,  # Exécution manuelle uniquement
    catchup=False,
    tags=["pbf", "deployment", "nominatim"],
    default_args={
        "owner": "data_engineer",
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
    }
)
def pbf_deployment():
    
    # Configuration
    DATA_DIR = "/opt/airflow/data"
    METADATA_ARCHIVE_DIR = f"{DATA_DIR}/metadatas"
    
    # PostgreSQL Configuration
    PG_HOST = os.getenv("POSTGRES_HOST", "host.docker.internal")
    PG_PORT = int(os.getenv("POSTGRES_PORT"))
    PG_DB = os.getenv("POSTGRES_DB")
    PG_USER = os.getenv("POSTGRES_AIRFLOW_USER")
    PG_PASSWORD = os.getenv("POSTGRES_AIRFLOW_PASSWORD")
    
    # Docker Compose Project Name (for dynamic volume naming)
    PROJECT_NAME = os.getenv("COMPOSE_PROJECT_NAME", "free_parking_sharing")
    
    @task()
    def load_latest_metadata():
        """Charge le dernier fichier de métadonnées archivé."""
        
        # Lister tous les fichiers de métadonnées
        metadata_files = sorted(Path(METADATA_ARCHIVE_DIR).glob("metadata_*.json"), reverse=True)
        
        if not metadata_files:
            raise FileNotFoundError(f"Aucun fichier de métadonnées trouvé dans {METADATA_ARCHIVE_DIR}")
        
        latest_file = metadata_files[0]
        
        # Charger les métadonnées
        with open(latest_file, 'r') as f:
            metadata = json.load(f)
        
        print(f"Métadonnées chargées depuis: {latest_file}")
        print(f"Région: {metadata['region']}, Date: {metadata['last_modified']}")
        
        return metadata
    
    
    @task.branch()
    def check_new_version(metadata: dict):
        """Vérifie si une nouvelle version est disponible."""
        conn = psycopg2.connect(
            host=PG_HOST,
            port=PG_PORT,
            database=PG_DB,
            user=PG_USER,
            password=PG_PASSWORD
        )
        cursor = conn.cursor()
        
        cursor.execute(
            """
            SELECT last_modified, url 
            FROM pbf_metadata 
            WHERE region = %s AND is_current = true
            ORDER BY scraped_at DESC 
            LIMIT 1
            """,
            (metadata['region'],)
        )
        
        result = cursor.fetchone()
        conn.close()
        
        if result is None:
            print("Première version, téléchargement nécessaire")
            return 'download_pbf_file'
        
        db_last_modified = result[0]
        new_last_modified = datetime.fromisoformat(metadata['last_modified'])
        
        if new_last_modified > db_last_modified:
            print(f"Nouvelle version détectée: {new_last_modified} > {db_last_modified}")
            return 'download_pbf_file'
        else:
            print(f"Pas de nouvelle version: {new_last_modified} == {db_last_modified}")
            return 'skip_download'
    
    
    
    @task()
    def download_pbf_file(**context):
        """Télécharge le fichier PBF."""
        # Récupérer metadata depuis XCom (pas de dépendance directe)
        metadata = context['task_instance'].xcom_pull(task_ids='load_latest_metadata')
        
        url = metadata['url']
        file_name = metadata['file_name']
        temp_path = f"{DATA_DIR}/pbf/current/{file_name}.tmp"
        final_path = f"{DATA_DIR}/pbf/current/{file_name}"
        
        print(f"📥 Téléchargement de {url}...")
        
        response = requests.get(url, stream=True)
        response.raise_for_status()
        
        total_size = int(response.headers.get('content-length', 0))
        downloaded = 0
        
        with open(temp_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
                downloaded += len(chunk)
                
                # Log tous les 50MB
                if downloaded % (50 * 1024 * 1024) == 0:
                    progress = (downloaded / total_size) * 100 if total_size > 0 else 0
                    print(f"Progress: {downloaded / (1024*1024):.0f}MB / {total_size / (1024*1024):.0f}MB ({progress:.1f}%)")
        
        # Renommer une fois le téléchargement terminé
        os.rename(temp_path, final_path)
        
        print(f"Téléchargement terminé: {final_path}")
        
        return {
            **metadata,
            'file_path': final_path,
            'file_size': total_size
        }
    
    
    @task()
    def verify_file_integrity(download_info: dict):
        """Calcule le hash MD5 du fichier téléchargé."""
        file_path = download_info['file_path']
        
        print(f"Calcul du hash MD5 pour: {file_path}")
        
        md5_hash = hashlib.md5()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                md5_hash.update(chunk)
        
        checksum = md5_hash.hexdigest()
        
        print(f"MD5: {checksum}")
        
        return {
            **download_info,
            'file_hash': checksum
        }
    
    
    @task()
    def archive_old_version(file_info: dict):
        """Archive l'ancienne version du fichier."""
        
        current_dir = Path(f"{DATA_DIR}/pbf/current")
        archive_dir = Path(f"{DATA_DIR}/pbf/archive")
        archive_dir.mkdir(exist_ok=True)
        
        # Trouver les anciens fichiers
        old_files = [f for f in current_dir.glob("*.osm.pbf") if f.name != file_info['file_name']]
        
        for old_file in old_files:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            archive_name = f"{old_file.stem}_{timestamp}.osm.pbf"
            archive_path = archive_dir / archive_name
            
            shutil.move(str(old_file), str(archive_path))
            print(f"Archivé: {old_file.name} → {archive_name}")
        
        return file_info
    
    
    @task()
    def update_database(file_info: dict):
        """Met à jour la base de données PostgreSQL."""
        conn = psycopg2.connect(
            host=PG_HOST,
            port=PG_PORT,
            database=PG_DB,
            user=PG_USER,
            password=PG_PASSWORD
        )
        cursor = conn.cursor()
        
        try:
            # Désactiver les anciennes versions
            cursor.execute(
                "UPDATE pbf_metadata SET is_current = false WHERE region = %s AND is_current = true",
                (file_info['region'],)
            )
            
            # Insérer la nouvelle version
            cursor.execute(
                """
                INSERT INTO pbf_metadata 
                (region, url, file_size, last_modified, file_hash, metadata_text, 
                 download_status, local_path, downloaded_at, is_current)
                VALUES (%s, %s, %s, %s, %s, %s, 'completed', %s, %s, true)
                RETURNING id
                """,
                (
                    file_info['region'],
                    file_info['url'],
                    file_info['file_size'],
                    file_info['last_modified'],
                    file_info['file_hash'],
                    file_info['metadata_text'],
                    file_info['file_path'],
                    datetime.now()
                )
            )
            
            inserted_id = cursor.fetchone()[0]
            conn.commit()
            print(f"Base de données mise à jour: {inserted_id}")
            
        finally:
            conn.close()
        
        return file_info
    
    
    # Tâche vide pour le skip
    skip_download_task = EmptyOperator(task_id='skip_download')
    
    
    # Créer un lien symbolique pour Nominatim
    create_symlink = BashOperator(
        task_id='create_symlink_for_nominatim',
        trigger_rule='none_failed_min_one_success',
        bash_command="""
        cd /opt/airflow/data/pbf/current
        LATEST_FILE=$(ls -t *.osm.pbf 2>/dev/null | head -1)
        if [ -n "$LATEST_FILE" ]; then
            ln -sf "$LATEST_FILE" latest.osm.pbf
            echo "Lien symbolique créé: latest.osm.pbf → $LATEST_FILE"
        else
            echo "Aucun fichier PBF trouvé"
        fi
        """
    )
    
    # Redémarrer Nominatim pour charger le nouveau fichier PBF
    @task()
    def restart_nominatim():
        """Redémarre Nominatim Docker container (mode local)."""
        return restart_nominatim_local()
    
    def restart_nominatim_local():
        """Redémarre Nominatim Docker container (mode local)."""
        import docker
        import time
        
        print(" Redémarrage de Nominatim pour charger le nouveau fichier PBF...")
        
        try:
            # Connexion au daemon Docker
            client = docker.from_env()
            
            # Nom du conteneur et du volume
            container_name = "nominatim"
            volume_name = f"{PROJECT_NAME}_nominatim-data"
            
            # 1. Arrêter le conteneur s'il existe
            try:
                container = client.containers.get(container_name)
                print(f" Conteneur {container_name} trouvé (status: {container.status})")
                
                if container.status == "running":
                    print("  Arrêt du conteneur...")
                    container.stop(timeout=10)
                    print(" Conteneur arrêté")
                
                # 2. Supprimer le conteneur
                print("  Suppression du conteneur...")
                container.remove(force=True)
                print(" Conteneur supprimé")
                
            except docker.errors.NotFound:
                print(f"ℹ  Conteneur {container_name} non trouvé, passage à l'étape suivante")
            
            # 3. Supprimer le volume de données pour forcer le réimport
            try:
                volume = client.volumes.get(volume_name)
                print(f"💾 Volume {volume_name} trouvé")
                print("  Suppression du volume de données...")
                volume.remove(force=True)
                print(" Volume supprimé")
            except docker.errors.NotFound:
                print(f"ℹ  Volume {volume_name} non trouvé")
            except docker.errors.APIError as e:
                print(f"  Impossible de supprimer le volume : {str(e)}")
                print("   Le volume sera réutilisé")
            
            # 4. Redémarrer Nominatim
            print(" Redémarrage de Nominatim...")
            
            # Récupérer le réseau du projet
            network_name = f"{PROJECT_NAME}_default"
            try:
                network = client.networks.get(network_name)
            except docker.errors.NotFound:
                print(f"  Réseau {network_name} non trouvé, création...")
                network = client.networks.create(network_name)
            
            # Configuration du conteneur (doit correspondre au docker-compose.yaml)
            container_config = {
                "image": "mediagis/nominatim:4.4",
                "name": container_name,
                "detach": True,
                "environment": {
                    "PBF_PATH": "/nominatim/data/latest.osm.pbf",
                    "IMPORT_WIKIPEDIA": "false",
                    "NOMINATIM_PASSWORD": "very_secure_password"
                },
                "volumes": {
                    volume_name: {"bind": "/var/lib/postgresql/14/main", "mode": "rw"},
                    "/home/dai/Documents/Python_Projects/free_parking_sharing/data/pbf/current": {
                        "bind": "/nominatim/data",
                        "mode": "rw"
                    }
                },
                "ports": {
                    "8080/tcp": 8082,
                    "5432/tcp": 5434
                },
                "shm_size": "1g",
                "network": network_name,
                # Labels Docker Compose pour maintenir la cohérence
                "labels": {
                    "com.docker.compose.project": PROJECT_NAME,
                    "com.docker.compose.service": "nominatim",
                    "com.docker.compose.config-hash": "",
                    "com.docker.compose.container-number": "1",
                    "com.docker.compose.oneoff": "False",
                    "com.docker.compose.version": "2.24.0"
                }
            }
            
            # Créer et démarrer le conteneur
            new_container = client.containers.run(**container_config)
            print(f" Nominatim redémarré (ID: {new_container.short_id})")
            print(" Import en cours (cela peut prendre 10-30 minutes selon la taille des données)")
            print(f" Vérifiez les logs: docker logs -f {container_name}")
            
            return "Nominatim redémarré avec succès"
            
        except Exception as e:
            print(f" Erreur lors du redémarrage de Nominatim : {str(e)}")
            raise
        finally:
            try:
                client.close()
            except:
                pass

    # Tâche de fin
    end_task = EmptyOperator(task_id='end', trigger_rule='none_failed_min_one_success')
    
    
    # Workflow principal
    metadata = load_latest_metadata()
    branch = check_new_version(metadata)
    
    # Branche téléchargement - download_pbf_file récupère metadata via XCom
    download_info = download_pbf_file()
    verified_info = verify_file_integrity(download_info)
    archived_info = archive_old_version(verified_info)
    updated_info = update_database(archived_info)
    
    # Appeler restart_nominatim pour créer l'instance de la tâche
    restart_task = restart_nominatim()
    
    # Dépendances - branch contrôle le flux
    branch >> [download_info, skip_download_task]
    
    # Si téléchargement : update_database -> create_symlink -> restart_nominatim -> end
    updated_info >> create_symlink >> restart_task >> end_task
    
    # Si skip : skip_download -> end (pas de redémarrage)
    skip_download_task >> end_task


# Instancier le DAG
pbf_deployment()
