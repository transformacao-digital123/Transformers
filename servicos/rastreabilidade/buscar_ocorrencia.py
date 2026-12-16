from models import OrdemProducao

def buscar_ocorrencia(pedido, odp, grupo_id, link_id):

    if pedido:

# Em ocorrencias limitamos a busca do pedido há um grupo e um link específicos
        ocorrencias = OrdemProducao.query.filter_by(
            pedido = str(pedido).strip(),
            grupo_id = grupo_id,
            link_utilizado_id = link_id
        ).all()

        if len(ocorrencias) > 1:
            raise ValueError("Mais de uma ocorrência encontrada pelo pedido")

        if len(ocorrencias) == 1:

            if ocorrencias[0].odp != str(odp).strip():
                raise ValueError (f"O pedido {pedido} já está associado a OdP"
                                  f"{ocorrencias[0].odp}, mas foi informado com a OdP {odp}")

            return ocorrencias[0]

    if odp:

# Em ocorrencias limitamos a busca da Od'P há um grupo e um link específicos
        ocorrencias = OrdemProducao.query.filter_by(
            odp = str(odp).strip(),
            grupo_id = grupo_id,
            link_utilizado_id = link_id
        ).all()

        if len(ocorrencias) > 1:
            raise ValueError("Mais de uma ocorrência encontrada pela OdP")

        if len(ocorrencias) == 1:
            return ocorrencias[0]

    return None