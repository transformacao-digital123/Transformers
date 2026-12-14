from flask import Flask, render_template, request, send_file
import os
import traceback
from datetime import datetime
import uuid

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
from servicos.acompanhamento.consultar import consultar_producao
from servicos.producao.odp import gerar_excel_acompanhamento
from servicos.rastreabilidade.pesagem import buscar_ordem_no_banco
from servicos.persistencia.producao import link_ja_utilizado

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

            # link_utilizado = link_ja_utilizado(link) if link else False

            # print("LINK INFORMADO:", bool(link))
            # print("LINK JÁ CADASTRADO:", link_utilizado)
            # print("ACRESCENTAR:", acrescentar)
                
            # if link and link_utilizado and not acrescentar:

# Aqui é feita uma verificação tripla, no caso, se existe link, se ele já está cadastrado no banco de dados e se o usuário está com o acrescentar desativado. Caso esses 3 critérios sejam atendidos é exibido a mensagem de erro a seguir
            if link and link_ja_utilizado(link) and not acrescentar:
                mensagem = "Este link já foi utilizado"

# Aqui informa a progressão a parar de progredir e emitir uma mensagem de erro ao usuário
                atualizar_progresso(id_conversao, 0, status = "erro", erro = mensagem)

# Aqui request é a requisição recebida pelo Flask, o headers recebe as informações adicionais enviadas junto com a requisição, .get("X-Requested-With") procura um cabeçalho com o nome X-Requested-With e == "XMLHttpRequest" verifica se o valor indica uma requisição AJAX (Técnica que permite o javascript enviar informações ao servidor sem carregar uma página inteira). Se toda essa condição for atendida...
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":

# Aqui é exibido o erro ao usuário, geralmente será esse o que será aplicado
                    return {
                        "sucesso": False,
                        "erro": mensagem,
                    }, 409

# Caso dê algum erro na comunicação com o javascript quyem será responsável por informar o erro ao usuário será o próprio navegador, em que exibirá o erro na página inteira
                return render_template(
                    "index.html",
                    erro = mensagem,
                    ambiente = AMBIENTE,
                    id_conversao = id_conversao
                ), 409
            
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

        print("ERRO NA ROTA DE IMPRESSÃO:", repr(erro))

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
        }, 400

    try:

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

        return {
            "sucesso": True,
            "cancelado": resultado.get("cancelado", False),
            "ja_despachado": resultado.get("ja_despachado", False),
            "novo": resultado.get("novo", False),
            "hora_despacho": resultado.get("hora_despacho", ""),
            "despacho_id": resultado.get("despacho_id"),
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

@app.route("/buscar-rastreabilidade",methods = ["POST"])
def buscar_rastreabilidade_api():

# Transforma os dados recebidos em JSON e transforma em um dicionário python
    dados = request.get_json(silent = True) or {}

    identificador = dados.get("identificador")

    if not identificador:
        return {
            "sucesso": False,
            "erro": "Identificador não encontrado"
        },400

    try:
        ordem = buscar_ordem_no_banco(identificador)

        if ordem is None:
            return {
                "sucesso": False,
                "erro": "OdP não encontrada"
            }, 404

        grupo = ordem.grupo
        periodo = grupo.periodo

        op_material = None
        op_tubete = None

        for pallet in ordem.pallet:

            if pallet.pesagem is None:
                continue

            if pallet.pesagem.op_material is not None:
                op_material = pallet.pesagem.op_material

            if pallet.pesagem.op_tubete is not None:
                op_tubete = pallet.pesagem.op_tubete

            if op_material is not None and op_tubete is not None:
                break

# Ao dar o último return o Flask sempre irá transformar o texto novamente em string para que ele possa navegar pela rede
        return {
            "sucesso": True,
            "odp": ordem.odp,
            "numero_pedido": ordem.pedido,
            "cliente": ordem.cliente,
            "operador": grupo.operador,
            "maquina": grupo.maquina,
            "data": periodo.data.strftime("%d%m%Y"),
            "turno": periodo.turno,
            "op_material": op_material,
            "op_tubete": op_tubete
        }, 200

    except ValueError as erro:

        return {
            "sucesso": False,
            "erro": str(erro)
        }, 400

    except Exception as erro:
        db.session.rollback()
        import traceback
        traceback.print_exc()

        return {
            "sucesso": False,
            "erro": "Erro interno ao consultar a rastreabilidade"
        }, 500

# @app.route("buscar-pesagem", methods = ["POST"])
# def buscar_pesagem_api():

#     dados = request.get_json(silent = True) or {}

#     identificador = dados.get("identificador")
#     numero_pallet = dados.get("numero_pallet")

#     if not identificador or numero_pallet is None:
#         return {
#             "sucesso": False,
#             "erro": "Identificador ou número do pallet não encontrados"
#         }, 400

#     try:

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

    except Exception as erro:
        import traceback
        traceback.print_exc()

        return {
            "sucesso": False,
            "Erro": str(erro)
        }, 500

@app.route("/acompanhamento")
def acompanhamento():
    return render_template("acompanhamento.html")

# Serve para ser usado como o filtrador da data e turno quando for solicitado a visualização da planilha
@app.route("/opcoes-acompanhamento")
def opcoes_acompanhamento():

# Aqui é pego as datas de periodo e coletadas em ordem decresecente, ou seja, do mais recente ao mais antigo
    periodos = PeriodoProducao.query.order_by(
        PeriodoProducao.data.desc()
    ).all()

    opcoes = []

# Aqui é incluído na lista opcoes as datas (está no formato da ido pra que o javascript possa interpretá-lo) e turnos 
    for periodo in periodos:
        opcoes.append({
            "data": periodo.data.isoformat(),
            "turno": periodo.turno
        })

# Retorna em um formato que o.json consiga entender para que quem o chamou possa processar os dados
    return {"periodos": opcoes}

@app.route("/dados-acompanhamento")
def dados_acompanhamento():

    data_texto = request.args.get("data")
    turno = request.args.get("turno")

# Verifica se os 2 parâmetros foram enviados
    if not data_texto or not turno:
        return {"Erro": "Data e turno são obrigatórios"}, 400

# Converte o texto recebido em um formato iso que seja fácil do python interpretar
    try:
        data = datetime.strptime(data_texto, "%Y-%m-%d").date()

    except ValueError:
        return {"Erro": "Data inválida"}, 400

# Consulta a produção no PostgreSQL
    dados = consultar_producao(data, turno)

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

    data_texto = request.args.get("data")
    turno = request.args.get("turno")

    if not data_texto or not turno:
        return {"Erro": "Data e turno são obrigatórios"}, 400

    try:
        data = datetime.strptime(data_texto, "%Y-%m-%d").date()
    except ValueError:
        return {"Erro": "Data inválida"}, 400

    dados = consultar_producao(data, turno)

    if not dados:
        return {"Erro": "Nenhum registro encontrado"}, 404

    caminho = gerar_excel_acompanhamento(dados, data, turno)

    resposta =  send_file(
        caminho,
        as_attachment = True,
        download_name = f"{data_texto}_{turno}.xlsx"
    )

    resposta.call_on_close(lambda: os.remove(caminho)
                           if os.path.exists(caminho) else None)

    return resposta

if __name__ == "__main__":
    app.run(host = "0.0.0.0", port = 5001, debug=True)