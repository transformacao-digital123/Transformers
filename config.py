import os
from dotenv import load_dotenv

load_dotenv()

# O Config resúne as configurações da aplicação
class Config:

# Evita um mecanismo de monitoramento desnecessário
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    ambiente_banco = os.getenv("AMBIENTE_BANCO", "local").lower()

    bancos = {
        "local": os.getenv("DATABASE_URL"),
        "teste": os.getenv("DATABASE_URL_TESTING"),
        "main": os.getenv("DATABASE_URL_MAIN")
    }

# Procura a conexão no ambiente, se não encontrar utiliza a conexão local
    SQLALCHEMY_DATABASE_URI = bancos.getenv(ambiente_banco)

    if ambiente_banco not in bancos:
        raise RuntimeError(f"Ambiente de banco inválido: {ambiente_banco}")

    if not SQLALCHEMY_DATABASE_URI:
        raise RuntimeError(f"URL do ambiente não configurada para o ambiente {ambiente_banco}")