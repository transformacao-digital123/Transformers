from models import OrdemProducao

def buscar_ocorrencia(pedido, odp, grupo_id, link_id):

# Aqui é feito uma verificação se ele não for vazio e caso, após elminar os espaços vazios com o .strip(), ainda reste valor, ele retorna True pra essa condição, então apenas é tirado os espaços vazios do valor oficial e assim ele é retornado, caso contrário retorna None
    pedido = str(pedido).strip() if pedido is not None and str(pedido).strip() else None
    odp = str(odp).strip() if odp is not None and str(odp).strip() else None

    if not pedido and not odp:
        raise ValueError("É necessário informar um pedido ou uma OdP para realizar a busca")

    if pedido:

# Em ocorrencias limitamos a busca do pedido há um grupo e um link específicos
        ocorrencias = OrdemProducao.query.filter_by(
            pedido = pedido,
            grupo_id = grupo_id,
            link_utilizado_id = link_id
        ).all()

        if len(ocorrencias) > 1:
            raise ValueError("Mais de uma ocorrência encontrada pelo pedido")

        if len(ocorrencias) == 1:

# Aqui faz uma compração da OdP recebida pela função com a que está no banco
            if odp and ocorrencias[0].odp != odp:
                raise ValueError (f"O pedido {pedido} já está associado a OdP "
                                  f"{ocorrencias[0].odp}, mas foi informado com a OdP {odp}")

            return ocorrencias[0]

    if odp:

# Em ocorrencias limitamos a busca da Od'P há um grupo e um link específicos
        ocorrencias = OrdemProducao.query.filter_by(
            odp = odp,
            grupo_id = grupo_id,
            link_utilizado_id = link_id
        ).all()

        if len(ocorrencias) > 1:
            raise ValueError("Mais de uma ocorrência encontrada pela OdP")

        if len(ocorrencias) == 1:

# Aqui faz uma compração do pedido recebido pela função com o que está no banco
            if pedido and ocorrencias[0].pedido != pedido:
                raise ValueError(f"A OdP {odp} já está associada ao pedido "
                                 f"{ocorrencias[0].pedido}, mas foi informada "
                                 f"com o pedido {pedido}")

            return ocorrencias[0]

    return None