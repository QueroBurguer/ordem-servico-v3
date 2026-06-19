from __future__ import annotations

import os
import socket
from typing import Iterable

from waitress import serve

from app import app, init_db


def _local_ipv4_candidates() -> list[str]:
    ips: set[str] = set()

    # 1) IPs anunciados pelo hostname da máquina.
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                ips.add(ip)
    except OSError:
        pass

    # 2) IP usado pela rota padrão. Não envia dados; só descobre a interface.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("127."):
                ips.add(ip)
    except OSError:
        pass

    return sorted(ips)


def _print_startup_urls(host: str, port: int) -> None:
    print("\n============================================================")
    print(" Virtual Service OS - servidor iniciado")
    print("============================================================")
    print(f" Acesso neste computador: http://127.0.0.1:{port}")

    if host in {"0.0.0.0", "::"}:
        ips = _local_ipv4_candidates()
        if ips:
            print(" Acesso por outros PCs/celulares na mesma rede:")
            for ip in ips:
                print(f"   http://{ip}:{port}")
        else:
            print(" Acesso por outros PCs: use o IPv4 desta máquina, exemplo http://192.168.0.10:5000")
        print("\n Observação: se não abrir em outro PC, libere a porta no Firewall do Windows.")
    else:
        print(" Modo privado: acessível somente neste computador.")
    print(" Pressione CTRL+C para encerrar.")
    print("============================================================\n")


if __name__ == "__main__":
    host = os.environ.get("OS_APP_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT") or os.environ.get("OS_APP_PORT", "5000"))
    threads = int(os.environ.get("OS_APP_THREADS", "8"))

    with app.app_context():
        init_db()

    _print_startup_urls(host, port)
    serve(app, host=host, port=port, threads=threads)
