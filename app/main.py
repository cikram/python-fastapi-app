from fastapi import FastAPI

from .config import settings

app = FastAPI(title=settings.APP_NAME, debug=settings.DEBUG)


@app.get("/")
def root():
    return {"message": "Bonjour de Ikram - version 2"}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/medicine")
def medicine():
    return {
        "medicines": [
            {"name": "Paracetamol", "dosage": "500 mg"},
            {"name": "Ibuprofen", "dosage": "400 mg"},
            {"name": "Amoxicillin", "dosage": "1 g"},
        ]
    }


# test filtres