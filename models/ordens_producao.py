from extensions import db

class OrdemProducao(db.Model):

    __tablename__ = "ordens_producao"

    id = db.Column(db.Integer, primary_key = True)

# Aqui é string devido a / ou - da OdP

    pedido = db.Column(db.String(20), nullable = True)

    odp = db.Column(db.String(20), nullable = True)

    cliente = db.Column(db.String(255), nullable = False)

    padrao = db.Column(db.String(60), nullable = False)

    filme = db.Column(db.String(40), nullable = False)

    peso_tubete = db.Column(db.Numeric(10,2), nullable = True)

    observacoes = db.Column(db.Text, nullable = True)

# Identificador 
    chave_origem = db.Column(db.String(36), nullable = False, unique = True)

# Identificador da ocorrência por meio do QRcode, representando todas as OdP ligadas aquele QR, independente de quantos pallets aja
    identificador = db.Column(db.String(30), nullable = False)

# Aqui o relacionamento é de N:1 em que um grupo pode possui várias ocorrências, mas 1 ocorrência (Identificador do QRcode) só pertence a um grupo
    grupo_id = db.Column(db.Integer, db.ForeignKey("grupos_producao.id"), nullable = False)

    grupo = db.relationship("GrupoProducao", back_populates = "ordens")

    link_utilizado_id = db.Column(db.Integer, db.ForeignKey("links_utilizados.id", name = "fk_ordens_producao_link_utilizado"), nullable = False)

    link_utilizado = db.relationship("LinkUtilizado", back_populates = "ordens")

# Aqui a relaçã é de 1:N pois um pallet faz referência a uma única odp, já uma odp pode possui vários pallets
    pallet = db.relationship("Pallet", back_populates = "ordem")

    historico = db.relationship("HistoricoProducao", back_populates = "ordem")

    __table_args__ = (db.UniqueConstraint("link_utilizado_id", "grupo_id", "odp", name = "uq_ordem_link_grupo_odp"),

# Aqui 1º vem o índice (cujo nome em extenso serve pra ser puxado quando necessário), depois as colunas indexadas, depois a regra de unicidade (caso ocorra pela 2º vez a mesma combinação de colunas dará um IntegrityError) e por fim o último é um filtro (recurso disponibilizado pelo PostgreSQL) que torna o índice parcial, ou seja, ele só aplica a regra de unicidade quando pedido estiver preenchido e odp vazia, caso contrário, usará a regra aí de cima
                      db.Index("uq_ordem_link_grupo_pedido_sem_odp", "link_utilizado_id", "grupo_id", "pedido", unique = True, postgresql_where = db.text("pedido IS NOT NULL AND odp IS NULL")),)