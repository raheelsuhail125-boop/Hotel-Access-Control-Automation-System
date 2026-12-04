import socket
import sys

ip = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = 9000

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.connect((ip, port))
sock.sendall(b"Hello from client")
reply = sock.recv(1024).decode()
print("Server reply:", reply)
sock.close()
