-- Script d'initialisation PostgreSQL pour créer l'utilisateur Airflow
-- Ce script s'exécute automatiquement au démarrage du conteneur

-- Créer l'utilisateur airflow_user s'il n'existe pas déjà
DO
$$
BEGIN
   IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'airflow_user') THEN
      CREATE USER airflow_user WITH PASSWORD 'airflow_secure_2024';
      RAISE NOTICE 'Utilisateur airflow_user créé';
   ELSE
      RAISE NOTICE 'Utilisateur airflow_user existe déjà';
   END IF;
END
$$;

-- Accorder les privilèges nécessaires sur la base de données parking
GRANT CONNECT ON DATABASE parking TO airflow_user;

-- Se connecter à la base parking et accorder les privilèges sur les tables
\c parking

-- Accorder les privilèges sur le schéma public
GRANT USAGE ON SCHEMA public TO airflow_user;

-- Accorder les privilèges SELECT, INSERT, UPDATE sur toutes les tables existantes
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO airflow_user;

-- Accorder les privilèges SELECT, UPDATE sur toutes les séquences (pour les auto-increment)
GRANT SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO airflow_user;

-- S'assurer que les futurs objets auront aussi ces privilèges
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE ON TABLES TO airflow_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, UPDATE ON SEQUENCES TO airflow_user;

-- Afficher un message de confirmation
SELECT 'Privilèges accordés à airflow_user sur la base parking' AS status;
