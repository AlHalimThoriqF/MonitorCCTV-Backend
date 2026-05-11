from apscheduler.schedulers.background import BackgroundScheduler
from extensions import get_db_context
from services.monitoring_log_service import cleanup_logs

def start_scheduler():
    scheduler = BackgroundScheduler()
    
    # Task 1: Cleanup Detection Logs every 24 hours
    @scheduler.scheduled_job('interval', hours=24)
    def daily_cleanup():
        print("[SCHEDULER] Starting daily detection log cleanup...")
        try:
            with get_db_context() as db:
                count = cleanup_logs(db, days=30)
                print(f"[SCHEDULER] Cleanup finished. Deleted {count} old logs.")
        except Exception as e:
            print(f"[SCHEDULER] Cleanup failed: {e}")

    scheduler.start()
    print("[SCHEDULER] Background scheduler started.")
    return scheduler
