import uvicorn
from core.config import settings


if __name__ == "__main__":
    uvicorn.run("app.main:app", host=settings.IP_ADDRESS, port=8000, reload=True)
