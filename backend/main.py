from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import db_backend_name, init_sql_database
from app.routers import rrhh, agents, requests as employee_requests, monitor, legajos, productivity

app = FastAPI(
    title="El Luchador — API de Recursos Humanos & Agentes IA",
    description=(
        "Backend FastAPI para la plataforma web de RRHH de El Luchador (Etapa 1). "
        "Opera localmente sobre sueldos.xlsx con abstracción lista para Microsoft Fabric "
        "y expone endpoints dedicados para la integración de futuros Agentes IA."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(rrhh.router)
app.include_router(agents.router)
app.include_router(employee_requests.router)
app.include_router(monitor.router)
app.include_router(legajos.router)
app.include_router(productivity.router)


@app.on_event("startup")
def startup_db():
    init_sql_database(rrhh.repo.load_employees())


@app.get("/health", tags=["Sistema"])
def health_check():
    return {
        "status": "ok",
        "service": "el-luchador-rrhh-api",
        "data_source": rrhh.repo.source_name,
        "db_backend": db_backend_name(),
        "fabric_ready": True,
        "agents_ready": True,
    }
