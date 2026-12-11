from sqlalchemy.orm import selectinload

from models import (PeriodoProducao, GrupoProducao, OrdemProducao, Pallet, Despacho)

def consultar_producao(data, turno):

    '''
    Consulta a produção de uma data e turno específico, em que,
    retorna uma linha por pallet e,
    ordens sem pallets também são incluídas
    '''

    caminho_pallets = (
        selectinload(PeriodoProducao.grupos)
        .selectinload(GrupoProducao.ordens)
        .selectinload(OrdemProducao.pallet)
    )

# Aqui o .options vai pegar a consulta feita em PeriodoProducao.query e organizar em blocos
    periodo = PeriodoProducao.query.options(

# Bloco 1: Carrega as pesagens
        caminho_pallets.selectinload(Pallet.pesagem),

# Bloco 2: Carrega os despachos
        caminho_pallets.selectinload(Pallet.despacho),

# Bloco 3: Carrega o hitórico
        caminho_pallets.selectinload(Pallet.historico)

# E então irá filtrar por data e turno e pegar o 1º resultado que encontrar quando requisitado
    ).filter_by(
        data = data,
        turno = turno
    ).first()

# Se ainda não houver esse período retorne uma lista vazia
    if not periodo:
        return []

    dados = []

# Aqui será feito um laço de repetição triplo, em que, 1º pegaremos e selecionaremos com o 1º for um grupo específico, depois nesse grupo pegaremos uma ordem específica, e então um pallet específico
    for grupo in periodo.grupos:
        for ordem in grupo.ordens:

            pallets = ordem.pallet or [None]

            for pallet in pallets:

# Aqui pegamos o valor da pesagem contido na tabela do periodo, se não tiver nada retorna vazio
                pesagem = pallet.pesagem if pallet else None

                despachos = []

                historico = []

                pesagem_dados = None

# Se houver pallet o despachos e o historico conterão dentro de si os seguintes dados
                if pallet:
                    despachos = [
                        {
                            "id": despacho.id,
                            "data": despacho.data.isoformat(),
                            "horario": despacho.data.strftime("%H:%M:%S"),
                            "status": despacho.status,
                            "cancelado_em": (
                                despacho.cancelado_em.isoformat()
                                if despacho.cancelado_em else None
                            ),
                            "perfil_id": despacho.perfil_id
                        }
                        for despacho in pallet.despacho
                    ]

                    historico = [{
                        "id": registro.id,
                        "acao": registro.acao,
                        "campo_alterado": registro.campo_alterado,
                        "valor_anterior": registro.valor_anterior,
                        "valor_novo": registro.valor_novo,
                        "criado_em": registro.criado_em.isoformat()
                        }
                        for registro in pallet.historico
                    ]

                if pesagem:

                    pesagem_dados = {
                        "peso_liquido": str(pesagem.peso_liquido) if pesagem and pesagem.peso_liquido is not None else None,
                        "peso_bruto": str(pesagem.peso_bruto) if pesagem and pesagem.peso_bruto is not None else None,
                        "peso_palete": str(pesagem.peso_palete) if pesagem and pesagem.peso_palete is not None else None,
                        "peso_total": str(pesagem.peso_total) if pesagem and pesagem.peso_total is not None else None,
                        "op_material": pesagem.op_material,
                        "op_tubete": pesagem.op_tubete
                    }

                registro = {
                    "grupo_id":grupo.id,
                    "operador": grupo.operador,
                    "maquina": grupo.maquina,
                    "meta": grupo.meta,

                    "ordem_id": ordem.id,
                    "pedido": ordem.pedido,
                    "odp": ordem.odp,
                    "cliente": ordem.cliente,
                    "padrao": ordem.padrao,
                    "filme": ordem.filme,
                    "peso_tubete": (
                        str(ordem.peso_tubete)
                        if ordem.peso_tubete is not None else None
                    ),
                    "observacoes": ordem.observacoes,
                    "identificador": ordem.identificador,

                    "pallet_id": pallet.id if pallet else None,
                    "numero_pallet": (pallet.numero_pallet if pallet else None),

                    "pesagem": pesagem_dados,
                    "despachos": despachos,
                    "historico": historico
                }

                dados.append(registro)

    return dados