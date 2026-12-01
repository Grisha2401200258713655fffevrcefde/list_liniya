"""Open a browser only after this exact server has started; never reuse an old listener."""
import argparse
import os
import socket
import threading
import time
import webbrowser
import uvicorn


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    host = '127.0.0.1'
    port = int(os.environ.get('SHOP_PORT', '8000'))
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind((host, port))
        except OSError:
            print(f'ERROR: Port {port} is already in use. Stop the previous server (Ctrl+C), then run again.', flush=True)
            return 1
        sock.listen(128)
        from server import app, RELEASE
        srv = uvicorn.Server(uvicorn.Config(app, host=host, port=port))
        url = f'http://{host}:{port}/?v={RELEASE}'
        print(f'List & Liniya {RELEASE} | {url}', flush=True)
        def open_when_ready():
            for _ in range(300):
                if srv.should_exit:
                    return
                if srv.started:
                    if not args.no_browser:
                        webbrowser.open(url)
                    return
                time.sleep(.1)
        threading.Thread(target=open_when_ready, daemon=True).start()
        srv.run(sockets=[sock])
        return 0 if srv.started else 1


if __name__ == '__main__':
    raise SystemExit(main())
