from models import OrdemProducao

def buscar_ocorrencia(pedido, odp, grupo_id, link_id):

# Aqui é feito uma verificação se ele não for vazio e caso, após elminar os espaços vazios com o .strip(), ainda reste valor, ele retorna True pra essa condição, então apenas é tirado os espaços vazios do valor oficial e assim ele é retornado, caso contrário retorna None
    pedido = str(pedido).strip() if pedido is not None and str(pedido).strip() else None
    odp = str(odp).strip() if odp is not None and str(odp).strip() else None

    if not pedido and not odp:
        raise ValueError("É necessário informar um pedido ou uma OdP para realizar a busca")

    consulta = OrdemProducao.query.filter_by(grupo_id = grupo_id, link_utilizado_id = link_id)

    if odp:

# Em ocorrencias limitamos a busca da OdP pelo banco
        ocorrencias = consulta.filter_by(odp = odp).all()

        if len(ocorrencias) > 1:
            raise ValueError(f"Mais de uma ocorrência encontrada pela OdP {odp}")

        if len(ocorrencias) == 1:

            existente = ocorrencias[0]

# Aqui faz uma compração do pedido recebido pela função com o que está no banco e depois mais outra comparação pra ver se um é diferente do outro
            if pedido and existente.pedido and existente.pedido != pedido:
                raise ValueError(f"A OdP {odp} já está associada ao pedido "
                                 f"{existente.pedido}, mas foi informada "
                                 f"com o pedido {pedido}")

            return existente

    elif pedido:

# Em ocorrencias limitamos a busca do pedido há um grupo e um link específicos
        ocorrencias = consulta.filter_by(pedido = pedido, odp = None).all()

        if len(ocorrencias) > 1:
            raise ValueError(f"Mais de uma ocorrência encontrada pelo pedido {pedido}")

        if len(ocorrencias) == 1:

            existente = ocorrencias[0]

            return existente

    return None