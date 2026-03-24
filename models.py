from sqlalchemy import Column, BigInteger, String, Text, DateTime, func
from database import Base

class URL(Base):
    __tablename__ = "urls"

    id           = Column(BigInteger,              primary_key=True, autoincrement=True)
    code         = Column(String(10),              unique=True, nullable=False, index=True)
    original_url = Column(Text,                    nullable=False)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    expires_at   = Column(DateTime(timezone=True), nullable=True)
    click_count  = Column(BigInteger,              default=0)