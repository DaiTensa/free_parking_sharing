"""
Script de migration de SQLite vers PostgreSQL.
Migre toutes les données de parking.db vers la nouvelle base PostgreSQL.
"""
import asyncio
import sqlite3
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.models.user import User
from app.models.parking import Parking
from app.models.reservation import Reservation
from app.models.review import Review
from app.models.pbf_metadata import PBFMetadata
from datetime import datetime


# Configuration
SQLITE_DB = "parking.db"
POSTGRES_URL = "postgresql+asyncpg://parking_user:parking_secure_2024@localhost:5436/parking"


async def migrate_data():
    """Migre les données de SQLite vers PostgreSQL."""
    
    print("🚀 Démarrage de la migration SQLite → PostgreSQL...")
    print(f"   Source: {SQLITE_DB}")
    print(f"   Destination: PostgreSQL (port 5436)\n")
    
    # Connexion SQLite
    sqlite_conn = sqlite3.connect(SQLITE_DB)
    sqlite_conn.row_factory = sqlite3.Row
    
    # Connexion PostgreSQL
    pg_engine = create_async_engine(POSTGRES_URL, echo=False)
    AsyncSessionLocal = async_sessionmaker(pg_engine, class_=AsyncSession, expire_on_commit=False)
    
    async with AsyncSessionLocal() as session:
        
        # 1. Migrer les utilisateurs
        print("📤 Migration des utilisateurs...")
        cursor = sqlite_conn.execute("SELECT * FROM users")
        users_data = cursor.fetchall()
        
        for row in users_data:
            user = User(
                id=row['id'],
                email=row['email'],
                hashed_password=row['hashed_password'],
                full_name=row['full_name'],
                phone=row['phone'] if 'phone' in row.keys() else None,
                bio=row['bio'] if 'bio' in row.keys() else None,
                profile_picture=row['profile_picture'] if 'profile_picture' in row.keys() else None,
                average_rating=row['average_rating'] if 'average_rating' in row.keys() else 0.0,
                total_reviews=row['total_reviews'] if 'total_reviews' in row.keys() else 0,
                role=row['role'] if 'role' in row.keys() else 'user',
                is_active=bool(row['is_active']),
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else None
            )
            session.add(user)
        
        await session.commit()
        print(f"   ✅ {len(users_data)} utilisateurs migrés")
        
        
        # 2. Migrer les parkings
        print("📤 Migration des parkings...")
        cursor = sqlite_conn.execute("SELECT * FROM parkings")
        parkings_data = cursor.fetchall()
        
        for row in parkings_data:
            parking = Parking(
                id=row['id'],
                latitude=row['latitude'],
                longitude=row['longitude'],
                address=row['address'],
                city=row['city'] if 'city' in row.keys() else None,
                postal_code=row['postal_code'] if 'postal_code' in row.keys() else None,
                status=row['status'],
                description=row['description'],
                created_by_user_id=row['created_by_user_id'],
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else None
            )
            session.add(parking)
        
        await session.commit()
        print(f"   ✅ {len(parkings_data)} parkings migrés")
        
        
        # 3. Migrer les réservations
        print("📤 Migration des réservations...")
        cursor = sqlite_conn.execute("SELECT * FROM reservations")
        reservations_data = cursor.fetchall()
        
        for row in reservations_data:
            reservation = Reservation(
                id=row['id'],
                user_id=row['user_id'],
                parking_id=row['parking_id'],
                start_time=datetime.fromisoformat(row['start_time']) if row['start_time'] else datetime.now(),
                end_time=datetime.fromisoformat(row['end_time']) if row['end_time'] else datetime.now(),
                status=row['status'],
                notes=row['notes'] if 'notes' in row.keys() else None,
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                cancelled_at=datetime.fromisoformat(row['cancelled_at']) if row.get('cancelled_at') else None
            )
            session.add(reservation)
        
        await session.commit()
        print(f"   ✅ {len(reservations_data)} réservations migrées")
        
        
        # 4. Migrer les avis
        print("📤 Migration des avis...")
        cursor = sqlite_conn.execute("SELECT * FROM reviews")
        reviews_data = cursor.fetchall()
        
        for row in reviews_data:
            review = Review(
                id=row['id'],
                reviewer_id=row['reviewer_id'] if 'reviewer_id' in row.keys() else row['user_id'],
                reviewed_user_id=row['reviewed_user_id'] if 'reviewed_user_id' in row.keys() else row['user_id'],
                parking_id=row['parking_id'],
                rating=row['rating'],
                comment=row['comment'],
                created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else datetime.now(),
                updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else None
            )
            session.add(review)
        
        await session.commit()
        print(f"   ✅ {len(reviews_data)} avis migrés")
        
        
        # 5. pbf_metadata (probablement vide)
        cursor = sqlite_conn.execute("SELECT COUNT(*) FROM pbf_metadata")
        pbf_count = cursor.fetchone()[0]
        if pbf_count > 0:
            print(f"📤 Migration de {pbf_count} métadonnées PBF...")
            cursor = sqlite_conn.execute("SELECT * FROM pbf_metadata")
            pbf_data = cursor.fetchall()
            
            for row in pbf_data:
                pbf = PBFMetadata(
                    id=row['id'],
                    region=row['region'],
                    url=row['url'],
                    file_size=row['file_size'],
                    last_modified=datetime.fromisoformat(row['last_modified']) if row.get('last_modified') else None,
                    file_hash=row['file_hash'],
                    metadata_text=row['metadata_text'],
                    download_status=row['download_status'],
                    local_path=row['local_path'],
                    scraped_at=datetime.fromisoformat(row['scraped_at']) if row.get('scraped_at') else datetime.now(),
                    downloaded_at=datetime.fromisoformat(row['downloaded_at']) if row.get('downloaded_at') else None,
                    is_current=bool(row['is_current']),
                    created_at=datetime.fromisoformat(row['created_at']) if row.get('created_at') else datetime.now(),
                    updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else None
                )
                session.add(pbf)
            
            await session.commit()
            print(f"   ✅ {len(pbf_data)} métadonnées PBF migrées")
        else:
            print("ℹ️  pbf_metadata est vide, skip")
    
    sqlite_conn.close()
    await pg_engine.dispose()
    
    print("\n" + "="*60)
    print("✨ Migration terminée avec succès!")
    print("="*60)
    print("\n📊 Résumé:")
    print(f"   • {len(users_data)} utilisateurs")
    print(f"   • {len(parkings_data)} parkings")
    print(f"   • {len(reservations_data)} réservations")
    print(f"   • {len(reviews_data)} avis")
    print(f"   • {pbf_count} métadonnées PBF")
    print("\n🎯 Prochaines étapes:")
    print("   1. Tester l'API avec PostgreSQL")
    print("   2. Mettre à jour le DAG Airflow")
    print("   3. Archiver parking.db")


if __name__ == "__main__":
    asyncio.run(migrate_data())
