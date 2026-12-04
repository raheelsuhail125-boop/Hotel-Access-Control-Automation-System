import os
import socket
from dotenv import load_dotenv

load_dotenv()
SERVER_IP = os.getenv("SERVER_IP", "127.0.0.1")
HOST = "0.0.0.0"
PORT = 9000

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind((HOST, PORT))
sock.listen(5)
print(f"Listening on {HOST}:{PORT} (Server LAN IP: {SERVER_IP})")

while True:
    conn, addr = sock.accept()
    client_ip, client_port = addr
    msg = conn.recv(1024).decode()
    status = "LOCAL" if client_ip in ("127.0.0.1", SERVER_IP) else "REMOTE"
    print(f"Client {client_ip}:{client_port} -> {status} | Msg: {msg}")
    conn.sendall(f"{status} (Seen IP: {client_ip})".encode())
    conn.close()
