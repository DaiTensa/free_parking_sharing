"""
API endpoints for PBF metadata management.
Allows querying current and historical PBF file information.

Les fichiers PBF (Protocolbuffer Binary Format) sont les données cartographiques OpenStreetMap
téléchargés depuis Geofabrik et utilisés par Nominatim pour le géocodage local.
Ces endpoints permettent de suivre l'historique des fichiers téléchargés et leur statut.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from app.database import get_db
from app.models.pbf_metadata import PBFMetadata
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime


# Les schemas Pydantic sont définis ici directement (pas dans schemas/)
# car ce module est suffisamment autonome pour ne pas justifier un fichier dédié
class PBFMetadataResponse(BaseModel):
    id: int
    region: str
    url: str
    file_size: Optional[int]
    last_modified: Optional[datetime]
    file_hash: Optional[str]       # Hash MD5 pour vérifier l'intégrité du fichier téléchargé
    metadata_text: Optional[str]   # Texte brut extrait par Scrapy depuis Geofabrik
    download_status: str           # pending / downloading / completed / failed
    local_path: Optional[str]
    scraped_at: datetime
    downloaded_at: Optional[datetime]
    is_current: bool               # True pour la version active dans Nominatim
    created_at: datetime

    class Config:
        from_attributes = True


class PBFStatsResponse(BaseModel):
    total_versions: int
    current_version: Optional[PBFMetadataResponse]
    regions: List[str]
    total_size_mb: float           # Taille cumulée de toutes les versions en MB


router = APIRouter(prefix="/pbf", tags=["PBF Metadata"])


@router.get("/current", response_model=PBFMetadataResponse)
async def get_current_pbf(
    region: str = Query(default="nord-pas-de-calais", description="Region name"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get information about the currently active PBF file for a region.
    
    Args:
        region: Geographic region (default: nord-pas-de-calais)
        
    Returns:
        PBFMetadataResponse with current file information
    """
    result = await db.execute(
        select(PBFMetadata)
        .where(PBFMetadata.region == region, PBFMetadata.is_current == True)
        .order_by(desc(PBFMetadata.scraped_at))
    )
    current = result.scalar_one_or_none()
    
    if not current:
        raise HTTPException(
            status_code=404, 
            detail=f"No current PBF file found for region: {region}"
        )
    
    return current


@router.get("/history", response_model=List[PBFMetadataResponse])
async def get_pbf_history(
    region: Optional[str] = Query(default=None, description="Filter by region"),
    limit: int = Query(default=10, ge=1, le=100, description="Number of records to return"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get historical PBF file metadata.
    
    Args:
        region: Optional region filter
        limit: Maximum number of records (1-100)
        
    Returns:
        List of PBFMetadataResponse ordered by scrape date (newest first)
    """
    query = select(PBFMetadata).order_by(desc(PBFMetadata.scraped_at)).limit(limit)
    
    if region:
        query = query.where(PBFMetadata.region == region)
    
    result = await db.execute(query)
    history = result.scalars().all()
    
    return history


@router.get("/stats", response_model=PBFStatsResponse)
async def get_pbf_stats(db: AsyncSession = Depends(get_db)):
    """
    Get statistics about PBF files in the database.
    
    Returns:
        PBFStatsResponse with aggregated statistics
    """
    # Nombre total de versions téléchargées (toutes régions confondues)
    count_result = await db.execute(select(func.count(PBFMetadata.id)))
    total = count_result.scalar()

    # Version active = celle que Nominatim utilise en ce moment
    current_result = await db.execute(
        select(PBFMetadata)
        .where(PBFMetadata.is_current == True)
        .order_by(desc(PBFMetadata.scraped_at))
        .limit(1)
    )
    current = current_result.scalar_one_or_none()

    # Liste des régions distinctes (pour l'instant : "nord-pas-de-calais" uniquement)
    regions_result = await db.execute(
        select(PBFMetadata.region).distinct()
    )
    regions = [r[0] for r in regions_result.all()]

    # Taille totale en MB — on ignore les entrées sans taille connue (téléchargements échoués)
    size_result = await db.execute(
        select(func.sum(PBFMetadata.file_size))
        .where(PBFMetadata.file_size.isnot(None))
    )
    total_size_bytes = size_result.scalar() or 0
    total_size_mb = total_size_bytes / (1024 * 1024)
    
    return PBFStatsResponse(
        total_versions=total,
        current_version=current,
        regions=regions,
        total_size_mb=round(total_size_mb, 2)
    )


@router.get("/{pbf_id}", response_model=PBFMetadataResponse)
async def get_pbf_by_id(
    pbf_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get PBF metadata by ID.
    
    Args:
        pbf_id: PBF metadata record ID
        
    Returns:
        PBFMetadataResponse for the specified ID
    """
    result = await db.execute(
        select(PBFMetadata).where(PBFMetadata.id == pbf_id)
    )
    pbf = result.scalar_one_or_none()
    
    if not pbf:
        raise HTTPException(status_code=404, detail=f"PBF metadata not found: {pbf_id}")
    
    return pbf
