"""
DAG de deploiement PBF - Mode Cloud Azure.

Ce DAG automatise :
1. Lecture de la derniere metadonnee depuis ADLS Bronze
2. Verification si nouvelle version disponible (PostgreSQL Azure)
3. Telechargement du fichier PBF depuis Geofabrik
4. Upload du fichier PBF vers ADLS Gen2 (conteneur Bronze)
5. Mise a jour de la base de donnees PostgreSQL Azure

Cibles Azure :
- ADLS Gen2 (Bronze) : stockage fichiers PBF + archive
- PostgreSQL Flexible Server : table pbf_metadata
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


@dag(
    dag_id="pbf_deployment_cloud",
    description="Deploiement PBF vers Azure (ADLS Bronze + PostgreSQL Flexible)",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    tags=["pbf", "deployment", "azure", "nominatim", "adls"],
    default_args={
        "owner": "data_engineer",
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
    }
)
def pbf_deployment_cloud():

    TEMP_DIR = "/opt/airflow/data/pbf/temp"

    # Variables Azure
    STORAGE_ACCOUNT = os.environ["AZURE_STORAGE_ACCOUNT"]
    CONTAINER_BRONZE = "bronze"
    RESOURCE_GROUP = os.environ["AZURE_RESOURCE_GROUP"]

    # Variables PostgreSQL Azure
    PG_HOST = os.environ["POSTGRES_HOST"]
    PG_PORT = int(os.environ.get("POSTGRES_PORT", 5432))
    PG_DB = os.environ["POSTGRES_DB"]
    PG_USER = os.environ["POSTGRES_AIRFLOW_USER"]
    PG_PASSWORD = os.environ["POSTGRES_AIRFLOW_PASSWORD"]

    def get_pg_connection():
        """Retourne une connexion PostgreSQL Azure (SSL requis)."""
        return psycopg2.connect(
            host=PG_HOST,
            port=PG_PORT,
            database=PG_DB,
            user=PG_USER,
            password=PG_PASSWORD,
            sslmode="require"
        )

    @task()
    def load_latest_metadata_from_adls():
        """Charge le dernier fichier de metadonnees depuis ADLS Bronze."""
        from azure.storage.blob import BlobServiceClient
        from azure.identity import DefaultAzureCredential

        storage_key = os.environ.get("AZURE_STORAGE_KEY", "")
        if storage_key:
            blob_service = BlobServiceClient(
                account_url=f"https://{STORAGE_ACCOUNT}.blob.core.windows.net",
                credential=storage_key
            )
        else:
            credential = DefaultAzureCredential()
            blob_service = BlobServiceClient(
                account_url=f"https://{STORAGE_ACCOUNT}.blob.core.windows.net",
                credential=credential
            )
        container_client = blob_service.get_container_client(CONTAINER_BRONZE)

        # Lister les blobs de metadonnees et prendre le plus recent
        blobs = sorted(
            container_client.list_blobs(name_starts_with="pbf/metadatas/metadata_"),
            key=lambda b: b.last_modified,
            reverse=True
        )

        if not blobs:
            raise FileNotFoundError("Aucune metadonnee trouvee dans ADLS Bronze pbf/metadatas/")

        latest_blob = blobs[0]
        blob_client = blob_service.get_blob_client(CONTAINER_BRONZE, latest_blob.name)
        content = blob_client.download_blob().readall().decode('utf-8')
        metadata = json.loads(content)

        print(f"Metadonnees chargees: {latest_blob.name}")
        print(f"Region: {metadata['region']}, Date: {metadata['last_modified']}")
        return metadata

    @task.branch()
    def check_new_version(metadata: dict):
        """Verifie si une nouvelle version est disponible dans PostgreSQL Azure."""
        conn = get_pg_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT last_modified FROM pbf_metadata
            WHERE region = %s AND is_current = true
            ORDER BY scraped_at DESC LIMIT 1
            """,
            (metadata['region'],)
        )
        result = cursor.fetchone()
        conn.close()

        if result is None:
            print("Premiere version, telechargement necessaire")
            return 'download_pbf_file'

        from datetime import timezone
        
        db_last_modified = result[0]
        if db_last_modified.tzinfo is None:
            db_last_modified = db_last_modified.replace(tzinfo=timezone.utc)
            
        new_last_modified = datetime.fromisoformat(metadata['last_modified'])
        if new_last_modified.tzinfo is None:
            new_last_modified = new_last_modified.replace(tzinfo=timezone.utc)

        if new_last_modified > db_last_modified:
            print(f"Nouvelle version detectee: {new_last_modified} > {db_last_modified}")
            return 'download_pbf_file'
        else:
            print(f"Pas de nouvelle version: {new_last_modified} == {db_last_modified}")
            return 'skip_download'

    skip_download_task = EmptyOperator(task_id='skip_download')

    @task()
    def download_pbf_file(**context):
        """Telecharge le fichier PBF depuis Geofabrik vers un dossier temporaire local."""
        metadata = context['task_instance'].xcom_pull(task_ids='load_latest_metadata_from_adls')
        url = metadata['url']
        file_name = metadata['file_name']

        os.makedirs(TEMP_DIR, exist_ok=True)
        temp_path = f"{TEMP_DIR}/{file_name}.tmp"
        final_path = f"{TEMP_DIR}/{file_name}"

        print(f"Telechargement de {url}...")
        response = requests.get(url, stream=True)
        response.raise_for_status()

        total_size = int(response.headers.get('content-length', 0))
        downloaded = 0

        with open(temp_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
                downloaded += len(chunk)
                if downloaded % (100 * 1024 * 1024) == 0:
                    progress = (downloaded / total_size) * 100 if total_size > 0 else 0
                    print(f"Progress: {downloaded / (1024*1024):.0f}MB ({progress:.1f}%)")

        os.rename(temp_path, final_path)
        print(f"Telechargement termine: {final_path}")
        return {**metadata, 'file_path': final_path, 'file_size': total_size}

    @task()
    def upload_pbf_to_adls(download_info: dict):
        """Upload le fichier PBF vers ADLS Gen2 Bronze."""
        from azure.storage.blob import BlobServiceClient

        file_path = download_info['file_path']
        file_name = download_info['file_name']
        blob_name = f"pbf/files/{file_name}"

        print(f"Upload vers ADLS: {CONTAINER_BRONZE}/{blob_name}")

        from azure.identity import DefaultAzureCredential
        storage_key = os.environ.get("AZURE_STORAGE_KEY", "")
        if storage_key:
            blob_service = BlobServiceClient(
                account_url=f"https://{STORAGE_ACCOUNT}.blob.core.windows.net",
                credential=storage_key
            )
        else:
            credential = DefaultAzureCredential()
            blob_service = BlobServiceClient(
                account_url=f"https://{STORAGE_ACCOUNT}.blob.core.windows.net",
                credential=credential
            )
        blob_client = blob_service.get_blob_client(CONTAINER_BRONZE, blob_name)

        with open(file_path, 'rb') as f:
            blob_client.upload_blob(f, overwrite=True)

        # Calcul hash MD5
        md5_hash = hashlib.md5()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                md5_hash.update(chunk)
        checksum = md5_hash.hexdigest()

        print(f"Upload reussi: {CONTAINER_BRONZE}/{blob_name} (md5={checksum})")

        # Suppression du fichier local temporaire apres upload
        os.remove(file_path)
        print(f"Fichier local supprime: {file_path}")

        adls_path = f"abfss://{CONTAINER_BRONZE}@{STORAGE_ACCOUNT}.dfs.core.windows.net/{blob_name}"
        return {**download_info, 'adls_path': adls_path, 'file_hash': checksum}

    @task()
    def update_database(file_info: dict):
        """Met a jour la table pbf_metadata sur PostgreSQL Azure Flexible Server."""
        conn = get_pg_connection()
        cursor = conn.cursor()

        try:
            cursor.execute(
                "UPDATE pbf_metadata SET is_current = false WHERE region = %s AND is_current = true",
                (file_info['region'],)
            )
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
                    file_info.get('metadata_text', ''),
                    file_info['adls_path'],
                    datetime.now()
                )
            )
            inserted_id = cursor.fetchone()[0]
            conn.commit()
            print(f"PostgreSQL Azure mis a jour: id={inserted_id}, region={file_info['region']}")
        finally:
            conn.close()

        return file_info

    end_task = EmptyOperator(task_id='end', trigger_rule='none_failed_min_one_success')

    # Workflow
    metadata = load_latest_metadata_from_adls()
    branch = check_new_version(metadata)

    download_info = download_pbf_file()
    uploaded_info = upload_pbf_to_adls(download_info)
    updated_info = update_database(uploaded_info)

    branch >> [download_info, skip_download_task]
    updated_info >> end_task
    skip_download_task >> end_task


dag_instance = pbf_deployment_cloud()
