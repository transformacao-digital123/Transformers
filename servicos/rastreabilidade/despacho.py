from openpyxl import load_workbook
from sqlalchemy.exc import IntegrityError

from servicos.conversao.data import agora
from models import OrdemProducao, Pallet, Despacho
from extensions import db

def buscar_pallet_no_banco(identificador, numero_pallet):

# Aqui é feito a coleta de todos os identificadores requisitados
    ordens = OrdemProducao.query.filter_by(identificador = identificador).all()

# Se a quantidade de identificadores na lista ordens for zero não retornará nada
    if len(ordens) == 0:
        return None

# Verifica se há mais de 1 ordem com o mesmo identificador, se houver, lança um erro
    if len(ordens) > 1:
        raise ValueError("Identificador associado a mais de 1 ordem de producção")

# Se houver 1 odem na lista, então será feito a busca do pallet com base no id da ordem e no número do pallet
    pallet = Pallet.query.filter_by(ordem_id = ordens[0].id, numero_pallet = int(numero_pallet)).first()

    return pallet

def preencher_despacho(caminho_arquivo, nome_aba, linha,cancelar = False):

    planilha = load_workbook(caminho_arquivo)

    try:

        aba = planilha[nome_aba]
        celula = aba[f"E{linha}"]
        despacho_anterior = celula.value

        if cancelar:
            if despacho_anterior:
                celula.value = None

                planilha.save(caminho_arquivo)

                return {
                    "novo": False,
                    "hora_despacho": "",
                    "cancelar": True,
                    "cancelado": True
                }

# Se não houver despacho_anterior então não entrará nesse if pois o resultado será false (não confundir com o resultado do novo ali que fala false) e dará continuidade na função
# Já se houver um resultado em despacho_anterior ele entrará nesse if por ser True e terminará aqui
        if despacho_anterior:

            return {
                "novo": False,
                "hora_despacho": despacho_anterior,
                "cancelado": False
            }
   
        hora_despacho = agora().strftime("%H:%M:%S")

        celula.value = hora_despacho

        planilha.save(caminho_arquivo)

        return {
            "novo": True,
            "hora_despacho": hora_despacho,
            "cancelado": False}

    finally:
        planilha.close()