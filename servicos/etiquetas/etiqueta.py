from openpyxl import load_workbook
from openpyxl.styles import Font,Alignment
from openpyxl.drawing.image import Image
import os

from servicos.etiquetas.qrcode import gerar_qrcode
from servicos.entradas.armazenamento import pasta_arquivos

FONTE_PADRAO = Font(name="Arial", size=11)

ALINHAMENTO_PADRAO = Alignment(horizontal="center",vertical="center",wrap_text=True)

def preencher_etiqueta(ordem,rastreabilidade,numero_etiquetas,total_etiquetas):

        identificador = ordem["identificador"]

        identificador_ordem = ordem.get("pedido") or ordem.get("odp")

        dados_identificador = {
                "odp": ordem["odp"],
                "pedido": ordem["pedido"],
                "cliente": ordem["cliente"],
                "operador": ordem["operador"],
                "maquina": ordem["maquina"],
                "turno": ordem["turno"],
                "data": ordem["data"].strftime("%d%m%Y")
        }

# Essa linha faz a separação dos dados, ela separa cada dados_identificador, pra seu respectivo identificador, ou seja, a chave do dicionário é o identificador e o valor é outro dicionário que são os dados que ele representa
        rastreabilidade[identificador] = dados_identificador

# Carrega a planilha que queremos
        planilha = load_workbook("modelos/Modelo_Etiqueta_Luari.xlsx")

# Abre na 1º aba do arquivo
        aba = planilha.active

# Aqui serve pra alterar o nome da chave da etiqueta dependendo se for pedido ou OdP
        if ordem.get("pedido"):
                aba["B6"] = "Pedido:"
        else:
                aba["B6"] = "OdP:"

        aba["C6"] = identificador_ordem
        aba["C6"].font = FONTE_PADRAO
        aba["C6"].alignment = ALINHAMENTO_PADRAO

        aba["C7"] = ordem["operador"]
        aba["C7"].font = FONTE_PADRAO
        aba["C7"].alignment = ALINHAMENTO_PADRAO

        aba["C8"] = ordem["maquina"]
        aba["C8"].font = FONTE_PADRAO
        aba["C8"].alignment = ALINHAMENTO_PADRAO

        aba["C9"] = ordem["data"]
        aba["C9"].number_format = "dd/mm/yy"
        aba["C9"].font = FONTE_PADRAO
        aba["C9"].alignment = ALINHAMENTO_PADRAO
        
        aba["C10"] = ordem["cliente"]
        aba["C10"].font = FONTE_PADRAO
        aba["C10"].alignment = ALINHAMENTO_PADRAO

# Aqui ele pega e transforma o texto em uma linguagem que o programa do QR code consiga ler,no caso formato de texto, esse comando ensure_ascii= False serve para caso seja escrito uma palavra com ~ ou ç o programa faça o texto ficar normal e não um conjunto de letras estranhas
        texto_qr = identificador

# Usa a função Gerar_qrcode para gerar o caminho da imagem PNG do QRcode. A odp aí é apenas pq a função gerar-qrcode exige esses 2 parâmetros
        caminho_qr = gerar_qrcode(texto_qr,identificador_ordem,ordem["operador"])

# Cria um objeto que pode ser inserido na planilha
        qr = Image(caminho_qr)

# Define os tamanhos 406x240(valores do espaço onde o QR code está inserido)
        qr.height = 405
        qr.width = 405

# Adiciona a imagem começando na célula especificada
        aba.add_image(qr,"B12")

        identificador_limpo = identificador_ordem.strip().replace("/","-")

        operario = ordem["operador"].strip()

# Camiho da saída do nvo arquivo das etiqueta
        if total_etiquetas > 1:
                caminho = f"Etiqueta_{identificador_limpo}_{operario}_Nº{numero_etiquetas}.xlsx"
        else:
                caminho = f"Etiqueta_{identificador_limpo}_{operario}.xlsx"

        caminho_saida = os.path.join(pasta_arquivos(), caminho)

        planilha.save(caminho_saida)

        return caminho_saida, caminho_qr