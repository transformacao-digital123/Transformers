import secrets
import os
import json

from servicos.entradas.armazenamento import caminho_arquivo

def gerar_identificador():

# token_hex(4): Pede para o sistema gerar 4 bytes, cada byte representa um caracter, de dados aleatórios e transformá-los em uma string no formato hexadecimal (que usa números de 0 a 9 e letras de A a F).
    return "LUARI - " + secrets.token_hex(4).upper()

def salvar_rastreabilidade(rastreabilidade):

        caminho = caminho_arquivo("rastreabilidade.json")

        with open( caminho, "w", encoding= "utf-8") as arquivo:
                json.dump(rastreabilidade,arquivo,ensure_ascii=False,indent=4)

def carregar_rastreabilidade():

    caminho = caminho_arquivo("rastreabilidade.json")

    print("BUSCANDO RASTREABILIDADE EM:", os.path.abspath(caminho))
    print("ARQUIVO EXISTE?", os.path.exists(caminho))

    if not os.path.exists(caminho):
        return {}

    with open(caminho, "r", encoding="utf-8") as arquivo:
        return json.load(arquivo)