"""
DAG de test pour vérifier la connexion à la base de données PostgreSQL.
"""
from airflow.decorators import dag, task
from datetime import datetime, timedelta
import psycopg2
import os


@dag(
    dag_id="parking_db_connection_test",
    description="Test de connexion à PostgreSQL",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    tags=["test", "database"],
    default_args={
        "owner": "airflow",
        "retries": 1,
        "retry_delay": timedelta(minutes=1),
    }
)
def test_db_connection():
    
    @task()
    def postgres_connection_parking_test():
        """Test la connexion à PostgreSQL."""
        
        # Configuration PostgreSQL
        PG_HOST = os.getenv("POSTGRES_HOST") #, "parking-postgres"
        PG_PORT = int(os.getenv("POSTGRES_PORT")) #, "5432")
        PG_DB = os.getenv("POSTGRES_DB") #, "parking"
        PG_USER = os.getenv("POSTGRES_AIRFLOW_USER") #, "airflow_user"
        PG_PASSWORD = os.getenv("POSTGRES_AIRFLOW_PASSWORD") #, "airflow_secure_2024"
        
        print(f"Tentative de connexion à PostgreSQL:")
        print(f"  Host: {PG_HOST}")
        print(f"  Port: {PG_PORT}")
        print(f"  Database: {PG_DB}")
        print(f"  User: {PG_USER}")
        
        try:
            # Connexion
            conn = psycopg2.connect(
                host=PG_HOST,
                port=PG_PORT,
                database=PG_DB,
                user=PG_USER,
                password=PG_PASSWORD
            )
            cursor = conn.cursor()
            
            # Test simple
            cursor.execute("SELECT version();")
            version = cursor.fetchone()[0]
            print(f"Connexion réussie!")
            print(f"Version PostgreSQL: {version}")
            
            # Lister les tables
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name;
            """)
            tables = cursor.fetchall()
            print(f"\nTables disponibles ({len(tables)}):")
            for table in tables:
                print(f"  - {table[0]}")
            
            # Compter les enregistrements
            cursor.execute("""
                SELECT 
                    (SELECT COUNT(*) FROM users) as users,
                    (SELECT COUNT(*) FROM parkings) as parkings,
                    (SELECT COUNT(*) FROM pbf_metadata) as pbf_files;
            """)
            counts = cursor.fetchone()
            print(f"\nNombre d'enregistrements:")
            print(f"  Users: {counts[0]}")
            print(f"  Parkings: {counts[1]}")
            print(f"  PBF Metadata: {counts[2]}")
            
            cursor.close()
            conn.close()
            
            return {
                "status": "success",
                "tables": len(tables),
                "users": counts[0],
                "parkings": counts[1],
                "pbf_files": counts[2]
            }
            
        except Exception as e:
            print(f"Erreur de connexion: {str(e)}")
            raise
    
    # Exécuter le test
    postgres_connection_parking_test()


# Instancier le DAG
test_db_connection()
