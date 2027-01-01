import json, socket, sys
from pathlib import Path
host,port,path=sys.argv[1:]
msg=json.dumps(json.loads(Path(path).read_text()),separators=(',',':')).encode()
with socket.create_connection((host,int(port)),10) as sock:
    f=sock.makefile('rb')
    print(f.readline().decode().strip())
    sock.sendall(msg+b'\n')
    print(f.readline().decode().strip())
