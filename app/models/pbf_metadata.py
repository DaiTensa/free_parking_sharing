"""
SQLAlchemy model for PBF (Protocolbuffer Binary Format) metadata.
Tracks OpenStreetMap PBF files downloaded from Geofabrik.
"""
from sqlalchemy import Column, Integer, String, BigInteger, DateTime, Boolean, Text
from sqlalchemy.sql import func
from app.database import Base


class PBFMetadata(Base):
    """
    Model for storing metadata about PBF files.
    
    Attributes:
        id: Primary key
        region: Geographic region (e.g., 'nord-pas-de-calais')
        url: Download URL of the PBF file
        file_size: Size of the file in bytes
        last_modified: Last modification date from the source
        file_hash: MD5 or SHA256 hash of the downloaded file
        metadata_text: Additional metadata text from scraper
        download_status: Status of download (pending, downloading, completed, failed)
        local_path: Local filesystem path where file is stored
        scraped_at: Timestamp when metadata was scraped
        downloaded_at: Timestamp when file was downloaded
        is_current: Whether this is the currently active version
        created_at: Record creation timestamp
        updated_at: Record last update timestamp
    """
    __tablename__ = "pbf_metadata"
    
    id = Column(Integer, primary_key=True, index=True)
    region = Column(String(255), nullable=False, index=True)
    url = Column(Text, nullable=False)
    file_size = Column(BigInteger)
    last_modified = Column(DateTime)
    file_hash = Column(String(64))
    metadata_text = Column(Text)
    download_status = Column(String(50), default='pending')
    local_path = Column(Text)
    scraped_at = Column(DateTime, server_default=func.now())
    downloaded_at = Column(DateTime)
    is_current = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<PBFMetadata(region={self.region}, url={self.url}, is_current={self.is_current})>"
