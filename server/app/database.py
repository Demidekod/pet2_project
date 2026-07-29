from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from sqlalchemy.pool import StaticPool
from datetime import datetime
import os

DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./data/pet_monitor.db')

if DATABASE_URL.startswith('sqlite'):
    engine = create_engine(
        DATABASE_URL,
        connect_args={'check_same_thread': False},
        poolclass=StaticPool
    )
else:
    engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Alarm(Base):
    __tablename__ = 'alarms'

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), index=True)
    event = Column(String(32))
    sound_level = Column(Float)
    threshold = Column(Float)
    timestamp = Column(Integer, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(16), default='pending')
    photo_count = Column(Integer, default=0)

    photos = relationship("Photo", back_populates="alarm")


class Photo(Base):
    __tablename__ = 'photos'

    id = Column(Integer, primary_key=True, index=True)
    alarm_id = Column(Integer, ForeignKey('alarms.id'), index=True)
    filename = Column(String(256))
    path = Column(String(512))
    timestamp = Column(Integer)
    size = Column(Integer)

    alarm = relationship("Alarm", back_populates="photos")


class Device(Base):
    __tablename__ = 'devices'

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(64), unique=True, index=True)
    token_hash = Column(String(128))
    name = Column(String(64))
    created_at = Column(DateTime, default=datetime.utcnow)
    last_seen = Column(DateTime)
    is_active = Column(Integer, default=1)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_alarm(db, device_id, event, sound_level, threshold, timestamp):
    alarm = Alarm(
        device_id=device_id,
        event=event,
        sound_level=sound_level,
        threshold=threshold,
        timestamp=timestamp
    )
    db.add(alarm)
    db.commit()
    db.refresh(alarm)
    return alarm


def get_alarm(db, alarm_id):
    return db.query(Alarm).filter(Alarm.id == alarm_id).first()


def get_alarms(db, limit=50, offset=0):
    return db.query(Alarm).order_by(Alarm.timestamp.desc()).limit(limit).offset(offset).all()


def update_alarm_status(db, alarm_id, status):
    alarm = db.query(Alarm).filter(Alarm.id == alarm_id).first()
    if alarm:
        alarm.status = status
        db.commit()
        return alarm
    return None


def add_photo(db, alarm_id, filename, path, size):
    photo = Photo(
        alarm_id=alarm_id,
        filename=filename,
        path=path,
        timestamp=int(datetime.utcnow().timestamp()),
        size=size
    )
    db.add(photo)

    alarm = db.query(Alarm).filter(Alarm.id == alarm_id).first()
    if alarm:
        alarm.photo_count += 1
        if alarm.photo_count >= 3:
            alarm.status = 'completed'

    db.commit()
    db.refresh(photo)
    return photo


def get_photos(db, alarm_id):
    return db.query(Photo).filter(Photo.alarm_id == alarm_id).all()


def get_device(db, device_id):
    return db.query(Device).filter(Device.device_id == device_id).first()


def update_device_seen(db, device_id):
    device = get_device(db, device_id)
    if device:
        device.last_seen = datetime.utcnow()
        db.commit()