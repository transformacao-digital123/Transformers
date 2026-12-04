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


def  registrar_ou_cancelar_despacho(identificador, numero_pallet, cancelar = False):

# Localiza o pallet no banco
    pallet = buscar_pallet_no_banco(identificador, numero_pallet)

    if pallet is None:
        return {
            "sucesso": False,
            "motivo": "pallet_nao_encontrado"
        }

# Verifica se o pallet possui pesagem
    if pallet.pesagem is None:
        return {
            "sucesso": False,
            "motivo": "pesagem_nao_encontrada"
        }

# Procura por um despacho ativo pra esse pallet
    despacho = Despacho.query.filter_by(
        pallet_id = pallet.id,
        status = "despachado").first()

# Se precisar cancelar o despacho
    if cancelar:

        if despacho is None:
            return {
                "sucesso": False,
                "motivo": "despacho_nao_encontrado"
            }

        despacho.status = "cancelado"
        despacho.cancelado_em = agora()

        try:
            db.session.commit()

        except Exception:
            db.session.rollback()
            raise

        return {
            "sucesso": True,
            "cancelado": True,
            "pallet_id": pallet.id
        }

# Se já existe um despacho ativo essa condição serve pra não ser criado outro
    if despacho is not None:

        return {
            "sucesso": True,
            "ja_despachado": True,
            "despacho_id": despacho.id,
            "pallet_id": pallet.id,
            "hora_despacho": despacho.data.strftime("%H:%M:%S")
        }

# Caso realmente não tenha nada é criado um novo despacho
    novo_despacho = Despacho(
        pallet_id = pallet.id,
        data = agora(),
        status = "despachado"
    )

    db.session.add(novo_despacho)

    try:
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        return {
            "sucesso": False,
            "motivo": "despacho_duplicado"
        }

    except Exception:
        db.session.rollback()
        raise

    return {
        "sucesso": True,
        "novo":True,
        "despacho_id": novo_despacho.id,
        "pallet_id": pallet.id,
        "hora_despacho": novo_despacho.data.strftime("%H:%M:%S")
    }

def preencher_despacho(caminho_arquivo, nome_aba, linha,cancelar = False, hora_despacho = None):

    planilha = load_workbook(caminho_arquivo)

    try:

        aba = planilha[nome_aba]
        celula = aba[f"E{linha}"]

        if cancelar:
            celula.value = None
            planilha.save(caminho_arquivo)

            return {
                "novo": False,
                "hora_despacho": "",
                "cancelado": True
            }

        if hora_despacho is None:

            raise ValueError("Horário do despacho não informado")

        celula.value = hora_despacho
        planilha.save(caminho_arquivo)

        return {
            "novo": True,
            "hora_despacho": hora_despacho,
            "cancelado": False}

    finally:
        planilha.close()