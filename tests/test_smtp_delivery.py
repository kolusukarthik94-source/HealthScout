"""Exercise the real SMTP client against a local TLS mail sink, never an external inbox."""
import shutil
import socketserver
import ssl
import subprocess
import threading
from types import SimpleNamespace
import pytest
from backend.app.services import staff_verification as v


def test_real_smtp_ssl_delivery(tmp_path,monkeypatch):
    openssl=shutil.which('openssl')
    if not openssl:pytest.skip('OpenSSL is required for the local test certificate')
    cert=tmp_path/'cert.pem';key=tmp_path/'key.pem'
    subprocess.run([openssl,'req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),'-out',str(cert),
                    '-days','1','-subj','/CN=localhost'],check=True,capture_output=True)
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key)
    received=[]
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            def send(line):self.wfile.write(line+b'\r\n');self.wfile.flush()
            send(b'220 localhost test SMTP')
            while True:
                line=self.rfile.readline()
                if not line:return
                command=line.decode().strip().upper()
                if command.startswith('EHLO'):
                    send(b'250-localhost');send(b'250 AUTH PLAIN')
                elif command.startswith('AUTH'):send(b'235 Authenticated')
                elif command.startswith(('MAIL','RCPT')):send(b'250 OK')
                elif command=='DATA':
                    send(b'354 Send message')
                    data=[]
                    while True:
                        part=self.rfile.readline()
                        if part in (b'.\r\n',b''):break
                        data.append(part)
                    received.append(b''.join(data).decode());send(b'250 Accepted')
                elif command=='QUIT':send(b'221 Bye');return
                else:send(b'250 OK')
    class Server(socketserver.TCPServer):
        allow_reuse_address=True
        def get_request(self):
            sock,addr=super().get_request()
            sock.settimeout(5)
            return tls.wrap_socket(sock,server_side=True),addr
    with Server(('127.0.0.1',0),Handler) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        real_context=ssl.create_default_context
        monkeypatch.setattr(v.ssl,'create_default_context',lambda:real_context(cafile=str(cert)))
        monkeypatch.setattr(v,'config',SimpleNamespace(SMTP_HOST='localhost',SMTP_PORT=server.server_address[1],SMTP_FROM='test@example.test',SMTP_USERNAME='test',SMTP_PASSWORD='test-only',SMTP_SSL=True))
        try:v.send_otp('staff@example.test','654321')
        finally:server.shutdown();thread.join(timeout=5)
    assert len(received)==1 and 'To: staff@example.test' in received[0] and '654321' in received[0]
