import subprocess, json, threading, time, os
exe = r'C:\Program Files\WindowsApps\OpenAI.Codex_26.616.6631.0_x64__2p2nqsd0c76g0\app\resources\codex.exe'
env = dict(os.environ); env['CODEX_HOME'] = r'C:\Users\Hooplus1ce\.codex'
p = subprocess.Popen([exe,'app-server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, text=True, encoding='utf-8', errors='replace')
out=[]
threading.Thread(target=lambda: [out.append(l.rstrip()) for l in p.stdout], daemon=True).start()
def send(o): p.stdin.write(json.dumps(o)+"\n"); p.stdin.flush()
send({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":1,"clientInfo":{"name":"probe","version":"1.0"}}})
time.sleep(1.2)
send({"jsonrpc":"2.0","id":2,"method":"model/list","params":{}})
time.sleep(2.0)
try: p.stdin.close()
except: pass
try: p.kill()
except: pass
for l in out:
    l=l.strip()
    if not l: continue
    try:
        o=json.loads(l)
        if o.get("id")==2:
            data=o.get("result",{}).get("data",[])
            print("TOTAL:", len(data))
            for m in data:
                print(" ", m.get("id"), "| display=", m.get("displayName"), "| hidden=", m.get("hidden"), "| isDefault=", m.get("isDefault"))
    except: pass