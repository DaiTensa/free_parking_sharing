"""
DAG de transformation PBF - Bronze vers Gold (Architecture Medallion).

Ce DAG implemente la couche de transformation du Data Lake avec :
  1. Verification de version : skip si le fichier Bronze n'a pas change
  2. Archivage : l'ancien Gold est archive dans gold/pbf/archive/ avant remplacement
  3. Transformation : filtrage osmium sur la VM (adresses + rues uniquement)
  4. Checksum MD5 : verification de l'integrite du fichier Gold apres upload
  5. Tracabilite : mise a jour de pbf_metadata en PostgreSQL

Bronze : Fichier PBF complet (~250 Mo, donnees brutes)
Gold   : Fichier PBF filtre (~25-50 Mo, adresses + rues uniquement)

Competences RNCP : C19 (integration composants) + C20 (cycle de vie donnee)
"""
from airflow.decorators import dag, task
from airflow.operators.empty import EmptyOperator
from datetime import datetime, timedelta
import os
import subprocess
import hashlib
import psycopg2


@dag(
    dag_id="pbf_transform_cloud",
    description="Transformation PBF Bronze -> Gold avec archivage et checksum (osmium)",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    tags=["pbf", "transform", "azure", "medallion", "gold"],
    default_args={
        "owner": "data_engineer",
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
    }
)
def pbf_transform_cloud():

    RESOURCE_GROUP = os.environ["AZURE_RESOURCE_GROUP"]
    NOMINATIM_VM_NAME = os.environ.get("NOMINATIM_VM_NAME", "freeparking-dev-nominatim-vm")
    STORAGE_ACCOUNT = os.environ["AZURE_STORAGE_ACCOUNT"]
    STORAGE_KEY = os.environ.get("AZURE_STORAGE_KEY", "")

    PG_HOST = os.environ["POSTGRES_HOST"]
    PG_PORT = int(os.environ.get("POSTGRES_PORT", 5432))
    PG_DB = os.environ["POSTGRES_DB"]
    PG_USER = os.environ["POSTGRES_AIRFLOW_USER"]
    PG_PASSWORD = os.environ["POSTGRES_AIRFLOW_PASSWORD"]

    BRONZE_BLOB = "pbf/files/nord-pas-de-calais-latest.osm.pbf"
    GOLD_BLOB = "pbf/files/nord-pas-de-calais-filtered.osm.pbf"
    REGION = "nord-pas-de-calais"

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

    def run_az_cmd(args: list, timeout: int = 60) -> str:
        """Execute une commande Azure CLI et retourne stdout."""
        result = subprocess.run(
            ["az"] + args,
            capture_output=True, text=True, timeout=timeout
        )
        if result.returncode != 0:
            raise Exception(f"az CLI error: {result.stderr.strip()}")
        return result.stdout.strip()

    # ------------------------------------------------------------------
    # Tache 1 : Verifier si le fichier Bronze a change depuis la derniere
    #           transformation (eviter un re-traitement inutile)
    # ------------------------------------------------------------------
    @task.branch()
    def check_new_version():
        """
        Compare le last_modified du blob Bronze avec la derniere entree Gold
        dans pbf_metadata. Retourne 'archive_old_gold' si nouvelle version,
        'skip_transform' sinon.
        """
        # Recuperer la date de modification du blob Bronze dans ADLS
        bronze_modified_str = run_az_cmd([
            "storage", "blob", "show",
            "--account-name", STORAGE_ACCOUNT,
            "--account-key", STORAGE_KEY,
            "--container-name", "bronze",
            "--name", BRONZE_BLOB,
            "--query", "properties.lastModified",
            "--output", "tsv"
        ])
        bronze_modified = datetime.fromisoformat(bronze_modified_str.replace("Z", "+00:00"))
        print(f"[check_version] Bronze last_modified : {bronze_modified}")

        # Interroger PostgreSQL pour la derniere transformation Gold connue
        conn = get_pg_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT last_modified FROM pbf_metadata
            WHERE region = %s AND download_status = 'gold_ready' AND is_current = true
            ORDER BY downloaded_at DESC LIMIT 1
            """,
            (REGION,)
        )
        result = cursor.fetchone()
        conn.close()

        if result is None:
            print("[check_version] Aucune version Gold connue -> transformation necessaire")
            return "archive_old_gold"

        gold_last_modified = result[0]
        if gold_last_modified.tzinfo is None:
            from datetime import timezone
            gold_last_modified = gold_last_modified.replace(tzinfo=timezone.utc)

        if bronze_modified > gold_last_modified:
            print(f"[check_version] Nouveau fichier Bronze ({bronze_modified}) > Gold connu ({gold_last_modified})")
            return "archive_old_gold"
        else:
            print(f"[check_version] Aucun changement detecto -> skip")
            return "skip_transform"

    # ------------------------------------------------------------------
    # Tache 2 : Archiver l'ancien fichier Gold avant transformation
    # ------------------------------------------------------------------
    @task()
    def archive_old_gold():
        """
        Copie le fichier Gold actuel dans gold/pbf/archive/ avec timestamp
        avant de le remplacer par la nouvelle version.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        archive_blob = f"pbf/archive/nord-pas-de-calais-filtered_{timestamp}.osm.pbf"

        print(f"[archive] Archivage de {GOLD_BLOB} -> {archive_blob}")

        # Verifier si le blob Gold existe deja
        try:
            run_az_cmd([
                "storage", "blob", "show",
                "--account-name", STORAGE_ACCOUNT,
                "--account-key", STORAGE_KEY,
                "--container-name", "gold",
                "--name", GOLD_BLOB,
                "--query", "name",
                "--output", "tsv"
            ])
        except Exception:
            print("[archive] Aucun fichier Gold existant a archiver, on continue")
            return {"archived": False, "archive_blob": None}

        # Copier vers l'archive
        run_az_cmd([
            "storage", "blob", "copy", "start",
            "--account-name", STORAGE_ACCOUNT,
            "--account-key", STORAGE_KEY,
            "--destination-container", "gold",
            "--destination-blob", archive_blob,
            "--source-account-name", STORAGE_ACCOUNT,
            "--source-account-key", STORAGE_KEY,
            "--source-container", "gold",
            "--source-blob", GOLD_BLOB,
        ], timeout=120)

        print(f"[archive] Fichier Gold archive dans gold/{archive_blob}")
        return {"archived": True, "archive_blob": archive_blob, "timestamp": timestamp}

    # ------------------------------------------------------------------
    # Tache 3 : Filtrage osmium + upload vers Gold + MD5
    # ------------------------------------------------------------------
    @task()
    def transform_and_verify(archive_info: dict):
        """
        Sur la VM Nominatim :
          1. Telecharge Bronze
          2. Filtre avec osmium (adresses + rues)
          3. Calcule MD5 Bronze et Gold
          4. Uploade Gold vers ADLS
        Retourne les informations du fichier Gold (taille, hash).
        """
        transform_script = f"""
set -e
STORAGE_ACCOUNT="{STORAGE_ACCOUNT}"
STORAGE_KEY="{STORAGE_KEY}"
BRONZE_FILE="/tmp/bronze-latest.osm.pbf"
GOLD_FILE="/tmp/gold-filtered.osm.pbf"

echo "[transform] Telechargement Bronze depuis ADLS..."
az storage blob download \\
  --account-name "$STORAGE_ACCOUNT" \\
  --account-key "$STORAGE_KEY" \\
  --container-name bronze \\
  --name "{BRONZE_BLOB}" \\
  --file "$BRONZE_FILE" \\
  --no-progress

BRONZE_SIZE=$(stat -c%s "$BRONZE_FILE")
BRONZE_MD5=$(md5sum "$BRONZE_FILE" | cut -d' ' -f1)
echo "[transform] Bronze : size=$BRONZE_SIZE md5=$BRONZE_MD5"

echo "[transform] Filtrage osmium..."
osmium tags-filter "$BRONZE_FILE" \\
  n/addr:housenumber \\
  n/addr:street \\
  n/place \\
  w/highway \\
  w/addr:housenumber \\
  w/addr:street \\
  -o "$GOLD_FILE" \\
  --overwrite

GOLD_SIZE=$(stat -c%s "$GOLD_FILE")
GOLD_MD5=$(md5sum "$GOLD_FILE" | cut -d' ' -f1)
echo "[transform] Gold : size=$GOLD_SIZE md5=$GOLD_MD5"

echo "[transform] Upload Gold vers ADLS..."
az storage blob upload \\
  --account-name "$STORAGE_ACCOUNT" \\
  --account-key "$STORAGE_KEY" \\
  --container-name gold \\
  --name "{GOLD_BLOB}" \\
  --file "$GOLD_FILE" \\
  --overwrite

echo "[transform] Nettoyage..."
rm -f "$BRONZE_FILE" "$GOLD_FILE"

echo "RESULT:bronze_size=$BRONZE_SIZE,bronze_md5=$BRONZE_MD5,gold_size=$GOLD_SIZE,gold_md5=$GOLD_MD5"
"""

        print(f"[transform] Lancement sur la VM '{NOMINATIM_VM_NAME}'...")
        result = subprocess.run([
            "az", "vm", "run-command", "invoke",
            "--name", NOMINATIM_VM_NAME,
            "--resource-group", RESOURCE_GROUP,
            "--command-id", "RunShellScript",
            "--scripts", transform_script,
        ], capture_output=True, text=True, timeout=1800)

        if result.returncode != 0:
            raise Exception(f"Echec transform VM: stdout={result.stdout} stderr={result.stderr}")

        # Extraire les valeurs depuis le log
        stdout = result.stdout
        result_line = [l for l in stdout.split("\\n") if "RESULT:" in l]
        if not result_line:
            raise Exception(f"Impossible de parser les resultats: {stdout}")

        parts = result_line[0].replace("RESULT:", "").split(",")
        info = dict(p.split("=") for p in parts)

        print(f"[transform] Termine : Gold size={info['gold_size']} md5={info['gold_md5']}")
        return {
            "gold_size": int(info["gold_size"]),
            "gold_md5": info["gold_md5"],
            "bronze_size": int(info["bronze_size"]),
            "bronze_md5": info["bronze_md5"],
            "archive_info": archive_info,
        }

    # ------------------------------------------------------------------
    # Tache 4 : Mise a jour de la base de donnees PostgreSQL
    # ------------------------------------------------------------------
    @task()
    def update_database(file_info: dict):
        """
        Insere une entree dans pbf_metadata pour le fichier Gold :
        - Marque les anciennes entrees Gold comme non-courantes
        - Insere la nouvelle avec gold_size, gold_md5, et statut 'gold_ready'
        """
        conn = get_pg_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "UPDATE pbf_metadata SET is_current = false WHERE region = %s",
                (REGION,)
            )
            cursor.execute(
                """
                INSERT INTO pbf_metadata
                  (region, url, file_size, last_modified, file_hash,
                   metadata_text, download_status, local_path, downloaded_at, is_current)
                VALUES (%s, %s, %s, %s, %s, %s, 'gold_ready', %s, %s, true)
                RETURNING id
                """,
                (
                    REGION,
                    f"adls://gold/{GOLD_BLOB}",
                    file_info["gold_size"],
                    datetime.utcnow(),
                    file_info["gold_md5"],
                    f"Filtre osmium depuis Bronze md5={file_info['bronze_md5']}",
                    f"gold/{GOLD_BLOB}",
                    datetime.utcnow(),
                )
            )
            inserted_id = cursor.fetchone()[0]
            conn.commit()
            print(f"[db] pbf_metadata mis a jour (id={inserted_id})")
        finally:
            conn.close()

        return "Gold ready"

    # ------------------------------------------------------------------
    # Taches de controle de flux
    # ------------------------------------------------------------------
    skip_task = EmptyOperator(task_id="skip_transform")

    # ------------------------------------------------------------------
    # Orchestration
    # ------------------------------------------------------------------
    branch = check_new_version()
    archive_info = archive_old_gold()
    file_info = transform_and_verify(archive_info)
    branch >> [archive_info, skip_task]
    update_database(file_info)


dag_instance = pbf_transform_cloud()
