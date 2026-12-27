#!/usr/bin/env python3
# Lab 5 - HTTP Web Proxy Server
# Usage: python3 ProxyServer.py <server_ip>
from socket import socket, AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR
from urllib.parse import quote
import os
import sys

PORT = 8888
CACHE_DIR = "cache"
BUFSIZE = 4096

NOT_FOUND = (
    b"HTTP/1.0 404 Not Found\r\n"
    b"Content-Type: text/html\r\n"
    b"Connection: close\r\n\r\n"
    b"<html><body><h1>404 Not Found</h1>"
    b"<p>The proxy could not get this object.</p></body></html>"
)


def cache_path(target):
    """Turn a URL into one safe file name, different for every URL."""
    return os.path.join(CACHE_DIR, quote(target, safe="") or "index")


def split_target(target):
    """'127.0.0.1:8081/a.txt' -> ('127.0.0.1', 8081, '/a.txt')"""
    hostport, _, rest = target.partition("/")
    host, _, port = hostport.partition(":")
    return host, int(port or 80), "/" + rest


def read_request(client):
    """Read until the blank line that ends the request headers."""
    data = b""
    while b"\r\n\r\n" not in data:
        part = client.recv(BUFSIZE)
        if not part:
            break
        data += part
    return data.decode("utf-8", "ignore")


def fetch(target):
    """Send a GET to the origin server and return its full response."""
    host, port, path = split_target(target)
    request = f"GET {path} HTTP/1.0\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n"
    with socket(AF_INET, SOCK_STREAM) as origin:
        origin.settimeout(10)
        origin.connect((host, port))
        origin.sendall(request.encode())
        response = b""
        while True:
            part = origin.recv(BUFSIZE)
            if not part:          # the server closed: response is complete
                return response
            response += part


def handle(client):
    message = read_request(client)
    if not message:
        return
    print(message.splitlines()[0])
    target = message.split()[1].removeprefix("http://").lstrip("/")
    filename = cache_path(target)

    # Cache hit: answer from the saved file
    if os.path.isfile(filename):
        with open(filename, "rb") as f:
            client.sendall(f.read())
        print("Read from cache:", filename)
        return

    # Cache miss: ask the origin server
    try:
        response = fetch(target)
    except (OSError, ValueError) as e:
        print("Cannot fetch:", e)
        client.sendall(NOT_FOUND)
        return
    client.sendall(response)

    # Save only successful responses
    status = response.split(b"\r\n", 1)[0]
    if b" 200 " in status:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(filename, "wb") as f:
            f.write(response)
        print("Saved to cache:", filename)
    else:
        print("Not cached:", status.decode("utf-8", "ignore"))


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 ProxyServer.py <server_ip>")
    with socket(AF_INET, SOCK_STREAM) as server:
        server.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)
        server.bind((sys.argv[1], PORT))
        server.listen(5)
        print("Proxy server starting...")
        while True:
            print("Ready to serve...")
            client, addr = server.accept()
            print("Received a connection from:", addr)
            with client:
                client.settimeout(10)
                try:
                    handle(client)
                except (OSError, IndexError) as e:
                    print("Bad request or lost connection:", e)


if __name__ == "__main__":
    main()
