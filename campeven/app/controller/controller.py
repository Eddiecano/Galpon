from datetime import date, datetime, timedelta
import os
from flask import render_template, request, redirect, send_from_directory, url_for, flash, jsonify
from flask_login import login_user, logout_user, current_user, login_required
from werkzeug.security import check_password_hash, generate_password_hash
from sqlalchemy import func
from app.models.model import DetallePedido, DetalleVenta, Gasto, Usuario, Producto, Pedido, Venta
from app import db, login_manager
from werkzeug.utils import secure_filename
from sqlalchemy.orm import joinedload


# ==========================================================
# 🔹 CARGA DE USUARIO PARA LOGIN MANAGER
# ==========================================================
@login_manager.user_loader
def load_user(user_id):
    return Usuario.query.get(int(user_id))


# ==========================================================
# 🔹 FUNCIÓN QUE REGISTRA TODAS LAS RUTAS
# ==========================================================
def register_routes(app):
   
   
    UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads', 'productos')
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

    
    # ======================================================
    # 🖼️ RUTA PARA SERVIR IMÁGENES DE PRODUCTOS
    # ======================================================
    @app.route('/uploads/productos/<filename>')
    def serve_product_image(filename):
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
    # ======================================================
    # 🏠 PÁGINA PRINCIPAL
    # ======================================================
    @app.route('/')
    def index():
        return redirect(url_for('login'))

    # ======================================================
    # 🔐 LOGIN
    # ======================================================
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            correo = request.form['email']
            contrasena = request.form['contrasena']
            usuario = Usuario.query.filter_by(correo=correo).first()

            if usuario and check_password_hash(usuario.contrasena, contrasena):
                login_user(usuario)
                flash('Inicio de sesión exitoso', 'success')

                if usuario.rol == 'admin':
                    return redirect(url_for('panel_admin'))
                else:
                    return redirect(url_for('panel_usuario'))
            else:
                flash('Correo o contraseña incorrectos', 'danger')

        return render_template('auth/login.html')

    # ======================================================
    # 🧾 REGISTRO DE NUEVO USUARIO
    # ======================================================
    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            nombre = request.form['nombre']
            correo = request.form['correo']
            telefono = request.form['telefono']
            direccion = request.form['direccion']
            contrasena = request.form['contrasena']

            existente = Usuario.query.filter_by(correo=correo).first()
            if existente:
                flash('El correo ya está registrado', 'danger')
                return redirect(url_for('register'))

            nuevo_usuario = Usuario(
                nombre=nombre,
                correo=correo,
                telefono=telefono,
                direccion=direccion,
                contrasena=generate_password_hash(contrasena),
            )
            db.session.add(nuevo_usuario)
            db.session.commit()
            flash('Registro exitoso. Ahora puedes iniciar sesión', 'success')
            return redirect(url_for('login'))

        return render_template('auth/register.html')

    # ======================================================
    # 🚪 LOGOUT
    # ======================================================
    @app.route('/logout')
    @login_required
    def logout():
        logout_user()
        flash('Sesión cerrada correctamente', 'info')
        return redirect(url_for('login'))

    # ======================================================
    # 🛍️ PANEL DE USUARIO
    # ======================================================
    @app.route('/usuario')
    @login_required
    def panel_usuario():
        productos_destacados = Producto.query.filter_by(destacado=True).limit(4).all()
        productos = Producto.query.all()
        return render_template(
            'usuario/dashboard.html',
            usuario=current_user,
            productos_destacados=productos_destacados,
            productos=productos
        )

    # ======================================================
    # 🔎 BÚSQUEDA AJAX DE PRODUCTOS
    # ======================================================
    
    @app.route('/buscar_producto')
    @login_required
    def buscar_producto():
        nombre = request.args.get('nombre', '').strip()
        productos = Producto.query.filter(Producto.nombre.ilike(f"%{nombre}%")).all()

        resultados = []
        for p in productos:
            imagen_url = (
                url_for('static', filename=f'uploads/productos/{p.imagen}')
                if p.imagen else ''
            )

            resultados.append({
                'id': p.id,
                'nombre': p.nombre,
                'descripcion': p.descripcion or '',
                'precio': float(p.precio),
                'imagen': imagen_url  # se genera la URL limpia aquí
            })

        return jsonify(resultados)

    # ======================================================
    # 📦 PEDIDOS DE USUARIO
    # ======================================================
    @app.route('/usuario/pedidos', endpoint='usuario.pedidos')
    @login_required
    def pedidos_usuario():
        pedidos = (
            Pedido.query
            .options(joinedload(Pedido.detalles).joinedload(DetallePedido.producto))
            .filter_by(id_usuario=current_user.id)
            .order_by(Pedido.fecha_pedido.desc())
            .all()
        )
        return render_template('usuario/pedidos.html', usuario=current_user, pedidos=pedidos)
    @app.route('/crear_pedido/<int:producto_id>', methods=['POST'])
    @login_required
    def crear_pedido_usuario(producto_id):
        """Permite al usuario crear un pedido rápido de un solo producto."""
        try:
            producto = Producto.query.get_or_404(producto_id)

            # Crear nuevo pedido
            pedido = Pedido(
                id_usuario=current_user.id,
                total=producto.precio,
                estado='pendiente',
                fecha_pedido=datetime.now()
            )
            db.session.add(pedido)
            db.session.flush()

            # Agregar detalle del pedido
            detalle = DetallePedido(
                id_pedido=pedido.id,
                id_producto=producto.id,
                cantidad=1,
                subtotal=producto.precio
            )
            db.session.add(detalle)
            db.session.commit()

            return jsonify({
                'success': True,
                'mensaje': f'Pedido creado correctamente para {producto.nombre}'
            })

        except Exception as e:
            db.session.rollback()
            print('❌ Error al crear pedido:', e)
            return jsonify({
                'success': False,
                'mensaje': 'Error al crear el pedido'
            }), 500
        
    # ======================================================
    # 📋 DETALLE DE PEDIDO (vista de usuario)
    # ======================================================
    @app.route('/detalle_pedido/<int:id>')
    @login_required
    def detalle_pedido(id):
        # Buscar el pedido
        pedido = Pedido.query.get_or_404(id)

        # Verificar que el pedido pertenece al usuario actual
        if pedido.id_usuario != current_user.id and current_user.rol != 'admin':
            flash("No tienes permiso para ver este pedido.", "danger")
            return redirect(url_for('pedidos_usuario'))

        # Cargar detalles asociados
        detalles = DetallePedido.query.filter_by(id_pedido=id).all()

        return render_template('usuario/detalle_pedido.html', pedido=pedido, detalles=detalles)
    @app.route('/cancelar_pedido/<int:id>', methods=['POST'])
    @login_required
    def cancelar_pedido(id):
        """Permite al usuario cancelar su propio pedido si está pendiente."""
        try:
            pedido = Pedido.query.get_or_404(id)

            # Verifica que el pedido pertenece al usuario actual
            if pedido.id_usuario != current_user.id:
                return jsonify({'success': False, 'mensaje': 'No tienes permiso para cancelar este pedido.'}), 403

            # Solo se pueden cancelar pedidos pendientes
            if pedido.estado != 'pendiente':
                return jsonify({'success': False, 'mensaje': 'Solo los pedidos pendientes pueden cancelarse.'}), 400

            pedido.estado = 'cancelado'
            db.session.commit()

            return jsonify({'success': True, 'mensaje': 'Pedido cancelado correctamente.'})

        except Exception as e:
            db.session.rollback()
            print(f"❌ Error al cancelar pedido: {e}")
            return jsonify({'success': False, 'mensaje': 'Error al cancelar el pedido.'}), 500
    # ======================================================
    # 👑 PANEL ADMINISTRADOR (Dashboard)
    # ======================================================
    @app.route('/admin', endpoint='panel_admin')
    @login_required
    def dashboard_admin():
        if current_user.rol != 'admin':
            flash('No tienes permisos para acceder al panel de administrador', 'danger')
            return redirect(url_for('panel_usuario'))

        total_productos = Producto.query.count()
        total_usuarios = Usuario.query.count()
        total_pedidos = Pedido.query.count()
        total_ganancias = db.session.query(func.sum(Pedido.total)).scalar() or 0
        ultimos_pedidos = Pedido.query.order_by(Pedido.fecha_pedido.desc()).limit(5).all()

        return render_template(
            'admin/dashboard.html',
            current_user=current_user,
            total_productos=total_productos,
            total_usuarios=total_usuarios,
            total_pedidos=total_pedidos,
            total_ganancias=total_ganancias,
            ultimos_pedidos=ultimos_pedidos
        )

    # ======================================================
    # 🧺 GESTIÓN DE PRODUCTOS
    # ======================================================
    @app.route('/admin/productos')
    @login_required
    def productos_admin():
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
        productos = Producto.query.all()
        return render_template('admin/productos/productos.html', productos=productos)

    @app.route('/admin/productos/crear', methods=['POST'])
    @login_required
    def crear_producto():
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))

        nombre = request.form.get('nombre')
        precio = float(request.form.get('precio', 0))
        descripcion = request.form.get('descripcion')
        stock = int(request.form.get('stock', 0))
        destacado = 'destacado' in request.form

    
        imagen_file = request.files.get('imagen')
        imagen_path = None
        if imagen_file and imagen_file.filename:
            filename = secure_filename(imagen_file.filename)
            imagen_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            imagen_filename = filename  

    
        nuevo_producto = Producto(
            nombre=nombre,
            precio=precio,
            descripcion=descripcion,
            stock=stock,
            imagen=imagen_filename,  
            destacado=destacado
        )
        db.session.add(nuevo_producto)
        db.session.commit()
        flash('✅ Producto creado correctamente', 'success')
        return redirect(url_for('productos_admin'))


# ======================================================
# 🟨 EDITAR PRODUCTO
# ======================================================
    @app.route('/admin/productos/editar/<int:id>', methods=['POST'])
    @login_required
    def editar_producto(id):
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))

        producto = Producto.query.get_or_404(id)
        producto.nombre = request.form.get('nombre')
        producto.precio = float(request.form.get('precio', 0))
        producto.descripcion = request.form.get('descripcion')
        producto.stock = int(request.form.get('stock', producto.stock))
        producto.destacado = 'destacado' in request.form

    # 📸 Si se sube una nueva imagen, reemplazar la anterior
        imagen_file = request.files.get('imagen')
        if imagen_file and imagen_file.filename:
            filename = secure_filename(imagen_file.filename)
            path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            imagen_file.save(path)
            producto.imagen = filename 

        db.session.commit()
        flash('✏️ Producto actualizado correctamente', 'success')
        return redirect(url_for('productos_admin'))


# ======================================================
# 🗑️ ELIMINAR PRODUCTO
# ======================================================
    @app.route('/admin/productos/eliminar/<int:id>', methods=['POST'])
    @login_required
    def eliminar_producto(id):
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))

        producto = Producto.query.get_or_404(id)

    # 🧹 Eliminar imagen del servidor si existe
        if producto.imagen:
            file_path = producto.imagen.strip('/')
            if os.path.exists(file_path):
                os.remove(file_path)

        db.session.delete(producto)
        db.session.commit()
        flash('🗑️ Producto eliminado correctamente', 'info')
        return redirect(url_for('productos_admin'))
    # ======================================================
    # 👥 GESTIÓN DE USUARIOS
    # ======================================================
    @app.route('/admin/usuarios')
    @login_required
    def usuarios_admin():
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
        usuarios = Usuario.query.all()
        return render_template('admin/usuarios/usuarios.html', usuarios=usuarios)

    @app.route('/admin/usuarios/crear', methods=['POST'])
    @login_required
    def crear_usuario():
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        try:
            nombre = request.form['nombre']
            correo = request.form['correo']
            telefono = request.form['telefono']
            direccion = request.form['direccion']
            contrasena = request.form['contrasena']
            rol = request.form['rol']
        
            # Verificar si el correo ya existe
            usuario_existente = Usuario.query.filter_by(correo=correo).first()
            if usuario_existente:
                flash('El correo ya está registrado', 'error')
                return redirect(url_for('usuarios_admin'))
        
            # Crear nuevo usuario
            nuevo_usuario = Usuario(
                nombre=nombre,
                correo=correo,
                telefono=telefono,
                direccion=direccion,
                contrasena=generate_password_hash(contrasena),
                rol=rol
            )
        
            db.session.add(nuevo_usuario)
            db.session.commit()
            flash('Usuario creado correctamente', 'success')
        
        except Exception as e:
            db.session.rollback()
            flash('Error al crear el usuario: ' + str(e), 'error')
    
        return redirect(url_for('usuarios_admin'))

    @app.route('/admin/usuarios/editar/<int:id>', methods=['POST'])
    @login_required
    def editar_usuario(id):
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        try:
            usuario = Usuario.query.get_or_404(id)
            nombre = request.form['nombre']
            correo = request.form['correo']
            telefono = request.form['telefono']
            direccion = request.form['direccion']
            rol = request.form['rol']
        
            # Verificar si el correo ya existe en otro usuario
            usuario_existente = Usuario.query.filter(Usuario.correo == correo, Usuario.id != id).first()
            if usuario_existente:
                flash('El correo ya está registrado por otro usuario', 'error')
                return redirect(url_for('usuarios_admin'))
        
            # Actualizar datos
            usuario.nombre = nombre
            usuario.correo = correo
            usuario.telefono = telefono
            usuario.direccion = direccion
            usuario.rol = rol
        
            # Actualizar contraseña si se proporcionó una nueva
            if 'contrasena' in request.form and request.form['contrasena']:
                usuario.contrasena = generate_password_hash(request.form['contrasena'])
        
            db.session.commit()
            flash('Usuario actualizado correctamente', 'success')
        
        except Exception as e:
            db.session.rollback()
            flash('Error al actualizar el usuario: ' + str(e), 'error')
    
        return redirect(url_for('usuarios_admin'))

    @app.route('/admin/usuarios/eliminar/<int:id>', methods=['POST'])
    @login_required
    def eliminar_usuario(id):
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        # Evitar que el admin se elimine a sí mismo
        if id == current_user.id:
            flash('No puedes eliminar tu propio usuario', 'error')
            return redirect(url_for('usuarios_admin'))
    
        usuario = Usuario.query.get_or_404(id)
    
        try:
            # Verificar si el usuario tiene pedidos o ventas asociadas
            if usuario.pedidos or usuario.ventas:
                flash('No se puede eliminar el usuario porque tiene pedidos o ventas asociadas', 'error')
                return redirect(url_for('usuarios_admin'))
            
            db.session.delete(usuario)
            db.session.commit()
            flash('Usuario eliminado correctamente', 'info')
        except Exception as e:
            db.session.rollback()
            flash('Error al eliminar el usuario: ' + str(e), 'error')
    
        return redirect(url_for('usuarios_admin'))

    @app.route('/admin/usuarios/filtro')
    @login_required
    def filtrar_usuarios():
        if current_user.rol != 'admin':
            return jsonify([])
    
        nombre = request.args.get('nombre', '')
        correo = request.args.get('correo', '')
        rol = request.args.get('rol', '')
    
        query = Usuario.query
    
        if nombre:
            query = query.filter(Usuario.nombre.ilike(f'%{nombre}%'))
        if correo:
            query = query.filter(Usuario.correo.ilike(f'%{correo}%'))
        if rol:
            query = query.filter(Usuario.rol == rol)
    
        usuarios = query.all()
    
        usuarios_data = []
        for usuario in usuarios:
            usuarios_data.append({
                'id': usuario.id,
                'nombre': usuario.nombre,
                'correo': usuario.correo,
                'telefono': usuario.telefono,
                'direccion': usuario.direccion,
                'rol': usuario.rol,
                'fecha_registro': usuario.fecha_registro.strftime('%d/%m/%Y %H:%M') if usuario.fecha_registro else 'N/A'
            })
    
        return jsonify(usuarios_data)
    # ======================================================
    # 🧾 GESTIÓN DE PEDIDOS (CRUD COMPLETO)
    # ======================================================
    @app.route('/admin/pedidos')
    @login_required
    def pedidos_admin():
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))

        hoy = date.today()
        pedidos = Pedido.query.filter(db.func.date(Pedido.fecha_pedido) == hoy).order_by(Pedido.fecha_pedido.desc()).all()
        usuarios = Usuario.query.all()
        productos = Producto.query.all()

        return render_template(
            'admin/pedidos/pedidos.html',
            pedidos=pedidos,
            usuarios=usuarios,
            productos=productos
        )

# =====================================================
# 🟦 API: Filtro dinámico AJAX
# =====================================================
    @app.route("/pedidos/filtro")
    def filtro_pedidos():
        """Filtra pedidos por fecha y cliente, devuelve JSON para AJAX."""
        fecha_inicio = request.args.get("fecha_inicio")
        fecha_fin = request.args.get("fecha_fin")
        usuario_id = request.args.get("usuario_id")

    # Consulta base
        query = Pedido.query

    # 🗓️ Filtro por rango de fechas
        if fecha_inicio:
            try:
                fecha_inicio_dt = datetime.strptime(fecha_inicio, "%Y-%m-%d")
                query = query.filter(Pedido.fecha_pedido >= fecha_inicio_dt)
            except ValueError:
                pass

        if fecha_fin:
            try:
                # sumar 1 día para incluir pedidos del mismo día
                fecha_fin_dt = datetime.strptime(fecha_fin, "%Y-%m-%d")
                fecha_fin_dt = fecha_fin_dt.replace(hour=23, minute=59, second=59)
                query = query.filter(Pedido.fecha_pedido <= fecha_fin_dt)
            except ValueError:
                pass

    # 👤 Filtro por cliente
        if usuario_id:
            query = query.filter(Pedido.id_usuario == usuario_id)

    # 🧾 Orden descendente
        pedidos = query.order_by(Pedido.fecha_pedido.desc()).all()

    # 📦 Convertir a JSON para el frontend
        resultado = []
        for p in pedidos:
            resultado.append({
                "id": p.id,
                "cliente": p.usuario.nombre if p.usuario else "N/A",
                "fecha": p.fecha_pedido.strftime("%d/%m/%Y %H:%M"),
                "total": float(p.total or 0),
                "estado": p.estado
            })

        return jsonify(resultado)
    @app.route('/admin/pedidos/nuevo', methods=['POST'], endpoint='crear_pedido')
    @login_required
    def crear_pedido():
        if current_user.rol != 'admin':
            flash('No tienes permisos para crear pedidos', 'danger')
            return redirect(url_for('pedidos_admin'))

        id_usuario = int(request.form['usuario_id'])
        id_producto = int(request.form['producto_id'])
        cantidad = int(request.form['cantidad'])
        estado = request.form['estado']

        producto = Producto.query.get_or_404(id_producto)
        subtotal = producto.precio * cantidad

    # Crear pedido
        pedido = Pedido(id_usuario=id_usuario, total=subtotal, estado=estado)
        db.session.add(pedido)
        db.session.commit()  # necesario para obtener el ID del pedido

    # Crear detalle
        detalle = DetallePedido(
            id_pedido=pedido.id,
            id_producto=id_producto,
            cantidad=cantidad,
            subtotal=subtotal
        )
        db.session.add(detalle)
        db.session.commit()

        flash('Pedido creado correctamente', 'success')
        return redirect(url_for('pedidos_admin'))
    
    @app.route('/admin/pedidos/editar/<int:pedido_id>', methods=['POST'], endpoint='editar_pedido')
    @login_required
    def editar_pedido(pedido_id):
        pedido = Pedido.query.get_or_404(pedido_id)

        pedido.usuario_id = int(request.form['usuario_id'])
        pedido.estado = request.form['estado']

        db.session.commit()
        flash('Pedido actualizado correctamente', 'success')
        return redirect(url_for('pedidos_admin'))
    

    @app.route('/admin/pedidos/eliminar/<int:pedido_id>', methods=['POST', 'GET'], endpoint='eliminar_pedido')
    @login_required
    def eliminar_pedido(pedido_id):
        pedido = Pedido.query.get_or_404(pedido_id)
        db.session.delete(pedido)
        db.session.commit()
        flash('Pedido eliminado correctamente', 'success')
        return redirect(url_for('pedidos_admin'))
    



    @app.route('/admin/ventas')
    @login_required
    def ventas_admin():
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        # Obtener todas las ventas con información del usuario
        ventas = Venta.query.join(Usuario).order_by(Venta.fecha_venta.desc()).all()
    
        # Calcular estadísticas
        total_ventas = sum(venta.total for venta in ventas)
    
        # Ventas del mes actual
        inicio_mes = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        ventas_mes = Venta.query.filter(Venta.fecha_venta >= inicio_mes).all()
        total_ventas_mes = sum(venta.total for venta in ventas_mes)
    
        # Ventas de hoy
        inicio_hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        ventas_hoy = Venta.query.filter(Venta.fecha_venta >= inicio_hoy).count()
    
        # Ticket promedio
        promedio_venta = Venta.query.with_entities(func.avg(Venta.total)).scalar() or 0
    
        # Clientes activos (que han comprado)
        clientes_activos = db.session.query(func.count(func.distinct(Venta.id_usuario))).scalar()
    
        # Obtener gastos para la vista unificada
        gastos = Gasto.query.order_by(Gasto.fecha.desc()).all()
        total_gastos = sum(gasto.monto for gasto in gastos)
    
        # Obtener usuarios y productos para los formularios
        usuarios = Usuario.query.all()
        productos = Producto.query.all()
    
        return render_template('admin/ventas/ventas.html', 
                         ventas=ventas,
                         gastos=gastos,
                         total_ventas=total_ventas,
                         total_ventas_mes=total_ventas_mes,
                         ventas_hoy=ventas_hoy,
                         promedio_venta=promedio_venta,
                         clientes_activos=clientes_activos,
                         total_gastos=total_gastos,
                         usuarios=usuarios,
                         productos=productos)

# ========================================
# RUTAS PARA VENTAS - CRUD COMPLETO
# ========================================

    @app.route('/admin/ventas/crear', methods=['POST'])
    @login_required
    def crear_venta():
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        try:
            usuario_id = request.form['usuario_id']
            fecha_venta = datetime.strptime(request.form['fecha_venta'], '%Y-%m-%dT%H:%M')
            total = float(request.form['total'])
        
            # Crear nueva venta
            nueva_venta = Venta(
                id_usuario=usuario_id,
                fecha_venta=fecha_venta,
                total=total
            )
        
            db.session.add(nueva_venta)
            db.session.flush()  # Para obtener el ID de la venta
        
            # Agregar detalles de la venta
            producto_ids = request.form.getlist('producto_id[]')
            cantidades = request.form.getlist('cantidad[]')
            precios_unitarios = request.form.getlist('precio_unitario[]')
        
            for i in range(len(producto_ids)):
                if producto_ids[i] and cantidades[i] and precios_unitarios[i]:
                    detalle = DetalleVenta(
                        id_venta=nueva_venta.id,
                        id_producto=int(producto_ids[i]),
                        cantidad=int(cantidades[i]),
                        precio_unitario=float(precios_unitarios[i]),
                        subtotal=int(cantidades[i]) * float(precios_unitarios[i])
                    )
                    db.session.add(detalle)
        
            db.session.commit()
            flash('Venta creada correctamente', 'success')
        
        except Exception as e:
            db.session.rollback()
            flash('Error al crear la venta: ' + str(e), 'error')
    
        return redirect(url_for('ventas_admin'))

    @app.route('/admin/ventas/editar/<int:id>', methods=['POST'])
    @login_required
    def editar_venta(id):
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        try:
            venta = Venta.query.get_or_404(id)
            venta.id_usuario = request.form['usuario_id']
            venta.fecha_venta = datetime.strptime(request.form['fecha_venta'], '%Y-%m-%dT%H:%M')
            venta.total = float(request.form['total'])
        
            # Eliminar detalles existentes
            DetalleVenta.query.filter_by(id_venta=id).delete()
        
            # Agregar nuevos detalles
            producto_ids = request.form.getlist('producto_id[]')
            cantidades = request.form.getlist('cantidad[]')
            precios_unitarios = request.form.getlist('precio_unitario[]')
        
            for i in range(len(producto_ids)):
                if producto_ids[i] and cantidades[i] and precios_unitarios[i]:
                    detalle = DetalleVenta(
                    id_venta=venta.id,
                    id_producto=int(producto_ids[i]),
                    cantidad=int(cantidades[i]),
                    precio_unitario=float(precios_unitarios[i]),
                    subtotal=int(cantidades[i]) * float(precios_unitarios[i])
                )
                db.session.add(detalle)
        
            db.session.commit()
            flash('Venta actualizada correctamente', 'success')
        
        except Exception as e:
            db.session.rollback()
            flash('Error al actualizar la venta: ' + str(e), 'error')
    
        return redirect(url_for('ventas_admin'))

    @app.route('/admin/ventas/eliminar/<int:id>', methods=['POST'])
    @login_required
    def eliminar_venta(id):
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        venta = Venta.query.get_or_404(id)
    
        try:
            # Primero eliminar los detalles de la venta
            DetalleVenta.query.filter_by(id_venta=id).delete()
        
            # Luego eliminar la venta
            db.session.delete(venta)
            db.session.commit()
            flash('Venta eliminada correctamente', 'info')
        except Exception as e:
            db.session.rollback()
        flash('Error al eliminar la venta', 'error')
    
        return redirect(url_for('ventas_admin'))

    @app.route('/admin/ventas/filtro')
    @login_required
    def filtrar_ventas():
        if current_user.rol != 'admin':
            return jsonify([])
    
        fecha_inicio = request.args.get('fecha_inicio', '')
        fecha_fin = request.args.get('fecha_fin', '')
        cliente = request.args.get('cliente', '')
    
        query = Venta.query.join(Usuario)
    
        if fecha_inicio:
            try:
                fecha_inicio_dt = datetime.strptime(fecha_inicio, '%Y-%m-%d')
                query = query.filter(Venta.fecha_venta >= fecha_inicio_dt)
            except ValueError:
                pass
    
        if fecha_fin:
            try:
                fecha_fin_dt = datetime.strptime(fecha_fin, '%Y-%m-%d')
                # Agregar un día para incluir todo el día final
                fecha_fin_dt = fecha_fin_dt + timedelta(days=1)
                query = query.filter(Venta.fecha_venta <= fecha_fin_dt)
            except ValueError:
                pass
    
        if cliente:
            query = query.filter(Usuario.nombre.ilike(f'%{cliente}%'))
    
        ventas = query.order_by(Venta.fecha_venta.desc()).all()
    
        ventas_data = []
        for venta in ventas:
            ventas_data.append({
                'id': venta.id,
                'cliente': venta.usuario.nombre,
                'fecha': venta.fecha_venta.strftime('%d/%m/%Y %H:%M'),
                'productos': len(venta.detalles),
                'total': float(venta.total)
            })
    
        return jsonify(ventas_data)

# ========================================
# RUTAS PARA GASTOS
# ========================================

    @app.route('/admin/gastos/crear', methods=['POST'])
    @login_required
    def crear_gasto():
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        try:
            descripcion = request.form['descripcion']
            monto = float(request.form['monto'])
            fecha = request.form.get('fecha')
        
            if fecha:
                fecha_dt = datetime.strptime(fecha, '%Y-%m-%d')
            else:
                fecha_dt = datetime.utcnow()
        
            nuevo_gasto = Gasto(
                descripcion=descripcion,
                monto=monto,
                fecha=fecha_dt
            )
        
            db.session.add(nuevo_gasto)
            db.session.commit()
            flash('Gasto registrado correctamente', 'success')
        
        except Exception as e:
            db.session.rollback()
            flash('Error al registrar el gasto: ' + str(e), 'error')
    
        return redirect(url_for('ventas_admin'))

    @app.route('/admin/gastos/editar/<int:id>', methods=['POST'])
    @login_required
    def editar_gasto(id):
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        try:
            gasto = Gasto.query.get_or_404(id)
            descripcion = request.form['descripcion']
            monto = float(request.form['monto'])
            fecha = request.form.get('fecha')
        
            gasto.descripcion = descripcion
            gasto.monto = monto
        
            if fecha:
                gasto.fecha = datetime.strptime(fecha, '%Y-%m-%d')
        
            db.session.commit()
            flash('Gasto actualizado correctamente', 'success')
        
        except Exception as e:
            db.session.rollback()
            flash('Error al actualizar el gasto: ' + str(e), 'error')
    
        return redirect(url_for('ventas_admin'))

    @app.route('/admin/gastos/eliminar/<int:id>', methods=['POST'])
    @login_required
    def eliminar_gasto(id):
        if current_user.rol != 'admin':
            return redirect(url_for('panel_usuario'))
    
        gasto = Gasto.query.get_or_404(id)
    
        try:
            db.session.delete(gasto)
            db.session.commit()
            flash('Gasto eliminado correctamente', 'info')
        except Exception as e:
            db.session.rollback()
            flash('Error al eliminar el gasto', 'error')
    
        return redirect(url_for('ventas_admin'))

    @app.route('/admin/gastos/filtro')
    @login_required
    def filtrar_gastos():
        if current_user.rol != 'admin':
            return jsonify([])
    
        fecha_inicio = request.args.get('fecha_inicio', '')
        fecha_fin = request.args.get('fecha_fin', '')
        descripcion = request.args.get('descripcion', '')
    
        query = Gasto.query
    
        if fecha_inicio:
            try:
                fecha_inicio_dt = datetime.strptime(fecha_inicio, '%Y-%m-%d')
                query = query.filter(Gasto.fecha >= fecha_inicio_dt)
            except ValueError:
                pass
    
        if fecha_fin:
            try:
                fecha_fin_dt = datetime.strptime(fecha_fin, '%Y-%m-%d')
                fecha_fin_dt = fecha_fin_dt + timedelta(days=1)
                query = query.filter(Gasto.fecha <= fecha_fin_dt)
            except ValueError:
                pass
    
        if descripcion:
            query = query.filter(Gasto.descripcion.ilike(f'%{descripcion}%'))
    
        gastos = query.order_by(Gasto.fecha.desc()).all()
    
        gastos_data = []
        for gasto in gastos:
            gastos_data.append({
                'id': gasto.id,
                'descripcion': gasto.descripcion,
                'monto': float(gasto.monto),
                'fecha': gasto.fecha.strftime('%d/%m/%Y')
            })
    
        return jsonify(gastos_data)

# ========================================
# RUTA PARA REPORTES
# ========================================

    @app.route('/admin/reportes/estadisticas')
    @login_required
    def obtener_estadisticas():
        if current_user.rol != 'admin':
            return jsonify({})
    
        # Ventas del último mes
        inicio_mes = datetime.now() - timedelta(days=30)
        ventas_ultimo_mes = Venta.query.filter(Venta.fecha_venta >= inicio_mes).all()
    
        # Gastos del último mes
        gastos_ultimo_mes = Gasto.query.filter(Gasto.fecha >= inicio_mes).all()
    
        total_ventas_mes = sum(venta.total for venta in ventas_ultimo_mes)
        total_gastos_mes = sum(gasto.monto for gasto in gastos_ultimo_mes)
        utilidad_mes = total_ventas_mes - total_gastos_mes
    
        return jsonify({
            'total_ventas_mes': total_ventas_mes,
            'total_gastos_mes': total_gastos_mes,
            'utilidad_mes': utilidad_mes,
            'cantidad_ventas_mes': len(ventas_ultimo_mes),
            'cantidad_gastos_mes': len(gastos_ultimo_mes)
        })