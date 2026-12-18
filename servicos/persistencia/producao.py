from uuid import uuid4
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from models.periodos_producao import PeriodoProducao
from models.grupos_producao import GrupoProducao
from models.ordens_producao import OrdemProducao
from models.links_utilizados import LinkUtilizado
from models.associacoes_odp import AssociacaoOdP

from servicos.validacao.exceptions import (OdpDuplicadaError, CampoObrigatorioNaoEncontradoError)
from servicos.rastreabilidade.buscar_ocorrencia import buscar_ocorrencia

from extensions import db

def agrupar_por_grupo_producao(ordens):

# Dicionário vazio pra armazenar os grupos
    grupos = {}

# Aqui será feito um laço de repetição pra cada ordem, em que, pra cada ordem que passar por aqui, independente se passar mais de uma vez por N motivos, terá a sua própria chave que a represente
    for ordem in ordens:

# Aqui é feita uma tupla pra identificar o grupo, essa identificação conterá data, turno, operador e máquina
        chave = (
            ordem["data"],
            ordem["turno"],
            ordem["operador"],
            ordem["maquina"]
        )

# Se for a 1º da chave aqui, ela ainda não terá um grupo que a represente então aqui será criada uma lista vazia a ele
        if chave not in grupos:
            grupos[chave] = []

# Criada a lista, as próximas vezes que a chave passar pela condição anterior, caso ele já possua um grupo ele pulará pra cá, onde se encaixará no grupo que ele pertence
        grupos[chave].append(ordem)

# Devolve um dicionário com todos os grupos
    return grupos


def obter_ou_criar_periodo(data, turno):

# Aqui é feita uma consulta na tabela PeriodoProducao, filtrando somente por data e turno e pegando o 1º valor, visto que todas as odp desse periodo usarão a mesma data e turno. Lembrando que o first() pode tanto retornar um objeto PeriodoProducao quanto None, devido a por algum motivo o período ainda não ter sido registrado no banco por ser o 1º registro do dia por exemplo
    periodo = PeriodoProducao.query.filter_by(

# Aqui nomearemos de data aquilo que encontramos que tiver o nome de data, e o mesmo vale pro tuno
        data = data,
        turno = turno
    ).first()

# Caso retorne None, nós criamos uma data e período pra ele
    if periodo is None:
        periodo = PeriodoProducao(
            data = data,
            turno = turno
        )

# Adiciona o objeto ao SQL
        db.session.add(periodo)

# Aqui ele é responsável por enviar as operações pendentes ao banco de dados, sem fazer commit, tornando possível que o PostgreSQL crie uma ID período
        db.session.flush()

    return periodo


def obter_ou_criar_grupo(periodo, operador, maquina):

    grupo = GrupoProducao.query.filter_by(
        periodo_id = periodo.id,
        operador = operador,
        maquina = maquina
    ).first()

    if grupo is None:
        grupo = GrupoProducao(
            periodo_id = periodo.id,
            operador = operador,
            maquina = maquina
        )

        db.session.add(grupo)
        db.session.flush()

    return grupo

def obter_ou_criar_odp(ordem, grupo,  link):

# É feito a verificação da asociação entre pedido e OdP
    associacao = obter_ou_criar_associacao_odp(pedido = ordem.get("pedido"), odp = ordem.get("odp"))

# Aqui caso o valor recebido de pedido esteja vazio mas no banco tenha um valor pra ele, é inserido em ordem["pedido"] o valor que estiver no banco 
    if associacao and not ordem.get("pedido") and associacao.pedido:
        ordem["pedido"] = associacao.pedido

# Devemos fazer a busca exclusivamente pelo link, grupo e OdP, pois eles definem cada linha de pedido, se ela não existir pula pro próximo bloco que então a cria para aquele pedido
# É bom destacar que o motivo de haver essa variável aqui é que, apesar de não ter como link, grupo, pedido e OdP se repetir porque cada uma é única, caso venha acontecer posteriormente algum acréscimo de odp na planilha, ele identificará os que já foram constatados e obterá seu valor que já havia sido preenchido e então fará isso até encontrar as novas OdP, que esses sim pularão ao bloco seguinte por retornarem None
    odp = buscar_ocorrencia(
        pedido = ordem.get("pedido"),
        odp = ordem.get("odp"),
        link_id = link.id,
        grupo_id = grupo.id
    )

# Se a OdP no banco e pedido recebido pela função contiverem um valor mas buscar_ocorrencia retornar pedido como vazio ele receberá o valor do pedido recebido
    if odp is not None and ordem.get("pedido") and odp.pedido is None:
        odp.pedido = ordem["pedido"]

    if odp is None:
        odp = OrdemProducao(
            pedido = ordem.get("pedido"),
            odp = ordem.get("odp"),
            cliente = ordem["cliente"],
            padrao = ordem["padrao"],
            filme = ordem["filme"],
            peso_tubete = ordem["peso_tubete"],
            observacoes = ordem.get("observacao"), # Aqui ficou observacoes por causa que é assim que está no banco de dados e o .get() está aí pois, já que observacao é uma valor que pode vir vazio, caso venha vazio, ao invés de dar erro como os outros, apenas virá como null
            identificador = ordem["identificador"],
            grupo_id = grupo.id,
            link_utilizado_id = link.id,
            chave_origem = str(uuid4())
        )

        db.session.add(odp)
        db.session.flush()

# Aqui, caso a ocorrência seja nova, ele usará o identificador que acabou de ser criado, se for feita uma conversão com a mesma ocorrência será usado o identificador que foi produzido anteriormente
    ordem["identificador"] = odp.identificador

    return odp

def obter_ou_criar_associacao_odp(pedido, odp):

    if odp is not None:
        odp = str(odp).strip()

    if pedido is not None:
        pedido = str(pedido).strip()

# Se a OdP estiver vazio não retorna nada, ou seja, não existe associação pra registrar
    if not odp:
        return None

    if not pedido:
        pedido =  None

# Caso a OdP esteja preenchida aqui é feito a busca no banco de dados
    associacao = AssociacaoOdP.query.filter_by(odp = odp).first()

# Se a OdP ainda não estiver cadastrada, cria a associação
    if associacao is None:

        associacao = AssociacaoOdP(odp = odp, pedido = pedido)

# Cadastra o valor que associação contiver
        db.session.add(associacao)
        db.session.flush()

# Se a OdP já estiver cadastrada
    else:

        pedido_associado = normalizar_identificador(associacao.pedido)

# Verifica se a OdP já pertence a outro pedido, em que verifica tanto se o pedido recebido quanto do banco estão preenchidos cvom algum valor e se ambos são diferentes, caso sim é emitido uma mensagem de erro
        if pedido and pedido_associado and pedido_associado != pedido:
            raise ValueError(f"A OdP {odp} já está associada ao pedido "
                             f"{pedido_associado}, mas foi informada com o pedido {pedido}")

# Caso sejam iguais, caso nenum deles esteja vazio é inserido o valor de pedido em associação
        if pedido and not pedido_associado:
            associacao.pedido = pedido

        elif pedido_associado != associacao.pedido:
            associacao.pedido = pedido_associado

    return associacao

def obter_ou_criar_link(link):

    registro = LinkUtilizado.query.filter_by(link = link).first()

    if registro is None:
        registro = LinkUtilizado(link = link)

        db.session.add(registro)
        db.session.flush()

    return registro

# Essa função só retorna true ou False, no caso True se o link já estiver cadastrado
def link_ja_utilizado(link):
    return LinkUtilizado.query.filter_by(link = link).first() is not None

# Validação responsável por garantir que não aja duplicidade de ocorrências de ordens de produção
def validar_ordens(ordens):

# Aqui o set() é usado pra criar um conjunto vazio, guardando as combinações encontradas
    odps = set()

# Aqui definimos um dicionário com os campos obrigatórios que devem ser preenchidos na planilha, caso algum deles não seja preenchido, será emitido um alerta de erro
    campos_obrigatorios = {
        "data": "Data",
        "turno": "Turno",
        "operador": "Operador",
        "maquina": "Máquina",
        "cliente": "Cliente",
        "padrao": "Padrão",
        "filme": "Filme",
        "origem": "origem"
    }

# Inicia um laço de repetição em que analisa as ocorrências em cada linha e é recebido o índice, que se inicia em 1, e ordem, que é o dicionário com os valores de cada campo da planilha

    for indice, ordem in enumerate(ordens, start = 1):

# Percorreo dicionário campos_obrigatorios, com o métoddo .items() acessando simultaneamente a chave e o valor de cada elemento, ex: campo = "data" e nome_campo = "Data", e assim por diante, para cada campo obrigatório, verificando se o valor correspondente está presente na ordem, caso não esteja, é levantada uma exceção com a mensagem de erro apropriada

        for campo, nome_campo in campos_obrigatorios.items():

# Aqui o .get() pega a chave do elemento que for requisitado da chave campo, e caso não haja valor, ele retornará None, que é o que queremos, pois caso seja None ou uma string vazia, será emitido um alerta de erro
            valor = ordem.get(campo)

# A mensagem será exibida se o valor for vazio ou se isinstance(valor, str) vefificar que valor é uma string e valor.strip() remover os espaços em branco do início e do fim da string, ou seja, será considerado erro se aqui for um campo que não contenha valor, somente um espaço vazio assim " " ou ""
            if valor is None or (isinstance(valor, str) and not valor.strip()):
                raise CampoObrigatorioNaoEncontradoError(f"{nome_campo} não foi informado na ordem {indice} da planilha")

# Aqui usamos .get() poi caso não encontre nada não dará erro, mas sim retornará None
        pedido = ordem.get("pedido")
        odp = ordem.get("odp")

        pedido = str(pedido).strip() if pedido is not None else ""
        odp = str(odp).strip() if odp is not None else ""

# Aqui serve pra atualizar a chave no dicionário com o valor convertido
        ordem["pedido"] = pedido or None
        ordem["odp"] = odp or None

# Aqui manda a mensagem de erro caso ambos estejam vazios
        if not pedido and not odp:
            raise CampoObrigatorioNaoEncontradoError(f"A ordem {indice} precisa ter pelo menos um identificador: Pedido ou OdP")  

        if not isinstance(ordem["data"], (date, datetime)):
            raise CampoObrigatorioNaoEncontradoError(f"A data da ordem {indice} da planilha está em um formato inválido")

        if isinstance(ordem["data"], datetime):
            ordem["data"] = ordem["data"].date()

        peso = ordem.get("peso_tubete")

# Aqui peso_tubete pode ser vazio também, então aqui é feito a verificação se está vazio, se o valor não for nem vazaio nem um número ele dará erro
        if peso is None or (isinstance(peso,str) and not peso.strip()):
            ordem["peso_tubete"] = None
        else:
            try:
                peso = Decimal(str(peso).replace(",", "."))

# InvalidOperation é uma exceção que ocorre quando uma operação decimal não é válida, como tentar converter uma string que não representa um número em um objeto Decimal. Nesse caso, se o peso do tubete não for numérico, será levantada uma exceção CampoObrigatorioNaoEncontradoError com uma mensagem de erro apropriada
            except InvalidOperation:
                raise CampoObrigatorioNaoEncontradoError(f"O peso do tubete da ordem {indice} da planilha não é numérico")

            if not peso.is_finite() or peso <= 0:
                raise CampoObrigatorioNaoEncontradoError(f"O peso do tubete da ordem {indice} da planilha deve ser um número positivo")

# O normalize elimina zeros decimais desnecessários, as_tuple acessa a representação interna do número, e exponent verifica a posição, no caso quantas casas ele tem após a vírgula, se tiver mais de 2 ele emite um erro
            if peso.normalize().as_tuple().exponent < -2:
                raise CampoObrigatorioNaoEncontradoError(f"O peso do tubete da ordem {indice} da planilha deve ter no máximo 2 casas decimais após a vírgula")

            ordem["peso_tubete"] = peso

# Aqui criamos uma tupla, ou seja, dados semelhantes a lista só que não podem ser alterados
        chave = (
            ordem["data"],
            ordem["turno"],
            ordem["operador"],
            ordem["maquina"]
        )

        if odp:

# Aqui a razão da vírgula é porque chave é uma tupla, e sem a vírgula OdP seria apenas uma string,mas com isso ambos podem ser juntados pois ambos são tuplas
            chave_odp = chave + (odp,)

# Verifica se aquela combinação já ocorreu, se já é emitido um alerta de erro
            if chave_odp in odps:

                raise OdpDuplicadaError(f"A OdP {odp} está duplicada "
                                        f"na linha {indice} da planilha")

            odps.add(chave_odp)

def normalizar_identificador(valor):
    if valor is None:
        return None

# Transforma Nº com vírgula em inteiro
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)

# Transforma o valor em string
    valor = str(valor).strip()

    return valor or None

def filtrar_odps_existentes(ordens, link_origem):

# Essa função tem o intuito de fazer a filtragem das ocorrências no banco pra conferir se está repetido pra assim acrescentar novas ocorrências durante o processo
# Aqui estamos criando uma lista vazia para as novas ordens
    ordens_novas = []

    for ordem in ordens:

# Aqui é fieto a busca deles no dicionário ordem
        pedido = ordem.get("pedido")
        odp = ordem.get("odp")

# Transforma em string e retira os espaços vazios, se eles não contiverem valor retornanão None
        pedido = normalizar_identificador(pedido)
        odp = normalizar_identificador(odp)

# Aqui retornará o 1º valor verdadeiro, se retornaram um valor falso como "" a chave receberá None, caso contrário, se estiver preenchido, retorna o valor correto
        pedido = pedido or None
        odp = odp or None

        associacao = None

# Aqui começamos fazendo uma busca pela OdP na tabela de associações
        if odp:
            associacao = AssociacaoOdP.query.filter_by(odp = odp).first()

# Aqui faz uma vwerificação se está tudo de acordo com os 3 primeiros parâmetros e também verifica se o valor recebido de pedido e o valor que está no banco são o mesmo, caso contrário essa mensagem de erro é emitida
            if associacao:

                pedido_associado = normalizar_identificador(associacao.pedido)
                
                if pedido and pedido_associado and pedido_associado != pedido:
                    raise ValueError(f"A OdP {odp} já está associada ao pedido "
                                 f"{associacao.pedido}, mas foi informada com o pedido {pedido}")
                
                if pedido and not pedido_associado:
                    associacao.pedido = pedido

                elif pedido_associado != associacao.pedido:
                    associacao.pedido = pedido_associado

            if associacao and pedido and associacao.pedido is None:

                obter_ou_criar_associacao_odp(pedido, odp)
# Aqui caso haja valor no banco mas não tenha sido recebido o valor do pedido é posto em pedido o valor que está no banco e esse mesmo valor é posto no dicionário ordem
            if associacao and not pedido and associacao.pedido:
                pedido = associacao.pedido
                ordem["pedido"] = pedido

        consulta = (
            OrdemProducao.query
            .join(GrupoProducao)
            .join(PeriodoProducao)
            .join(LinkUtilizado)
            .filter(
                LinkUtilizado.link == link_origem,
                PeriodoProducao.data == ordem["data"],
                PeriodoProducao.turno == ordem["turno"],
                GrupoProducao.operador == ordem["operador"],
                GrupoProducao.maquina == ordem["maquina"]
            )
        )

        if odp:

# Aqui é feita uma busca no banco pela OdP
            existente = consulta.filter(OrdemProducao.odp == odp).first()

# Se existente não estiver vazia
            if existente is not None:

                pedido_existente = normalizar_identificador(existente.pedido)

# Se existente e pedido estão com algum valor e um é diferente do outro retorna um erro
                if pedido and pedido_existente and pedido_existente != pedido:
                    raise ValueError(f"A OdP {odp} já está associada ao pedido "
                                    f"{existente.pedido}, mas foi informada com o pedido {pedido}")

                if pedido and not pedido_existente:
                    existente.pedido = pedido

# Se o pedido recebido possui valor e o pedido do banco está vazio, o pedido do banco receberá o valor do pedido recebido
                if pedido and existente.pedido is None:
                    existente.pedido = pedido

                    if odp:
                        obter_ou_criar_associacao_odp(pedido, odp)

            else:
                ordens_novas.append(ordem)

# caso não haja OdP
        else:

# A busca feita é pelo pedido, considerando qu OdP está vazio
            existente = consulta.filter(OrdemProducao.pedido == pedido, OrdemProducao.odp.is_(None)).first()

# Se pedido não for achado no banco ele deve ser novo, logo é adicionado a lista
            if existente is None:
                ordens_novas.append(ordem)

    return ordens_novas

def salvar_alterações():
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

def persistir_programacao(ordens, link_origem):

    validar_ordens(ordens)

    try:

        link = obter_ou_criar_link(link_origem)

        grupos = agrupar_por_grupo_producao(ordens)

        for chave, ordens_grupo in grupos.items():

            data = chave[0]
            turno = chave[1]    
            operador = chave[2]
            maquina = chave[3]

            periodo = obter_ou_criar_periodo(data, turno)

            grupo = obter_ou_criar_grupo(periodo, operador, maquina)

            for ordem in ordens_grupo:

                obter_ou_criar_odp(ordem, grupo, link)

        db.session.commit()

    except Exception:

# Aqui o rollback desfaz as alterações que ainda não forem confirmadas naquela transação
        db.session.rollback()

        raise