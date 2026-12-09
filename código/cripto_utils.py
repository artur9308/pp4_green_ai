# Importaciones internas requeridas para que el módulo funcione de forma independiente
import os
import json
import base64
from dotenv import load_dotenv
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# Cargamos variables de entorno para leer rutas por defecto si no se pasan por parámetro
load_dotenv()

def encriptar_sobre_digital(datos, ruta_publica=None):
    """
    Cifra un diccionario, texto o bytes con AES-256-GCM y protege la llave AES con RSA-2048 OAEP.
    Retorna una cadena Base64 estructurada como: [256B Llave RSA] + [12B Nonce] + [Datos + 16B Tag].
    """
    # 1. Determinamos la ruta de la llave pública
    if ruta_publica is None:
        ruta_publica = os.getenv("RUTA_LLAVE_PUBLICA", os.path.join("llaves", "llave_publica.pem"))

    # 2. Normalizamos la entrada a bytes crudos (soporta diccionarios JSON, strings o binarios)
    if isinstance(datos, dict):
        bytes_crudos = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    elif isinstance(datos, str):
        bytes_crudos = datos.encode("utf-8")
    else:
        bytes_crudos = datos

    # 3. Cargamos la llave pública RSA desde el disco
    with open(ruta_publica, "rb") as f:
        llave_pub = serialization.load_pem_public_key(f.read())

    # 4. Generamos una llave simétrica AES-256 (32 bytes) única para esta transacción
    llave_aes = AESGCM.generate_key(bit_length=256)

    # 5. Generamos un Nonce (número único) aleatorio de 12 bytes
    nonce = os.urandom(12)

    # 6. Ciframos los datos con AES-256-GCM (anexa automáticamente el Tag de integridad al final)
    datos_cifrados = AESGCM(llave_aes).encrypt(nonce, bytes_crudos, None)

    # 7. Ciframos únicamente la llave AES (32 bytes) usando RSA-2048 con relleno OAEP (SHA-256)
    llave_aes_cifrada = llave_pub.encrypt(
        llave_aes,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    ) # Bloque resultante fijo de 256 bytes

    # 8. Concatenamos las tres piezas y codificamos a Base64 para almacenamiento seguro en MongoDB
    paquete_binario = llave_aes_cifrada + nonce + datos_cifrados
    return base64.b64encode(paquete_binario).decode("utf-8")


def desencriptar_sobre_digital(cadena_b64, ruta_privada=None, como_json=True):
    """
    Abre el sobre digital con la llave privada RSA y valida la integridad mediante el Tag GCM.
    Lanza cryptography.exceptions.InvalidTag si detecta la alteración de al menos 1 bit.
    """
    # 1. Determinamos la ruta de la llave privada
    if ruta_privada is None:
        ruta_privada = os.getenv("RUTA_LLAVE_PRIVADA", os.path.join("llaves", "llave_privada.pem"))

    # 2. Cargamos la llave privada RSA desde el disco
    with open(ruta_privada, "rb") as f:
        llave_priv = serialization.load_pem_private_key(f.read(), password=None)

    # 3. Decodificamos de Base64 a binario y rebanamos las 3 secciones exactas del sobre
    paquete = base64.b64decode(cadena_b64)
    llave_aes_cifrada = paquete[:256]      # Bytes 0 al 255: llave AES cifrada con RSA
    nonce = paquete[256:268]               # Bytes 256 al 267: Nonce de 12 bytes
    datos_cifrados = paquete[268:]         # Byte 268 en adelante: texto cifrado + Tag de 16 bytes

    # 4. Desciframos la llave AES original utilizando nuestra llave privada RSA
    llave_aes = llave_priv.decrypt(
        llave_aes_cifrada,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )

    # 5. Desciframos los datos y validamos el Tag GCM (si hubo manipulación, falla aquí)
    bytes_originales = AESGCM(llave_aes).decrypt(nonce, datos_cifrados, None)

    # 6. Reconstruimos el diccionario JSON original o devolvemos los bytes puros
    if como_json:
        return json.loads(bytes_originales.decode("utf-8"))
    return bytes_originales
