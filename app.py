from flask import Flask, render_template, request, send_file
from openpyxl import load_workbook
import os
import traceback
from datetime import datetime
import uuid
from sqlalchemy import text

# Aqui rfaz a verificação, a não ser que seja ambiente Windows esse bloco de condição é ignorado
# Sistema operacional => os.name: Windows = nt; Linux = posix; macOS	= posix

if os.name == "nt":

# Aqui o r (raw string) garante que \ seja interpretada da maneira certa e não como um comando como \n, mas sim como um divisor de pastas. E o C:\Program Files\PostgreSQL\18\bin informa ao Windows um diretório adicional onde ele poderá procurar bibliotecas DLL necessárias para carregar módulos Python
    os.add_dll_directory(r"C:\Program Files\PostgreSQL\18\bin")

# Aqui environ (que pode modificar variáveis de ambiente) seleciona a variável PATH e e lhe atribui um novo valor, no caso faz com que o caminhos, variáveis necessárias, programas e mecanismos de carregamento que consultam o PATH tambémm encontrem os arquivos daquele diretório
    os.environ["PATH"] = (r"C:\Program Files\PostgreSQL\18\bin;"
                          + os.environ["PATH"])

# Escolhe a implementação python do Psycopg que é a que a que utiliza a biblioteca libpq do sistema, no caso, a que funcionou
    os.environ["PSYCOPG_IMPL"] = "python"

#importações vindas de outros arquivos
from servicos.conversao.conversor import converter_pdf
from servicos.orquestradror.google_sheet import converter_google_sheets
from servicos.validacao.tratador_erros import tratar_erro
from servicos.progresso.progresso import (obter_progresso,atualizar_progresso)
from servicos.rastreabilidade.consultar_rastreabilidade import consultar_rastreabilidade
from servicos.rastreabilidade.atualizar_rastreabilidade import atualizar_rastreabilidade
from servicos.rastreabilidade.rastreabilidade import localizar_por_identificador
from servicos.rastreabilidade.pesagem import (registrar_pesagem_no_banco, consultar_historico_pallet)
from servicos.validacao.exceptions import RastreabilidadeNaoEncontradaError
from servicos.rastreabilidade.despacho import (preencher_despacho, registrar_ou_cancelar_despacho)
from servicos.entradas.armazenamento import pasta_arquivos
from config import Config # Carrega as configurações do config.py
from extensions import db,migrate
from models import PeriodoProducao, GrupoProducao, OrdemProducao, PesagemProducao, Pallet, Despacho, HistoricoProducao, LinkUtilizado, PerfilOperacional, Usuario

AMBIENTE = os.getenv("AMBIENTE","local")

print(f"AMBIENTE CONFIGURADO {AMBIENTE}")

app = Flask(__name__)
app.config.from_object(Config)

# Nossa interface pra trabalhar com os dados
db.init_app(app)

# Permite atualizar a estrutura do banco sem precisar recriá-lo
migrate.init_app(app, db)

@app.route("/teste-banco")
def teste_banco():
    try:
        db.session.execute(text("SELECT 1"))
        return {"conexão": "sucesso"}

    except Exception as erro:
        db.session.rollback()
        return {"conexao": "erro",
                "detalhes": str(erro)}, 500

@app.route("/teste-periodo")
def teste_periodo():
    try:
        periodo = PeriodoProducao(
            data = datetime(2026,11,12).date(),
            turno = "Manhã"
        )

        db.session.add(periodo)
        db.session.commit()

        return{
            "mensagem": "Período cadastrado com sucesso!",
            "id": periodo.id,
            "data": str(periodo.data),
            "turno": periodo.turno
        }

    except Exception as erro:
        db.session.rollback()
        return {"conexao": "erro",
                "detalhes": str(erro)}, 500

@app.route("/consultar-periodos")
def consultar_periodos():
    try:
        periodos = PeriodoProducao.query.all()

        resultado = []

        for periodo in periodos:
            resultado.append({
                "id": periodo.id,
                "data": str(periodo.data),
                "turno": periodo.turno
                }   )

        return resultado

    except Exception as erro:
        return {
            "erro": str(erro)
        }, 500

@app.route("/progresso")
def progresso():

# O args aqui serve para capturar os valores que estiverem depois do ? em uma URL, ex: ?id_conversao=123456
    id_conversao = request.args.get("id_conversao")

    if not id_conversao or  len(id_conversao) != 32 or any(
        caractere not in "0123456789abcdef"
        for caractere in id_conversao
    ):
        return {"erro": "Identificador de conversão inválido"}, 400

    estado = obter_progresso(id_conversao)

    if estado is None:
        return {"erro": "Conversão não encontrada"}, 404
    
    return estado

# Estão aqui e não no home para que não sejam reiniciados para estarem vazios toda vez que a função roda, nesse caso ele só será acrescentado sendo chamado apenas quando convém
etiquetas_geradas = []
arquivo_gerado = None
pdf_gerado = None

# Comandos padrão do Flask para organizar o acesso a página Web
@app.route("/", methods = ["GET", "POST"])
def home():

    global arquivo_gerado

    if request.method == "POST":

# O request.form contém os campos enviados pelo formulário, como o do input, e .get("id_conversao") serve pra procurar o campo com esse nome
            id_conversao = request.form.get("id_conversao")

# Verifica se o id_conversao está ausente ou vazio ou se o Nº de caracteres é diferente de 32, que é o formato do uuid.uuid4().hex, ou se algum dos caracteres está fora do conjunto permitido
            if not id_conversao or len(id_conversao) != 32 or any(

# Aqui ele faz uma verificação procuranado por cada caractere dentro de id_conversao, se um estiver fora do padrão como "g" retrona False, caso contrário True e atualiza o progresso
# Isso acontece da seguinte forma o 2º caractere avalia cada caractere em id_conversao, já o 1° avalia se em caractere está algum valor que não seja "0123456789abcdef"
                caractere not in "0123456789abcdef"
                for caractere in id_conversao
            ):
                return {"sucesso": False, "erro": "Identificador de conversão inválido"}, 404

# Aqui essa função será responsável por criar o .json para aquela conversão com progresso inicial de 0% e status "processando"
            atualizar_progresso(id_conversao,0)
            
# Linhas responsáveis por determinar que somente arquivos PDF e linhas do DOCS serão importados, ou seja, faz a filtragem, apenas se atender a esses 3 requisitos é que o processamento começa
            arquivo = request.files.get("pdf")

            link = request.form.get("link")

            acrescentar = request.form.get("acrescentar") == "sim"
            
# Esse try e execpt são uma prevenção, caso o usuário envie algum arquivo que não seja correspondente ao que queremos, ele enviará essa mensagem de erro e o programa continuará a funcionar normalmente            
            try:

# Condicionamento para ver se será arquivo ou google sheet
                    if arquivo:

# Comando, com uma nova "variável arquivo_excel" que puxa do conversor o arquivo já pronto e lapidado e só espera ser chamado para lançado no sistema
                        arquivo_gerado = converter_pdf(arquivo, id_conversao, acrescentar)

                    elif link:
                        arquivo_gerado, etiquetas, pdf_gerado = converter_google_sheets(link, id_conversao, acrescentar)

                        etiquetas_geradas.clear()
                        etiquetas_geradas.extend(etiquetas)

                    else:

                        mensagem = "Selecione um PDF ou um link do Google-Sheets"

                        atualizar_progresso(id_conversao,0,status="erro",erro=mensagem)

                        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                             return {
                                  "sucesso": False,
                                  "erro": mensagem
                                  }, 400

                        return render_template("index.html",
                                               erro = mensagem,
                                               ambiente = AMBIENTE,
                                               id_conversao = id_conversao)

# Aqui Vamos não só gravar o estado atualizado no JSON da conversão como vamos deixar o caminho do arquivo absoluto, se antes estava temporario/resultado.zip, agora ficará algo como C:\\Projetos\\Transformers\\temporario\\resultado.zip
                    atualizar_progresso(id_conversao,100,status="concluido",
                                        arquivo = os.path.abspath(arquivo_gerado),
                                        pdf = os.path.abspath(pdf_gerado) if AMBIENTE != "local" else None)

# Condicionamento para ver se a requisição é AJAX ou não, caso seja, ele retorna um JSON com a mensagem de sucesso, caso contrário, ele retorna o arquivo para download
                    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                        return {"sucesso": True}
              
# Ele lança o arquivo no sistema
                    return send_file(arquivo_gerado)

            except Exception as erro:

                    traceback.print_exc()
                    print(type(erro))
                    print(erro)
                    
                    mensagem  = tratar_erro(erro)

# Aqui informaremos o atualizador de progresso caso o sistema falhe
                    atualizar_progresso(id_conversao, 0, status = "erro", erro=mensagem)

                    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                        return {
                            "sucesso": False,
                            "erro": mensagem}, 400

            return render_template("index.html",
                                   erro = mensagem,
                                   ambiente = AMBIENTE)

#Aqui, enquanto o método é GET,já que nada foi enviado ainda, podemos deixá-lo aqui, pois GET representa os valores que o programa envia, e não que nós enviamos
# Gera um identificador de 32 caracteres na versão 4
    id_conversao = uuid.uuid4().hex

# Se não fosse por essa função se encontrar aqui o programa faria a consulta por progresso a cada 500ms, e caso o programa nãop tivesse começado ainda, daria um erro 404
    atualizar_progresso(id_conversao, 0)

# Enquanto nada for enviado ainda será um GET, logo, enquanto isso, afim de evitar erro, o programa pula para as linha anteriores para que a página possa ser aberta, carregando a página através do arquivo HTML
    return render_template(
        "index.html",
        ambiente = AMBIENTE,
        id_conversao = id_conversao)

@app.route("/baixar-arquivo", methods = ["GET"])
def baixar_arquivo():

    id_conversao = request.args.get("id_conversao")

# Se o id_conversao estiver vazio, não contiver nenhum dos 16 caracteres ou não tiver 32 digitos retorna o erro
    if not id_conversao or len(id_conversao) != 32 or any(
        caractere not in "0123456789abcdef"
        for caractere in id_conversao
    ):
        return {"erro": "Identificador de conversão inválido"},400

# Guarda em .json os dados do progresso
    estado = obter_progresso(id_conversao)

# Se estado estiver vazio dá erro
    if estado is None:
        return {"erro": "Conversão nãoencontrada"},404

# Se em estado o status não for concluido dá erro
    if estado.get("status") != "concluido":
        return { "erro": "A conversão ainda não foi concluída"}, 404

# Em estado o "arquivo" contém o caminho absoluto do arquivo, ou seja, completo
    caminho_arquivo = estado.get("arquivo")

# Se o caminho_arquivo estiver vazio ou se não existir dá erro
    if not caminho_arquivo or not os.path.isfile(caminho_arquivo):
        return {"erro": "Arquivo não encontrado"},404

# Envia a pasta contendo o arquivo para a interface do usuário
    return send_file(
        caminho_arquivo,
        as_attachment=True,
        download_name=os.path.basename(caminho_arquivo)
    )

@app.route("/imprimir-etiquetas", methods = ["POST"])
def imprimir_etiquetas():

    try:

        dados = request.get_json(silent=True) or {}
        id_conversao = dados.get("id_conversao")

        if not id_conversao or len(id_conversao) != 32 or any(
            caractere not in "0123456789abcdef"
            for caractere in id_conversao
        ):
            return {"sucesso": False, "erro": "Identificador inválido"}, 400

        estado = obter_progresso(id_conversao)

        if estado is None or estado.get("status") != "concluido":
            return {"sucesso": False, "erro": "Conversão não encontrada ou não concluída"}, 404
        
        if AMBIENTE != "local":
            caminho_pdf = estado.get("pdf")

            if not caminho_pdf or not os.path.isfile(caminho_pdf):
                return {"sucesso": False, "erro": "PDF não encontrado"}, 404

            return {"sucesso": True, "url": f"/abrir_pdf?id_conversao={id_conversao}"}

# Essa importação, em Windows, está dentro dessa função porque assim, quando estiver no Render, que funciona em Linux, não dá problema,já que ela está aqui para ser importada somente quando for solicitada
        from servicos.etiquetas.imprimir_etiqueta import imprimir_etiqueta

        for etiqueta in etiquetas_geradas:
            imprimir_etiqueta(etiqueta)

        return {
            "sucesso": True
        }
    except Exception as erro:

        traceback.print_exc()

        mensagem = tratar_erro(erro)

        return {
            "sucesso": False,
            "erro": mensagem  
        }, 400

@app.route("/abrir_pdf", methods = ["GET"])
def abrir_pdf():
    id_conversao = request.args.get("id_conversao")

    if not id_conversao or len(id_conversao) != 32 or any(
        caractere not in "0123456789abcdef"
        for caractere in id_conversao
    ):

        return{"sucesso": False, "erro": "Identificador inválido"}, 400
    
    estado = obter_progresso(id_conversao)

    if estado is None or estado.get("status") != "concluido":
        return {"sucesso": False, "erro": "Conversão não encontrada ou concluída"}, 404

    caminho_pdf = estado.get("pdf")

    if not caminho_pdf or not os.path.isfile(caminho_pdf):
        return {"erro": "PDF não encontrado"}, 404

    return send_file(caminho_pdf,
                     mimetype="application/pdf",
                     as_attachment=False)

@app.route("/camera")
def camera():
    return render_template("camera.html")

@app.route("/despacho")
def despacho():
    return render_template("despacho.html")

@app.route("/registrar-despacho", methods = ["POST"])
def registrar_despacho():

    dados = request.get_json(silent=True) or {}

    identificador = dados.get("identificador")
    numero_pallet = dados.get("numero_pallet")
    cancelar = dados.get("cancelar", False)

    if not identificador or numero_pallet is None:
        return {
            "sucesso": False,
            "erro": "Identificador ou número do pallet não informado"
        }, 404

    try:

        localizacao = localizar_por_identificador(identificador, numero_pallet)

        if localizacao is None:
            return {
                "sucesso": False,
                "erro": "Pallet não encontrado na rastreabilidade"
            }, 404

# Aqui é feita a consulta no banco de dados
        resultado = registrar_ou_cancelar_despacho(
            identificador,
            numero_pallet,
            cancelar = cancelar
        )

# Aqui são todas as possibilidades de erros que a função registrar-ou_cancelar_despacho pode retornar
        if not resultado["sucesso"]:
            motivos = {
                "pallet_nao_encontrado": "Pallet não encontrado no banco",
                "pesagem_nao_encontrada": "pallet ainda não possui pesagem",
                "despacho_nao_encontrado": "Não existe despacho ativo para cancelar",
                "despacho_duplicado": "Despacho duplicado"
            }

            return {
                "sucesso": False,
                "erro": motivos.get(
                    resultado.get("motivo"),
                    "Não foi possível realizar a operação")
            }, 404

        try:
            preencher_despacho(
                localizacao["arquivo"],
                localizacao["aba"],
                localizacao["linha"],
                cancelar = cancelar,
                hora_despacho = resultado.get("hora_despacho")
            )

            excel_atualizado = True

# Registro de erro caso o banco seja atualizado e o excel não
        except Exception as erro_excel:
            excel_atualizado = False

            print(f"Erro ao atualizar o excel: {erro_excel}")

        return {
            "sucesso": True,
            "cancelado": resultado.get("cancelado", False),
            "ja_despachado": resultado.get("ja_despachado", False),
            "novo": resultado.get("novo", False),
            "hora_despacho": resultado.get("hora_despacho", ""),
            "despacho_id": resultado.get("despacho_id"),
            "excel_atualizado": excel_atualizado,
            "numeroPallet": numero_pallet,
            "identificadorAtual": identificador
        }

# caso ocorra uma falha inesperada o rollback() impede que os dados do banco sejam atualizados mas não impede o commit de ser realizado
    except Exception as erro:
        db.session.rollback()

        print(f"ERRO AO REGISTRAR DESPACHO {erro}")

        return {
            "sucesso": False,
            "erro": "Erro interno ao registrar despacho"
        }, 500

# @app.route("/registra-despacho", methods = ["POST"])


@app.route("/buscar-rastreabilidade",methods = ["POST"])
def buscar_rastreabilidade_api():

# Transforma os dados recebidos em JSON e transforma em um dicionário python
    texto = request.get_json()

    identificador = texto["identificador"]

    resultado = consultar_rastreabilidade(identificador)

    if resultado is None:
        raise RastreabilidadeNaoEncontradaError()

    dados = resultado["dados"]
    localizacao = resultado["localizacao"]

    planilha = load_workbook(localizacao["arquivo"], data_only=True)
    aba = planilha[localizacao["aba"]]
    linha = localizacao["linha"]

    op_material = aba[f"I{linha}"].value
    op_tubete = aba[f"J{linha}"].value

    planilha.close()

# Ao dar o último return o Flask sempre irá transformar o texto novamente em string para que ele possa navegar pela rede
    return {
          "odp": dados["odp"],
          "operador": dados["operador"],
          "maquina": dados["maquina"],
          "data": dados["data"],
          "turno": dados["turno"],
          "cliente": dados["cliente"],
          "numero_pedido": dados["numero_pedido"],
          "op_material": op_material,
          "op_tubete": op_tubete,
          "arquivo": localizacao["arquivo"],
          "aba": localizacao["aba"],
          "linha": localizacao["linha"]
    }

@app.route("/atualizar-rastreabilidade",methods=["POST"])
def atualizar_rastreabilidade_api():

# Ele recebe todos os dados que o servidor enviar e converte de JSON para dicionário do python para que o seu programa possa usá-lo. O silent = true aqui garante que o flask, caso receba um JSON inválido não mande uma mensagem de erro mas sim retorne None
    dados = request.get_json(silent=True)

# Aqui fazemos uma verificação, o isinstance verififica se o (variável, tipo) batem, no caso dados é a variável e aui verifica se ele é um dicionário por causa do dict. Ou seja, se dados não for um dicionário retornara esse conjunto junto da mensagem de erro
    if not isinstance(dados, dict):
        return {
            "sucesso": False,
            "Erro": "Dados enviados ao formato inválido"
        }, 404

    try:

# Aqui guardamos o valor da função que chamamos, no caso a registrar_pesagem_no_banco
        resultado = registrar_pesagem_no_banco(dados)

# Aqui o Flask devolve o resultado em JSON ao Javascript com status HTTP de sucesso, no caso 200
        return resultado, 200

# Caso ocorra de algum dado estar inválido retorna uma resposta HTTP 400 de erro 
    except ValueError as erro:

# Caso saibamos a razão do erro a mensagem é retornada com a razão pra gente
        return {
            "sucesso": False,
            "Erro": str(erro)
        }, 400  

    except Exception:

# Caso não saibamos retorna uma mensagem de erro genérico
        return {
            "sucesso": False,
            "Erro": "Erro interno ao registrar a pesagem"
        }, 500

@app.route("/historico-pallet/<int:pallet_id>", methods = ["GET"])
def historico_pallet_api(pallet_id):
    try:
        historico = consultar_historico_pallet(pallet_id)

        return {
            "sucesso": True,
            "historico": [{
                "acao": registro.acao,
                "campo": registro.campo,
                "valor_anterior": registro.valor_anterior,
                "valor_novo": registro.valor_novo,
                "data": registro.criado_em.isoformat()
            }
            for registro in historico
            ]
        }, 200
    except Exception:
        return{
            "sucesso": False,
            "erro": "Erro ao consultar histórico"
        }, 500

@app.route("/acompanhamento")
def acompanhamento():
    return render_template("acompanhamento.html")

# Serve para ser usado como o filtrador da data e turno quando for solicitado a visualização da planilha
@app.route("/opcoes-acompanhamento")
def opcoes_acompanhamento():
    arquivos = []

# Aqui será feito uma verificação, através do nome do caminho, de todos os caminhos dos arquivos
    for nome in os.listdir(pasta_arquivos()):

# Se, tudo em minúsculo, o caminho terminar em ".xlsx" ou começar com "~$", representa arquivos temporários ocultos que o próprio excel cria quando está aberto, simplesmente continue
        if not nome.lower().endswith(".xlsx") or nome.startswith("~$"):
            continue

# Pega e faz a separação do nome do arquivo com sua terminação(.xlsx), em que ele pegará pra guardar apenas o 1° valor
        base = os.path.splitext(nome)[0]

# Aqui ele irá separar o texto em 3 partes através do "_", a data, o próprio _, e o turno
        data_texto, separador, turno = base.partition("_")

# aqui verificará se tem o separador("_") e o turno depois dele, caso esteja fora do padrão ele apenas dará continue e seguirá reto
        if not separador or not turno:
            continue

# Aqui faremos uma verificação, se a data que for passada for uma data convencional não acontecerá nada demais, caso contrário, caso haja algo como dia 32 ela dará erro
# Aqui há 2 formatações de data,isso se deve porque a 1º está ali para a nossa visualização, já que usamos o método brasileiro, enquanto o 2º serve para enviar para o servidor qual a data, pois o sistema funciona no método americano, mas isso não afetará nada no nosso cotidiano, é apenas uma forma de evitar bug
        try:
            data = datetime.strptime(
                data_texto, "%d-%m-%Y"
            ).strftime("%Y-%m-%d")
        except ValueError:
            continue

# Guarda em arquivos o nome, data e turno do arquivo
        arquivos.append({
            "nome": nome,
            "data": data,
            "turno": turno
        })

# Retorna em um formato que o.json consiga entender para que quem o chamou possa processar os dados
    return {"arquivos": arquivos}

@app.route("/dados-acompanhamento")
def dados_acompanhamento():

# Aqui ele pegará o URL que está no momento, por exemplo /dados-acompanhamento?arquivo=planilha_manha.xlsx, e pegará tudo o que tiver depois de arquivo e guardará na nova variável arquivo
    nome_arquivo = request.args.get("arquivo")

# Aqui é uma verificação, se não houver nem o nome do arquivo nem se existe um arquivo com esse nome no servidor, retornará erro, se não apenas irá continuar reto
    if not nome_arquivo:
        return {"Erro": "Arquivo não encontrado"}, 404

    caminho = (os.path.join(pasta_arquivos(), nome_arquivo))

    planilha = load_workbook(caminho, data_only=True)

    dados = []

# Aqui ele verificará todas as abas daquele arquivo,no caso só 1
    for aba in planilha.worksheets:

# Irá analisar todas as linhas, começando da 6 até a última linha preenchida (isso devido ao + 1)
        for linha in range(6, aba.max_row + 1):

            valores = []

# É essa parte a responsável por exibir as colunas, sem elas nada seria exibido, no caso de C até AB
# Aqui irá fazer uma análise de C a X e acrescentará em valores os valores que estiverem nas células analisadas
            for coluna in range(3, 30): 
                valores.append(aba.cell(linha, coluna).value)

# Se a linha tiver ao menos 1 valor em valores ele seguirá seu rumo como deveria, se não dará erro
            if any(valor is not None for valor in valores):
                dados.append({
                    "aba": aba.title,
                    "linha": linha,
                    "valores": valores
                })

    planilha.close()

    return {"dados": dados}

@app.route("/arquivos-acompanhamento")
def arquivos_acompanhamento():

    arquivos = []

    for nome in os.listdir(pasta_arquivos()):

        if nome.endswith(".xlsx"):

            arquivos.append(nome)

    return {"arquivos": arquivos}

@app.route("/rastreabilidade")
def rastreabilidade():
    return render_template("rastreabilidade.html")

@app.route("/baixar-acompanhamento")
def baixar_acompanhamento():

    nome_arquivo = request.args.get("arquivo")

    if not nome_arquivo:
        return {"Erro": "Arquivo não informado"}, 400

    caminho = os.path.join(pasta_arquivos(), nome_arquivo)

    if not os.path.exists(caminho):
        return {"Erro": "Arquivo não encontrado"}, 404

    return send_file(
        caminho,
        as_attachment=True,
        download_name=nome_arquivo
    )

if __name__ == "__main__":
    app.run(debug=True)