import os
from dotenv import load_dotenv

load_dotenv()

# O Config resúne as configurações da aplicação
class Config:

# Evita um mecanismo de monitoramento desnecessário
    SQLALCHEMY_TRACK_MODIFICATIONS = False

# Procura a conexão no ambiente, se não encontrar utiliza a conexão local
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")

    if not SQLALCHEMY_DATABASE_URI:
        raise RuntimeError("DATABASE_URL não configurada.")