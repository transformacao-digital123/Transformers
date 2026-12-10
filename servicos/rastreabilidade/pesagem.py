from decimal import Decimal, InvalidOperation
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import (OrdemProducao, Pallet, PesagemProducao, HistoricoProducao)
from servicos.conversao.data import agora

def buscar_ordem_no_banco(identificador):

    ordens = OrdemProducao.query.filter_by(
        identificador = identificador
    ).all()

    if len(ordens) == 0:
        return None

    if len(ordens) > 1:
        raise ValueError(
            "Identificador associado a mais de uma ordem de produção"
        )

    return ordens[0]

def buscar_ou_criar_pallet(ordem, numero_pallet):

# procura o pallet existente, filtrando pela ordem e número do pallet
    pallet = Pallet.query.filter_by(
        ordem_id = ordem.id,
        numero_pallet = numero_pallet
    ).first()

# Aqui começa uma verificação, geralmente aplicada ao caso de acrescentar, se esse pallet já existir retornamos ele mesmo e seguimos o adicionando ao banco de dados
    if pallet is not None:
        return pallet

# Se não existir nós criamos um novo aqui
    novo_pallet = Pallet(
        ordem_id = ordem.id,
        numero_pallet = numero_pallet
    )

    db.session.add(novo_pallet)
    db.session.flush()

    return novo_pallet

def buscar_ou_criar_pesagem(pallet):

    pesagem = PesagemProducao.query.filter_by(
        pallet_id = pallet.id
    ).first()

    if pesagem is not None:
        return pesagem

    nova_pesagem = PesagemProducao(pallet_id = pallet.id)

    db.session.add(nova_pesagem)
    db.session.flush()

    return nova_pesagem

def converter_peso(valor, campo):

# Se o operador não preencher a pesagem retorna vazio
    if valor in (None, ""):
        return None

# Aqui transformamos o valor, caso esteja com vírgula (float), em Decimal, para assim evitar erros nas horas das operações
    try:
        peso = Decimal(str(valor).replace(",", "."))

# caso ocorra um erro inesperado na hora da conversão manda essa mensagem
    except InvalidOperation:
        raise ValueError(f"O campo {campo} possui um valor inválido")

    if not peso.is_finite():
        raise ValueError(f"O campo {campo} possui um valor inválido")

# Aqui impedimos que pesos negativos sejam acrescentados
    if peso < 0:
        raise ValueError(f"O campo {campo} não pode ser um valor negativo")

    if peso != peso.quantize(Decimal("0.01")):
        raise ValueError(f"O campo {campo} aceita no máximo 2 casas decimais")

# Aqui impede que a digitação ultrapasse o Nº de digitos
    if peso >= Decimal("100000000"):
        raise ValueError(f"O campo {campo} não pode ultrapassar 99.999.99,99")

    return peso

def converter_op(valor, campo):

    if valor in (None, ""):
        return None

# Aqui ela transforma as OP de textos em int
    try:
        numero = int(valor)
    
    except (ValueError, TypeError):
        raise ValueError(f"O campo {campo} possui um valor inválido")
    
    if numero < 0:
        raise ValueError(f"O campo {campo} deve ser maior que zero")
    
    return numero

def atualizar_pesagem_e_historico(pesagem, ordem, pallet, dados):

# Aqui foi feito um dicionário em que nele foi descrito 3 informações: 1º - A chave é o nome recebido pelo Javascript; 2º - O elemento da esquerda representa o atributo no modelo PostgreSQL; 3º - O da direita na tupla representa a função responsável pela conversão
    campos = {
        "peso_liquido": "peso_liquido",
        "peso_bruto": "peso_bruto",
        "peso_pallet": "peso_palete",
        "peso_total": "peso_total",
        "op_material": "op_material",
        "op_tubete": "op_tubete"
    }

    houve_alteracao = False

# Aqui ele busca a chave acao dentro do dicionário dados, se ele não achar ele seleciona pesagem
    acao = dados.get("acao") or "pesagem"

# Aqui é feito um laço de repetição do dicionário campos, nele campo já requere atributo e conversor
    for campo, atributo in campos.items():

        valor_recebido = dados.get(campo)

        if valor_recebido in (None, ""):

# Se valor_recebido estiver vazio ele interrompe o looping e pula pra próxima parte
            continue

# Aqui conversor chama a função que tiver sido requerida, caso em um dos loopings a requerida seja converter_peso é ela que sustitui o conversor e então manda seus parâmetros pra ele trabalhar
        novo_valor = valor_recebido

# O getattr permite acessar dinamicamente o atributo de um produto, ex: Caso o atributo seja peso_liquido, ele automaticamente faz pesagem.peso_liquido
        valor_anterior = getattr(pesagem, atributo)

# Se o valor antigo e o novo forem iguais sai do looping pra não poluir o histórico com informações desnecessárias ou repetidas
        if valor_anterior == novo_valor:
            continue

# O setattr altera o valor do atributo dinamicamente, ex: pesagem.peso_palete = novo_valor
        setattr(pesagem, atributo, novo_valor)

        historico = HistoricoProducao(
            ordem_id = ordem.id,
            pallet_id = pallet.id,
            acao = acao,
            campo_alterado = atributo,
            valor_anterior = (str(valor_anterior)
                              if valor_anterior is not None
                              else None),
            valor_novo = str(novo_valor)
        )

        db.session.add(historico)

        houve_alteracao = True

    return houve_alteracao

def consultar_historico_pallet(pallet_id):

    historico = HistoricoProducao.query.filter_by(pallet_id = pallet_id).order_by(
        HistoricoProducao.criado_em.asc(),
        HistoricoProducao.id.asc()).all()

    return historico

def registrar_pesagem_no_banco(dados):

    acoes_validas = [
        "pesagem",
        "atualizacao",
        "cancelar",
        "ajuste",
        "retrabalho"
    ]

    identificador = dados.get("identificador")
    numero_pallet = dados.get("numero_pallet")
    acao = dados.get("acao") or "pesagem"

    if not identificador:
        raise ValueError("Identificador não encontrado")

    if not numero_pallet:
        raise ValueError("Número do pallet não encontrado")

    if acao not in acoes_validas:
        raise ValueError("Ação inválida")

    campos_pesagem = [
        "peso_liquido",
        "peso_bruto",
        "peso_pallet",
        "peso_total",
        "op_material",
        "op_tubete"
    ]

# Aqui é feito uma verificação,se todos os campos de campos_pesagem retornar vazio e devolve a mensagem interrompendo o fluxo, se não apenas segue pra próxima etapa
    if not any(dados.get(campo) not in (None, "")
        for campo in campos_pesagem):
        raise ValueError("Nenhum dado de pesagem informado")

# Aqui fazemos uma verificação de garantia, nós passaremos os dados por outra verificação pra garantir que eles são válidos
# Aqui guardaremos em dados_validos uma cópia do dicionário dados
    dados_validados = dados.copy()

# Cria um dicionário dos conversores, aqui é bom destacar que a função não tem tupla pois não queremos executar a função, mas sim no laço de repetição que ele cairá no parâmetro conversor
    conversores = {
        "peso_liquido": converter_peso,
        "peso_bruto": converter_peso,
        "peso_pallet": converter_peso,
        "peso_total": converter_peso,
        "op_material": converter_op,
        "op_tubete": converter_op
    }

# Aqui será feito um laço de repetição, em que, por exemplo, campo = "peso_bruto" e conversor = converter_peso
    for campo, conversor in conversores.items():

# Aqui é extraído o valor correspondente do campo atual, por exmeplo, se peso_bruto = 125.50, o valor desse campo será extráido, se estiver vazia retorna None
        valor = dados_validados.get(campo)

# Caso algum dos campos retorne vazia...
        if valor not in (None, ""):

# Acessa o campo correspondente no dicionário e executa a conversão e ao final inserindo os valores dentro de dados_validados, que logo será enviado a função que trabalha com o histórico
            dados_validados[campo] =  conversor(valor, campo)

    try:

# Aqui é feita a busca da OdP pelo identific\dor
        ordem = buscar_ordem_no_banco(identificador)

        if ordem is None:
            raise ValueError("Ordem de produção não encontrada")

        try:

# Aqui é transformado o número do pallet em int por garantia
            numero_pallet = int(numero_pallet)

        except(ValueError, TypeError):
            raise ValueError("Número do pallet inválido")

        if numero_pallet <= 0:
            raise ValueError("Número do pallet deve ser positivo")

# Aqui é feita a busca pelo pallet pela odp que buscamos antes e o númeo do pallet que acabamos de verificar e converter
        pallet = buscar_ou_criar_pallet(ordem, numero_pallet)

# Busca os valores da pesagem usando associada ao pallet
        pesagem = buscar_ou_criar_pesagem(pallet)

# Aqui obtém o resultado se houve ou não alteração através da função abaixo
        houve_alteracao = atualizar_pesagem_e_historico(pesagem, ordem, pallet, dados_validados)

# Aqui é feito o salvamento e o envio definitivo das alterações ao PostgreSQL
        db.session.commit()

# Aqui são devolvidas as informações a rota que o chamar
        return {
            "sucesso": True,
            "mensagem": (
                "Pesagem registrada com sucesso"
                if houve_alteracao
                else "Nenhuma alteração necessária"
            ),
            "ordem_id": ordem.id,
            "pallet_id": pallet.id,
            "pesagem_id": pesagem.id,
            "acao": acao
        }

    except Exception:
        db.session.rollback()
        raise