from extensions import db

class AssociacaoOdP(db.Model):
    __tablename__ = "associacoes_odp"

    id = db.Column(db.Integer, primary_key = True)

    odp = db.Column(db.String(20), nullable = False, unique = True)

    pedido = db.Column(db.String(20), nullable = True)