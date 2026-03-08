"""
DAG de scraping des metadonnees PBF - Mode Cloud Azure.

Ce DAG automatise :
1. L'execution du scraper Scrapy pour extraire les metadonnees PBF depuis Geofabrik
2. Le parsing des metadonnees
3. L'upload des metadonnees JSON vers ADLS Gen2 (conteneur Bronze)

Cible : Azure Data Lake Storage Gen2
Pas de stockage local.
"""
from airflow.decorators import dag, task
from datetime import datetime, timedelta
import json
import os
import subprocess
import re


@dag(
    dag_id="pbf_scraper_cloud",
    description="Scraping PBF et upload metadonnees vers ADLS Gen2 Bronze",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    tags=["pbf", "scraper", "azure", "adls", "bronze"],
    default_args={
        "owner": "data_engineer",
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
    }
)
def pbf_scraper_cloud():

    SCRAPER_DIR = "/opt/airflow/scraper/pbfcrwal"
    TEMP_DIR = "/opt/airflow/data/pbf"
    REGION = "nord-pas-de-calais"

    # Variables Azure (injectees depuis docker-compose / .env)
    STORAGE_ACCOUNT = os.environ["AZURE_STORAGE_ACCOUNT"]
    CONTAINER_BRONZE = "bronze"
    # DefaultAzureCredential lit automatiquement AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET
    # depuis les variables d'environnement injectees par docker-compose

    @task()
    def run_scrapy_spider():
        """Execute le spider Scrapy pour extraire les metadonnees PBF."""
        output_file = f"{TEMP_DIR}/metadata_temp.jsonl"

        result = subprocess.run(
            ["python", "scrap_process.py", output_file],
            cwd=SCRAPER_DIR,
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            raise Exception(f"Scraper failed: {result.stderr}")

        print(f"Scraper completed: {output_file}")
        return output_file

    @task()
    def parse_metadata(metadata_file: str):
        """Parse le fichier JSON et extrait les informations."""
        with open(metadata_file, 'r') as f:
            data = json.loads(f.readline())

        text = data['text']
        iso_date_pattern = r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)'
        match = re.search(iso_date_pattern, text)

        if not match:
            raise ValueError(f"Could not extract timestamp from text: {text}")

        last_modified_str = match.group(1)
        last_modified = datetime.strptime(last_modified_str, '%Y-%m-%dT%H:%M:%SZ')

        metadata = {
            'url': data['url'],
            'last_modified': last_modified.isoformat(),
            'file_name': data['url'].split('/')[-1],
            'region': REGION,
            'metadata_text': text,
            'scraped_at': datetime.now().isoformat()
        }

        print(f"Metadata parsed: region={metadata['region']}, date={metadata['last_modified']}")
        return metadata

    @task()
    def upload_metadata_to_adls(metadata: dict):
        """Upload les metadonnees JSON vers ADLS Gen2 conteneur Bronze."""
        from azure.storage.blob import BlobServiceClient
        from azure.identity import DefaultAzureCredential

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        blob_name = f"pbf/metadatas/metadata_{timestamp}.json"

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

        blob_client = blob_service.get_blob_client(
            container=CONTAINER_BRONZE,
            blob=blob_name
        )

        metadata_json = json.dumps(metadata, indent=2, ensure_ascii=False)
        blob_client.upload_blob(metadata_json, overwrite=True)

        print(f"Upload reussi: {CONTAINER_BRONZE}/{blob_name}")

        # Nettoyage du fichier temporaire
        temp_file = f"{TEMP_DIR}/metadata_temp.jsonl"
        if os.path.exists(temp_file):
            os.remove(temp_file)
            print(f"Fichier temporaire supprime: {temp_file}")

        return {
            'adls_path': f"abfss://{CONTAINER_BRONZE}@{STORAGE_ACCOUNT}.dfs.core.windows.net/{blob_name}",
            'metadata': metadata
        }

    # Workflow
    metadata_file = run_scrapy_spider()
    metadata = parse_metadata(metadata_file)
    upload_metadata_to_adls(metadata)


pbf_scraper_cloud()
