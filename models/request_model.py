# file: models/request_model.py
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SQLAlchemyEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
from datetime import datetime

class UploadRequest(Base):
    __tablename__ = 'upload_requests'
    id = Column(Integer, primary_key=True, index=True)
    
    # --- YAHAN BADLAV KIYA GAYA HAI ---
    # 'users.ClientID' ko 'users.id' kar diya gaya hai
    submitted_by_id = Column(Integer, ForeignKey('users.id', ondelete="SET NULL"), nullable=True)
    
    book_id = Column(Integer, ForeignKey('books.id', ondelete="CASCADE"), nullable=False, unique=True)
    status = Column(SQLAlchemyEnum('Pending', 'Approved', 'Rejected', name='request_status_enum'), default='Pending', nullable=False)
    
    # --- YAHAN BADLAV KIYA GAYA HAI ---
    # 'users.ClientID' ko 'users.id' kar diya gaya hai
    reviewed_by_id = Column(Integer, ForeignKey('users.id', ondelete="SET NULL"), nullable=True)
    
    submitted_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    reviewed_at = Column(DateTime, nullable=True)
    remarks = Column(String(500), nullable=True)
    
    submitted_by = relationship("User", foreign_keys=[submitted_by_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_id])
    book = relationship("Book", back_populates="upload_request", uselist=False)
    
    __table_args__ = {'mysql_engine': 'InnoDB'}