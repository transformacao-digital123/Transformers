from openpyxl import load_workbook
from openpyxl.styles import Font, Alignment
from openpyxl.drawing.image import Image
import os
from copy import copy
import tempfile
from datetime import datetime

from servicos.validacao.exceptions import AbaNaoEncontradaError
from servicos.entradas.armazenamento import caminho_arquivo
from servicos.conversao.data import agora

ALINHAMENTO_PADRAO = Alignment(horizontal="center", vertical="center",wrap_text=True)

FONTE_PADRAO = Font(name="Arial", size=11)

def preencher_odps(ordens, caminho_saida_personalizado = None   ):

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

# Lista vazia que armazenará os históricos
    historicos = []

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

# A partir daqui comerça o trabalho para lidar com o apontamento

def localizar_odp(aba, odp):

# Aqui ele analisará cada linha desde a 1 até o final, mas devido ao python considerar que ele lerá somente até o valor antes do último colocamos o + 1
    for linha in range(1, aba.max_row + 1):

# Se o valor da célula for igual a odp retornará linha
        if aba[f"D{linha}"].value == odp:
            return linha

# Se não retornará nada 
    return None

def preencher_expedição(aba,odp,numero_pallet,peso_total,peso_liquido,op_material,op_tubete,peso_bruto,peso_pallet):

    linha = localizar_odp(aba,odp)

    if linha is None:
        print(f"ODP não encontrada: {odp}")
        return False
    
    aba[f'F{linha}'] = numero_pallet
    aba[f'G{linha}'] = peso_liquido
    aba[f'H{linha}'] = peso_bruto
    aba[f'I{linha}'] = peso_pallet
    aba[f'J{linha}'] = peso_total
    aba[f'K{linha}'] = op_material
    aba[f'L{linha}'] = op_tubete

    return True

def localizar_fim_odps(aba):

# É igual a 0 pois caso a planilha esteja vazia, ou seja, não tenha linhas preenchidas, ele retornará 0
    ultima_linha = 0

# Começa da linha 6 e daí por diante olha todas as linhas preenchidas e soma + 1 pois se não o range fará ele parar de analisar 1 linha antes da última
    for linha in range(6, aba.max_row + 1):

# Se a ODP ainda estiver preenchida atualiza o valor da ultima_linha,quando retornar vazio,o ultimo valor será o que retornará para a próxima função
        if aba[f"D{linha}"].value is not None:
            ultima_linha = linha

    return ultima_linha

def localizar_pallet(aba,identificador,numero_pallet):

    identificador = str(identificador).strip()
    numero_pallet = str(numero_pallet).strip()

    print("LOCALIZAR PALLET:", repr(numero_pallet))

# Analisa todas as linhas,desde a linha 1 até a última, devido ao + 1
    for linha in range(1, aba.max_row + 1):

        identificador_linha = aba[f"Y{linha}"].value
        pallet_linha = aba[f"F{linha}"].value

# Se o identificador_linha for igual ao identificador do QRcode da etiqueta e o Nº do pallet  inserido for igual ao Nº do pallet que já tinha sido inserido antes...
# Devolve o Nº da linha em que parar
# Se não retorna None, por não ter achado nada
        if ( 
            str(identificador_linha) == str(identificador).strip()
            and str(pallet_linha) == str(numero_pallet).strip()
        ):

            print(f"identificado: {identificador}")
            print(f"pallet: {pallet_linha}")
            return linha

    return None

def atualizar_odp(caminho_arquivo,nome_aba,linha,identificador,dados):

    planilha = load_workbook(caminho_arquivo)

    if nome_aba not in planilha.sheetnames:
        raise AbaNaoEncontradaError()

    aba = planilha[nome_aba]

    campos = {
        "numero_pallet": 'F',
        "peso_liquido": "G",
        "peso_bruto": "H",
        "peso_pallet": "I",
        "peso_total": "J",
        "op_material": "K",
        "op_tubete": "L"
    }
# Parte responsável por,caso o mesmo QRcode seja bipado mais de uma vez por possuir mais de um pallet dele
    numero_pallet = dados.get("numero_pallet")
    acao = dados.get("acao","pesagem")

# Se a ação for pesagem:
    if acao == "pesagem":

        linha_existente = localizar_pallet(aba,identificador, numero_pallet)

        if linha_existente:
            linha = linha_existente

# Se a celula que estou usando não estiver ocupada por nenhum pallet ele seguirá seu caminho
        elif aba[f"F{linha}"].value not in (None,""):

# Acrescente 1 valor a mais no valor da linha atual
            linha_nova = linha + 1

# Pegue o valor dessa linha, e adicione uma linha a mais na planilha empurrando todas as outras linhas pra baixo, inclusive a linha original    
            aba.insert_rows(linha_nova)

# Analisa todas as colunas,desde a coluna 1 até a última, devido ao + 1
            for coluna in range(1, aba.max_column + 1):

# Pega os valores antigos e atuais das respectivas células respeitando as leis (x,y)
                origem = aba.cell(linha,coluna)
                destino = aba.cell(linha_nova,coluna)

# Guarda o valor que estiver em origem em destino
                destino.value = origem.value

# Se origem tiver alguma formatação de cor, borda, fonte diferente do padrão ele entra no if
# É uma forma de economizar memória do computador com o python apenas perguntando se ele têm estilos especificados, e não pedindo todos os tipos de estilos posssíveis
                if origem.has_style:

# Formatação de estilo,incluindo cor, borda, fonte diferente do padrão
# No _style o _ serve como uma medida de privacidade, é uma forma de garantir que usuários comuns não mexam, ou tentem copiar isso diretamente 
                    destino._style = copy(origem._style)

# Caso o if se cumpra o resto das condições são cumpridas automaticamente
# Formato do número (se é texto, moeda, quilos, data)
                destino.number_format = origem.number_format

# Alinhamento do texto (centralizado, esquerda, direita)   
                destino.alignment = copy(origem.alignment)

# Estilo do texto (tipo de letra, tamanho, negrito)
                destino.font = copy(origem.font)

# Cor de fundo da célula
                destino.fill = copy(origem.fill)

# As linhas de contorno (bordas) da célula
                destino.border = copy(origem.border)

# Aqui é pra garantir que após o 1° despacho os pallets seguintes não dupliquem o valor do horário do despacho
            aba[f"E{linha_nova}"] = None

# O valor de linha agora é o valor que antes pertencia só a linha_nova
            linha = linha_nova

# Esse serve para caso seja o 1º registro desse Pallet, assim ainda usando a linha original normalmente
        else:
            pass

# Esse é para caso a ação não seja pesagem
    else:
        pass

# Só mudará para True quando algum valor realmente for modificado
    houve_alteracao = False

# Usa a função para descobrir onde é o fim das odps adicionando 1 para limite
    inicio = localizar_fim_odps(aba) + 1

# Descobre qual a última linha preenchida e soma 1 para pegar a linha em branco
    linha_historico = aba.max_row + 1

# Um laço que verifica se a linha anterior na coluna R já possui conteúdo. Se tiver, ele pula para a próxima linha disponível para garantir que o histórico não apague dados antigos.
# Nesse caso faz sentido o > porque linha_historico será maior que inicio visto que ele terá 1 linha em branco a mais do que ele
    while linha_historico > inicio and aba[f"U{linha_historico - 1}"]. value is not None:
        linha_historico += 1

# Item faz uma lista onde campo é a chave e coluna valor
    for campo,coluna in campos.items():

# O .get() irá procurar se algum dos valores de campo está em dados, se não estiver retornará None
        novo_valor = dados.get(campo)

# Se o operador não preencheu o campo ou deixou em branco, não altera nada, ele continua
        if novo_valor in (None,""):
            continue
# Acessa a célula exata da aba principal e lê o conteúdo dele através do .value()
        valor_anterior = aba[f"{coluna}{linha}"].value 

# Se os valores forem iguais o sistema continua, isso evita que o programa gaste processamento alterando valores iguais e acrescentando linhas de histórico inúteis 
        if str(valor_anterior) == str(novo_valor):
            continue

# Após passar pela filtragem as células da aba principal recebe o novo valor
        aba[f"{coluna}{linha}"] = novo_valor

# Serve pra indicar que quando passar pOr ele o flag será alterado, isso é importante pois masi pra frente haverá uma condição que só ocorrerá quando houve_alteracao for True
        houve_alteracao = True

        aba[f"U{linha_historico}"] = aba[f"D{linha}"].value
        aba[f"V{linha_historico}"] = aba[f"F{linha}"].value
        aba[f"W{linha_historico}"] = agora().strftime("%d/%m/%Y")
        aba[f"X{linha_historico}"] = agora().strftime("%H:%M:%S")
        aba[f"Y{linha_historico}"] = identificador
        aba[f"Z{linha_historico}"] = dados.get("acao", "pesagem")
        aba[f"AA{linha_historico}"] = valor_anterior
        aba[f"AB{linha_historico}"] = novo_valor
        aba[f"AC{linha_historico}"] = ""

        for coluna_historico in ["U","V","W","X","Y","Z","AA","AB","AC"]:
            aba[f"{coluna_historico}{linha_historico}"].font = FONTE_PADRAO
            aba[f"{coluna_historico}{linha_historico}"].alignment = ALINHAMENTO_PADRAO

# Caso o próximo campo também sofra alteração ele será inserido na linha de baixo, assim as 5 informações serão impressas uma em cima da outra
        linha_historico += 1

# Se houve_alteracao for True os novos dados da alteração serão salvos no arquivo
    if houve_alteracao:

        planilha.save(caminho_arquivo)

# Depois disso fecha o arquivo para liberar a memória do computador
    planilha.close()

# Retorna True se o arquivo foi modificado ou False se nada mudou. Quem chamou a função saberá se houve sucesso na alteração
    return houve_alteracao