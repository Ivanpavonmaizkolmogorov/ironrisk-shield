from database.models import SessionLocal, TelemetryRecord, StrategyConfig

def wipe_database():
    db = SessionLocal()
    try:
        t = db.query(TelemetryRecord).delete()
        s = db.query(StrategyConfig).delete()
        db.commit()
        print(f"✅ Purgados {t} telemetría + {s} configs.")
    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    wipe_database()
