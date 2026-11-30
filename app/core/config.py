from typing import List
from pydantic import ConfigDict, model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "SeuServiço"
    APP_ENV: str = "development"
    SECRET_KEY: str = "dev-only-change-this-secret"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    DATABASE_URL: str = "postgresql://seuservico:password@localhost:5432/seuservico"
    REDIS_URL: str = "redis://localhost:6379/0"

    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE: int = 5 * 1024 * 1024
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    PASSWORD_RESET_URL: str = "http://localhost:3000/reset-password"

    @model_validator(mode="after")
    def validate_production_configuration(self):
        if self.APP_ENV.lower() in {"production", "prod"}:
            if len(self.SECRET_KEY) < 32 or self.SECRET_KEY.startswith("dev-only"):
                raise ValueError("Configure SECRET_KEY forte e exclusiva para produção.")
            if not all([self.SMTP_HOST, self.SMTP_USER, self.SMTP_PASSWORD, self.SMTP_FROM]):
                raise ValueError("SMTP_HOST, SMTP_USER, SMTP_PASSWORD e SMTP_FROM são obrigatórios em produção.")
            if "localhost" in self.PASSWORD_RESET_URL:
                raise ValueError("PASSWORD_RESET_URL deve apontar para o frontend público em produção.")
            if "localhost" in self.DATABASE_URL or "localhost" in self.REDIS_URL:
                raise ValueError("DATABASE_URL e REDIS_URL devem apontar para serviços de produção.")
        return self

    @property
    def origins(self) -> List[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]


settings = Settings()

CATEGORIES: dict[str, list[str]] = {
    "Manutenção & Reparos": ["Eletricista", "Encanador", "Pedreiro", "Pintor", "Marceneiro", "Serralheiro", "Técnico de ar-condicionado", "Técnico de geladeira", "Técnico de máquina de lavar", "Chaveiro"],
    "Tecnologia": ["Técnico de celular", "Técnico de computador", "Montador de PC", "Instalador de internet", "Designer gráfico", "Desenvolvedor web"],
    "Casa & Limpeza": ["Diarista", "Passadeira", "Faxineiro pós-obra", "Jardineiro", "Dedetização"],
    "Educação & Aulas": ["Professor de inglês", "Professor de matemática", "Reforço escolar", "Aulas de violão", "Aulas de informática"],
    "Beleza & Estética": ["Barbeiro", "Cabeleireiro", "Manicure", "Maquiador", "Designer de sobrancelha"],
    "Automotivo": ["Mecânico", "Lava jato", "Martelinho de ouro", "Auto elétrica", "Guincho"],
    "Eventos & Criativos": ["Fotógrafo", "Videomaker", "DJ", "Decorador", "Cerimonialista"],
    "Saúde & Bem-Estar": ["Personal trainer", "Massagista", "Nutricionista"],
}
