from datetime import datetime
from flask_login import UserMixin
from app import db

class Usuario(UserMixin, db.Model):
    __tablename__ = 'usuarios'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    correo = db.Column(db.String(100), unique=True, nullable=False)
    telefono = db.Column(db.String(20), nullable=False)
    direccion = db.Column(db.String(150))
    rol = db.Column(db.Enum('cliente', 'admin'), default='cliente')
    contrasena = db.Column(db.String(255), nullable=False)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

    # Relaciones
    pedidos = db.relationship('Pedido', backref='usuario', lazy=True)
    ventas = db.relationship('Venta', backref='usuario', lazy=True)

    def __repr__(self):
        return f"<Usuario {self.nombre} ({self.rol})>"


# ========================================
# MODELO: PRODUCTO
# ========================================
class Producto(db.Model):
    __tablename__ = 'productos'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    descripcion = db.Column(db.Text)
    precio = db.Column(db.Numeric(10, 2), nullable=False)
    stock = db.Column(db.Integer, default=0)
    imagen = db.Column(db.String(255))
    destacado = db.Column(db.Boolean, default=False)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

    # Relaciones
    detalles_pedido = db.relationship('DetallePedido', back_populates='producto', lazy=True)
    detalle_ventas = db.relationship('DetalleVenta', backref='producto', lazy=True)


    def __repr__(self):
        return f"<Producto {self.nombre} - ${self.precio}>"


# ========================================
# MODELO: PEDIDO
# ========================================
class Pedido(db.Model):
    __tablename__ = 'pedidos'

    id = db.Column(db.Integer, primary_key=True)
    id_usuario = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    fecha_pedido = db.Column(db.DateTime, default=datetime.utcnow)
    estado = db.Column(db.Enum('pendiente', 'procesando', 'entregado', 'cancelado'), default='pendiente')
    total = db.Column(db.Numeric(10, 2), default=0)

     # ✅ Relación con DetallePedido
    detalles = db.relationship(
        'DetallePedido',
        backref='pedido',
        lazy='joined',              # Carga los detalles junto con el pedido
        cascade='all, delete-orphan'
    )
    
    def __repr__(self):
        return f"<Pedido {self.id} - Estado: {self.estado}>"


# ========================================
# MODELO: DETALLE_PEDIDO
# ========================================
class DetallePedido(db.Model):
    __tablename__ = 'detalle_pedido'

    id = db.Column(db.Integer, primary_key=True)
    id_pedido = db.Column(db.Integer, db.ForeignKey('pedidos.id'), nullable=False)
    id_producto = db.Column(db.Integer, db.ForeignKey('productos.id'), nullable=False)
    cantidad = db.Column(db.Integer, nullable=False)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)

    producto = db.relationship('Producto', back_populates='detalles_pedido')
    def __repr__(self):
        return f"<DetallePedido Pedido:{self.id_pedido} Producto:{self.id_producto}>"


# ========================================
# MODELO: VENTA
# ========================================
class Venta(db.Model):
    __tablename__ = 'ventas'

    id = db.Column(db.Integer, primary_key=True)
    id_usuario = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False)
    fecha_venta = db.Column(db.DateTime, default=datetime.utcnow)
    total = db.Column(db.Numeric(10, 2), nullable=False)

    # Relaciones
    detalles = db.relationship('DetalleVenta', backref='venta', lazy=True)

    def __repr__(self):
        return f"<Venta {self.id} - Total: {self.total}>"


# ========================================
# MODELO: DETALLE_VENTA
# ========================================
class DetalleVenta(db.Model):
    __tablename__ = 'detalle_venta'

    id = db.Column(db.Integer, primary_key=True)
    id_venta = db.Column(db.Integer, db.ForeignKey('ventas.id'), nullable=False)
    id_producto = db.Column(db.Integer, db.ForeignKey('productos.id'), nullable=False)
    cantidad = db.Column(db.Integer, nullable=False)
    precio_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)

    def __repr__(self):
        return f"<DetalleVenta Venta:{self.id_venta} Producto:{self.id_producto}>"


# ========================================
# MODELO: GASTO
# ========================================
class Gasto(db.Model):
    __tablename__ = 'gastos'

    id = db.Column(db.Integer, primary_key=True)
    descripcion = db.Column(db.String(150), nullable=False)
    monto = db.Column(db.Numeric(10, 2), nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Gasto {self.descripcion} - ${self.monto}>"
