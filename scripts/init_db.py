"""
Database initialization script.

Creates all tables, adds profile columns, and optionally adds sample data.
"""
import asyncio
import sys
import random
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.database import init_db, AsyncSessionLocal, engine
from app.models.user import User, UserRole
from app.models.parking import Parking, ParkingStatus
from app.models import Review, Reservation
from app.core.security import get_password_hash
from sqlalchemy import select


# Liste de photos de profil par défaut
DEFAULT_AVATARS = [
    "default_avatar_1.png",
    "default_avatar_2.png",
    "default_avatar_3.png",
    "default_avatar_4.png",
    "default_avatar_5.png",
]

async def assign_default_avatars():
    """Assign default avatars to users without profile pictures."""
    print("\n🖼️  Assigning default avatars...")
    
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(User).where(
                (User.profile_picture == None) | (User.profile_picture == "")
            )
        )
        users_without_avatar = result.scalars().all()
        
        for user in users_without_avatar:
            # Assign a random default avatar
            user.profile_picture = f"assets/default_avatars/{random.choice(DEFAULT_AVATARS)}"
            # Initialize rating stats if not set
            if user.average_rating is None:
                user.average_rating = 0.0
            if user.total_reviews is None:
                user.total_reviews = 0
        
        await db.commit()
        print(f"   ✅ Assigned default avatars to {len(users_without_avatar)} user(s)")


async def create_sample_data():
    """Create sample users and parking spots."""
    async with AsyncSessionLocal() as db:
        # Check if data already exists
        result = await db.execute(select(User))
        existing_users = result.scalars().all()
        
        if len(existing_users) > 0:
            print("   ⏭️  Sample data already exists, skipping...")
            return
        
        # Create admin user
        admin = User(
            email="admin@parking.com",
            hashed_password=get_password_hash("Admin123!"),
            full_name="Admin User",
            role=UserRole.ADMIN,
            is_active=True
        )
        db.add(admin)
        
        # Create regular user
        user = User(
            email="user@parking.com",
            hashed_password=get_password_hash("User123!"),
            full_name="Regular User",
            role=UserRole.USER,
            is_active=True
        )
        db.add(user)
        
        await db.commit()
        await db.refresh(admin)
        await db.refresh(user)
        
        # Create sample parking spots (Paris area)
        parkings = [
            Parking(
                latitude=48.8566,
                longitude=2.3522,
                address="Place de la Concorde",
                city="Paris",
                postal_code="75008",
                status=ParkingStatus.AVAILABLE,
                description="Place gratuite près de la Concorde",
                created_by_user_id=user.id
            ),
            Parking(
                latitude=48.8606,
                longitude=2.3376,
                address="Rue de Rivoli",
                city="Paris",
                postal_code="75001",
                status=ParkingStatus.AVAILABLE,
                description="Parking gratuit Louvre",
                created_by_user_id=user.id
            ),
            Parking(
                latitude=48.8529,
                longitude=2.3499,
                address="Boulevard Saint-Germain",
                city="Paris",
                postal_code="75005",
                status=ParkingStatus.OCCUPIED,
                description="Place occupée temporairement",
                created_by_user_id=admin.id
            ),
        ]
        
        for parking in parkings:
            db.add(parking)
        
        await db.commit()
        
        print("   ✅ Sample data created successfully!")
        print(f"      Admin: admin@parking.com / Admin123!")
        print(f"      User: user@parking.com / User123!")
        print(f"      Created {len(parkings)} parking spots")


async def main():
    """Main initialization function."""
    print("🚀 Initializing database...")
    print("=" * 60)
    
    # Step 1: Create all tables
    print("\n📊 Creating database tables...")
    await init_db()
    print("   ✅ Database tables created")
    

    
    # Step 3: Create sample data
    print("\n📝 Creating sample data...")
    await create_sample_data()
    
    # Step 4: Assign default avatars
    await assign_default_avatars()
    
    print("\n" + "=" * 60)
    print("✨ Database initialization complete!")
    print("\n📋 Summary:")
    print("   • All tables created")
    print("   • Profile columns added")
    print("   • Sample data created")
    print("   • Default avatars assigned")
    print("\n🚀 You can now start using the application!")


if __name__ == "__main__":
    asyncio.run(main())
