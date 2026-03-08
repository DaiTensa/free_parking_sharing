import os
import yaml
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.models import Variable

default_args = {
    'owner': 'data_engineer',
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

with DAG(
    'openmetadata_ingestion',
    default_args=default_args,
    description='Declenche l\'ingestion OpenMetadata de PostgreSQL dans un environnement virtuel isole (evite les conflits Celery)',
    schedule_interval='@daily',
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=['gouvernance', 'openmetadata']
) as dag:

    # L'utilisation de BashOperator permet de creer un environnement virtuel ephere (venv)
    # exclusivement dedie a openmetadata-ingestion.
    # On injecte le token JWT via une variable d'environnement pour que la preparation
    # du fichier YAML et l'ingestion se fassent de maniere atomique sur le meme worker.
    run_postgres_ingestion_task = BashOperator(
        task_id='run_postgres_ingestion_isolated',
        env={
            'OM_JWT_TOKEN': Variable.get("openmetadata_jwt_token", default_var="DUMMY_TOKEN"),
            'DAG_DIR': os.path.dirname(os.path.abspath(__file__))
        },
        bash_command="""
        set -e
        
        echo "Preparation du fichier YAML d'ingestion Postgres..."
        /usr/local/bin/python3 -c "
import yaml, os
yaml_in = os.path.join(os.environ['DAG_DIR'], 'openmetadata_postgres.yaml')
with open(yaml_in, 'r') as f:
    config = yaml.safe_load(f)
config['workflowConfig']['openMetadataServerConfig']['securityConfig']['jwtToken'] = os.environ['OM_JWT_TOKEN']
with open('/tmp/openmetadata_postgres_auth.yaml', 'w') as f:
    yaml.dump(config, f)
"
        
        echo "Creation d'un environnement virtuel temporaire pour l'ingestion /tmp/om_venv_pg ..."
        /usr/local/bin/python3 -m venv /tmp/om_venv_pg
        
        echo "Mise a jour de pip, setuptools et wheel dans le VENV..."
        /tmp/om_venv_pg/bin/pip install --upgrade pip "setuptools<70.0.0" wheel
        
        echo "Installation publique d'openmetadata-ingestion dans ce VENV..."
        /tmp/om_venv_pg/bin/pip install "openmetadata-ingestion[postgres]==1.5.5"
        
        echo "Lancement de l'ingestion vers le catalogue OpenMetadata..."
        /tmp/om_venv_pg/bin/metadata ingest -c /tmp/openmetadata_postgres_auth.yaml
        
        echo "Nettoyage de l'environnement..."
        rm -rf /tmp/om_venv_pg /tmp/openmetadata_postgres_auth.yaml
        echo "Ingestion Postgres terminee avec succes !"
        """
    )



