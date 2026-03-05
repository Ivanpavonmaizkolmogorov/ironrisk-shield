from sqlalchemy import Column, Integer, String, Float, DateTime, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
import datetime
import os

Base = declarative_base()

class TelemetryRecord(Base):
    __tablename__ = 'telemetry_history'

    id = Column(Integer, primary_key=True, autoincrement=True)
    magic_number = Column(String, index=True)
    system_name = Column(String)
    symbol = Column(String)
    
    # Financials
    balance = Column(Float)
    equity = Column(Float)
    
    # Drawdown Metrics (datos crudos del EA)
    drawdown_money = Column(Float)
    
    # Stagnation Metrics (datos crudos del EA)
    stagnation_days = Column(Integer)
    
    # Meta
    message = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, index=True)


class StrategyConfig(Base):
    """Configuración personalizada por Estrategia. Editable desde Telegram."""
    __tablename__ = 'strategy_config'

    magic_number     = Column(String, primary_key=True)    # "1001", "-1", "0"
    friendly_name    = Column(String, default="")           # Nombre personalizado
    max_drawdown     = Column(Float, default=2000.0)        # Límite DD en dinero
    dd_multiplier    = Column(Float, default=1.0)           # Multiplicador DD
    stagnation_limit = Column(Integer, default=45)          # Días máximos stagnation
    stag_multiplier  = Column(Float, default=1.0)           # Multiplicador Stagnation


# Database Setup
DB_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "ironrisk.db")

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
