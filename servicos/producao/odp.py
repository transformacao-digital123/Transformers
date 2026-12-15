from openpyxl import load_workbook
from openpyxl.styles import Font, Alignment
from openpyxl.drawing.image import Image
import os
import tempfile
from datetime import datetime

from servicos.entradas.armazenamento import caminho_arquivo

ALINHAMENTO_PADRAO = Alignment(horizontal="center", vertical="center",wrap_text=True)

FONTE_PADRAO = Font(name="Arial", size=11)

def preencher_odps(ordens, caminho_saida_personalizado = None   ):

    if not ordens:
        raise ValueError("Não existem ordens pra gerar o arquivo")

    primeira_ordem = ordens[0]  

    planilha = load_workbook("modelos/OdP's de cada odp.xlsx")

# Assim fica especificado pro programa sempre usar de parâmetro a aba com o nome "Modelo"
    aba_modelo = planilha["Modelo"]

    data = primeira_ordem["data"].strftime("%d-%m-%Y")
    nome_aba = f"{data}_{primeira_ordem['turno']}"

    if nome_aba in planilha.sheetnames:
        aba = planilha[nome_aba]
    else:
        aba = planilha.copy_worksheet(aba_modelo)
        aba.title = nome_aba

    logo = Image("imagens/luari_logo_empresa.png")
    logo.width = 150
    logo.height = 60
    aba.add_image(logo, "B2")

# congela o painel a partir ca célula A6
    aba.freeze_panes = "A6"

# Cabeçalho

    aba["D3"] = primeira_ordem["data"]
    aba["D3"].number_format = "dd/mm/yyyy"

    aba["F3"] = primeira_ordem["turno"]

    aba["H3"] = ""

    aba["J3"] = ""

    for celula in ("D3","F3","H3","J3"):
        aba[celula].font = FONTE_PADRAO
        aba[celula].alignment = ALINHAMENTO_PADRAO

    linha = 6
    odp_anterior = None

    for ordem in ordens:

        if odp_anterior is not None and ordem["odp"] != odp_anterior:
            linha += 1

        aba[f"C{linha}"] = ordem.get("numero_pedido", ordem.get("pedido", ""))
        aba[f"D{linha}"] = ordem["odp"]

# Dados de pesagem
        pesagem = ordem.get("pesagem") or {}

# Despacho ativo
        despacho_ativo = next((despacho for despacho in ordem.get("despachos", [])
                              if despacho.get("cancelado_em") is None), None)

# Despachamento
        aba[f"E{linha}"] = (datetime.fromisoformat(despacho_ativo["data"]).strftime("%H:%M:%S") if despacho_ativo else "")

# Valores que serão preenchidos na pesagem
        aba[f"F{linha}"] = ordem.get("numero_pallet", "")
        aba[f"G{linha}"] = pesagem.get("peso_liquido", "")
        aba[f"H{linha}"] = pesagem.get("peso_bruto", "")
        aba[f"I{linha}"] = pesagem.get("peso_palete", "")
        aba[f"J{linha}"] = pesagem.get("peso_total", "")
        aba[f"K{linha}"] = pesagem.get("op_material", "")
        aba[f"L{linha}"] = pesagem.get("op_tubete", "")

        aba[f"M{linha}"] = ordem["cliente"]
        aba[f"N{linha}"] = ordem["padrao"]
        aba[f"O{linha}"] = ordem["filme"]
        aba[f"P{linha}"] = ordem["peso_tubete"]
        aba[f"Q{linha}"] = ordem.get("observacao",ordem.get("observacoes", ""))
        aba[f"R{linha}"] = ordem["operador"]
        aba[f"S{linha}"] = ordem["maquina"]

# Dados de rastreabilidade, para serem registrados no histórico
        aba[f"U{linha}"] = ""
        aba[f"V{linha}"] = ""
        aba[f"W{linha}"] = ""
        aba[f"X{linha}"] = ""
        aba[f"Y{linha}"] = ordem["identificador"]
        aba[f"Z{linha}"] = ""
        aba[f"AA{linha}"] = ""
        aba[f"AB{linha}"] = ""
        aba[f"AC{linha}"] = ""

# Essas letras todas são todas as colunas que tem informação na nossa tabela na qual aplicaremos alguma mudança
        for coluna in ["C","D","E","F","G","H","I","J","K","L","M","N","O","P","Q","R","S","T","U","V","W","X","Y","Z","AA","AB", "AC"]:

            aba[f"{coluna}{linha}"].font = FONTE_PADRAO
            aba[f"{coluna}{linha}"].alignment = ALINHAMENTO_PADRAO

# OBS em vermelho
        aba[f"Q{linha}"].font = Font(name="Arial", size=11, color="FF0000", bold=True)

        linha += 1

        odp_anterior = ordem["odp"]

    for ordem in ordens:

# Aqui guarda em historico tudo que foi registrado em historico
        historicos = ordem.get("historico", [])

        if not historicos:
            continue

# Pula 1 linha pra separar ocorrências do histórico
        linha += 1

# Agora cada registro representa 1 alteração
        for registro in historicos:

# No banco a data chega assim: "2026-12-09T11:05:04", aqui estamos convertendo em um objeto de data e hora que o python consiga interpretar
            data_hora =  datetime.fromisoformat(registro["criado_em"])

            aba[f"U{linha}"] = ordem["odp"]
            aba[f"V{linha}"] = ordem.get("numero_pallet","")
            aba[f"W{linha}"] = data_hora.strftime("%d/%m/%Y")
            aba[f"X{linha}"] = data_hora.strftime("%H:%M:%S")
            aba[f"Y{linha}"] = ordem["identificador"]

            acao = registro.get("acao", "")
            campo = registro.get("campo_alterado", "")

            aba[f"Z{linha}"] = f"{acao} - {campo}"
            aba[f"AA{linha}"] = registro.get("valor_anterior", "")
            aba[f"AB{linha}"] = registro.get("valor_novo", "")
            aba[f"AC{linha}"] = ""

            for coluna in ["U", "V", "W", "X", "Y", "Z", "AA", "AB", "AC"]:

                aba[f"{coluna}{linha}"].font = FONTE_PADRAO
                aba[f"{coluna}{linha}"].alignment = ALINHAMENTO_PADRAO

            linha += 1

# Remove a aba_modelo antes de salvar
    if aba_modelo.title in planilha.sheetnames:
        planilha.remove(aba_modelo)

    if caminho_saida_personalizado:
        caminho_saida = caminho_saida_personalizado
    else:
        caminho_saida = caminho_arquivo(f"{data}_{primeira_ordem['turno']}.xlsx")

    planilha.save(caminho_saida)
    planilha.close()

    print("SALVANDO O ARQUIVO:", os.path.abspath(caminho_saida))
    return caminho_saida

def gerar_excel_acompanhamento(dados, data, turno):

    ordens = []

# Aqui percorre cada registro da lista dados
    for item in dados:

# Criamos um dicionário a partir de outro através do dict. Assim, podemos fazer as alterações que quisermos sem modificar o dicionário recebido pelo PostgreSQL
        ordem = dict(item)

        ordem["data"] = data
        ordem["turno"] = turno

# Aqui acrescentamos apenas pra adaptar seus nomes, que no banco de dados seus nomes são diferentes
        ordem["numero_pedido"] = ordem.get("pedido")
        ordem["observacao"] = ordem.get("observacoes", "")

        ordens.append(ordem)

# Aqui usamos o método mkstemp do módulo tempfile, que cria um arquivo temporário e retorna 2 informações, descritor, identificador do arquivo aberto pelo sistema, e caminho_temporario, endereço onde o arquivo foi criado
# Tudo isso com o argumento suffix=".xlsx" que define o arquivo da extensão .xlsx do Excel
    descritor, caminho_temporario = tempfile.mkstemp(suffix = ".xlsx")

    os.close(descritor)

    preencher_odps(ordens, caminho_saida_personalizado=caminho_temporario)

    return caminho_temporario