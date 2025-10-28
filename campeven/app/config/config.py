import os

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "clave_super_secreta")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URI",
        "mysql+pymysql://root:bsbZgQBHGh2jNP2GAbN2l2hag5VmrzBjJw8p5thK3AbbZhHuAkYxKQOPHEWiZpUw@adsodigital.sbs:3306/campo_ventas"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
