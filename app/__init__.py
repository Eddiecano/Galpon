import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from app.config.config import Config

# 🔹 Inicialización global de extensiones
db = SQLAlchemy()
login_manager = LoginManager()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads', 'productos')
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # 🔹 Inicializar extensiones
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "login"
    login_manager.login_message_category = "info"

    # 🔹 Registrar controladores
    from app.controller.controller import register_routes
    register_routes(app)

    return app
