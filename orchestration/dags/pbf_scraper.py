"""
DAG de scraping des métadonnées PBF.

Ce DAG automatise :
1. L'exécution du scraper Scrapy pour extraire les métadonnées PBF
2. Le parsing des métadonnées
3. L'archivage des métadonnées en JSON avec timestamp
"""
from airflow.decorators import dag, task
from datetime import datetime, timedelta
import json
import os
import subprocess
import re



@dag(
    dag_id="pbf_scraper",
    description="Scraping et archivage des métadonnées PBF",
    start_date=datetime(2024, 1, 1),
    schedule=None,  # Exécution manuelle uniquement
    catchup=False,
    tags=["pbf", "scraper", "metadata"],
    default_args={
        "owner": "data_engineer",
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
    }
)
def pbf_scraper():
    
    # Configuration
    SCRAPER_DIR = "/opt/airflow/scraper/pbfcrwal"
    DATA_DIR = "/opt/airflow/data"
    METADATA_ARCHIVE_DIR = f"{DATA_DIR}/metadatas"
    REGION = "nord-pas-de-calais"
    
    @task()
    def run_scrapy_spider():
        """Exécute le spider Scrapy pour extraire les métadonnées PBF."""
        output_file = f"{DATA_DIR}/pbf/metadata_temp.jsonl"
        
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
        
        # Parser le nouveau format: "...contains all OSM data up to 2025-12-22T21:21:03Z..."
        text = data['text']
        
        # Extraire la date au format ISO avec regex
        iso_date_pattern = r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)'
        match = re.search(iso_date_pattern, text)
        
        if not match:
            raise ValueError(f"Could not extract timestamp from text: {text}")
        
        last_modified_str = match.group(1)
        # Convertir ISO format avec Z en datetime
        last_modified = datetime.strptime(last_modified_str, '%Y-%m-%dT%H:%M:%SZ')
        
        metadata = {
            'url': data['url'],
            'last_modified': last_modified.isoformat(),
            'file_name': data['url'].split('/')[-1],
            'region': REGION,
            'metadata_text': text,
            'scraped_at': datetime.now().isoformat()
        }
        
        print(f"Metadata parsed: {metadata}")
        return metadata
    
    
    @task()
    def archive_metadata(metadata: dict):
        """Archive les metadonnees en local (fichier JSON horodaté)."""
        import json
        from pathlib import Path

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        archive_filename = f"metadata_{timestamp}.json"
        archive_path = f"{METADATA_ARCHIVE_DIR}/{archive_filename}"

        os.makedirs(METADATA_ARCHIVE_DIR, exist_ok=True)

        with open(archive_path, 'w') as f:
            json.dump(metadata, f, indent=2)

        print(f"Metadonnees archivees: {archive_path}")

        temp_file = f"{DATA_DIR}/pbf/metadata_temp.jsonl"
        if os.path.exists(temp_file):
            os.remove(temp_file)
            print(f"Fichier temporaire supprime: {temp_file}")

        return {
            'archive_path': archive_path,
            'metadata': metadata
        }

    # Workflow
    metadata_file = run_scrapy_spider()
    metadata = parse_metadata(metadata_file)
    archive_metadata(metadata)



# Instancier le DAG
pbf_scraper()
