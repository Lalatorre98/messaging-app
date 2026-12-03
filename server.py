"""SYVO restricted-network demo server; all state is temporary."""
import socket, threading, json, uuid, os, base64
import hashlib
HOST = os.environ.get('SYVO_HOST', '127.0.0.1')
PORT = 5050
LIMIT = 3 * 1024 * 1024
FRAME = 5 * 1024 * 1024
lock = threading.RLock()
clients, visibility, groups, messages = {}, {}, {}, {}
avatars = {}
REACTIONS = ('👍','❤️','😂','🔥','😮','😢')

def send(name, event):
    with lock:
        target = clients.get(name)
    if not target: return False
    sock, guard = target
    try:
        with guard: sock.sendall((json.dumps(event)+'\n').encode())
        return True
    except OSError: return False

def broadcast():
    with lock:
        names = list(clients)
        visible = {n for n in names if visibility.get(n)}
    for n in names:
        for kind in ('users_list','presence_list'):
            send(n, {'type':kind,'users':sorted(visible-{n})})

def group_event(gid, kind='group_created'):
    g = groups[gid]
    return {'type':kind,'group_id':gid,**g}

def valid_name(n):
    return isinstance(n,str) and 0 < len(n) <= 64 and n == n.strip() and not n.startswith('group:') and all(c.isprintable() for c in n)

def handle(conn):
    name = None
    try:
        with conn.makefile('rb') as reader:
            raw = reader.readline(4097)
            if len(raw)>4096: return
            hello = json.loads(raw)
            n = hello.get('username','')
            with lock:
                if not valid_name(n) or n in clients or len(clients)>=20:
                    conn.sendall(b'{"type":"error","text":"Invalid or unavailable username"}\n'); return
                name=n; clients[name]=(conn,threading.Lock()); visibility[name]=False
                existing=[group_event(g) for g in groups if name in groups[g]['members']]
            send(name,{'type':'info','text':f'Connected as {name}'})
            for e in existing: send(name,e)
            broadcast()
            while True:
                raw=reader.readline(FRAME+1)
                if not raw or len(raw)>FRAME or not raw.endswith(b'\n'): break
                try:
                    m=json.loads(raw)
                    if not isinstance(m,dict): raise ValueError('Invalid request')
                    dispatch(name,m)
                except (ValueError,TypeError,KeyError) as e:
                    send(name,{'type':'error','text':str(e)[:150]})
    except (OSError,ValueError,AttributeError): pass
    finally:
        with lock:
            if name and clients.get(name,(None,))[0] is conn:
                clients.pop(name,None); visibility.pop(name,None); avatars.pop(name,None)
        conn.close()
        if name: broadcast()

def dispatch(name,m):
    kind=m.get('type')
    if kind == 'set_group_avatar':
        data = m.get('data')
        if not isinstance(data, str) or len(data) > 65536:
            raise ValueError('Invalid profile picture size')
        if data:
            raw = base64.b64decode(data, validate=True)
            if (len(raw) < 33 or raw[:8] != b'\x89PNG\r\n\x1a\n'
                    or raw[12:16] != b'IHDR'
                    or int.from_bytes(raw[16:20], 'big') != 96
                    or int.from_bytes(raw[20:24], 'big') != 96):
                raise ValueError('Profile picture must be a 96 x 96 PNG')
        gid = m.get('group_id')
        with lock:
            g = groups.get(gid)
            if not g or name not in g['members']:
                raise ValueError('Only group members can change the group picture')
            g['avatar'] = data
            e = group_event(gid)
        for member in e['members']:
            send(member, e)
        return
    if kind == 'set_avatar':
        data = m.get('data')
        if not isinstance(data, str) or len(data) > 65536:
            raise ValueError('Invalid profile picture size')
        if data:
            raw = base64.b64decode(data, validate=True)
            if (len(raw) < 33 or raw[:8] != b'\x89PNG\r\n\x1a\n'
                    or raw[12:16] != b'IHDR'
                    or int.from_bytes(raw[16:20], 'big') != 96
                    or int.from_bytes(raw[20:24], 'big') != 96):
                raise ValueError('Profile picture must be a 96 x 96 PNG')
        with lock:
            avatars[name] = data
        send(name, {'type': 'avatar', 'username': name, 'data': data})
        return
    if kind == 'get_avatar':
        username = m.get('username')
        if not valid_name(username):
            raise ValueError('Invalid avatar username')
        with lock:
            if username not in clients or username not in avatars:
                return
            data = avatars[username]
        if m.get('version') != hashlib.sha256(data.encode('ascii')).hexdigest():
            send(name, {'type': 'avatar', 'username': username, 'data': data})
        return
    if kind=='list_users':
        with lock: users=sorted(n for n in clients if n!=name and visibility.get(n))
        send(name,{'type':'users_list','users':users}); return
    if kind=='set_discovery':
        if not isinstance(m.get('visible'),bool): raise ValueError('Invalid discovery setting')
        with lock: visibility[name]=m['visible']
        send(name,{'type':'discovery_updated','visible':m['visible']}); broadcast(); return
    if kind=='create_group':
        title=m.get('name'); members=m.get('members')
        if not isinstance(title,str) or not 1<=len(title.strip())<=50: raise ValueError('Invalid group name.')
        if not isinstance(members,list) or not 1<=len(members)<=19 or not all(valid_name(n) for n in members) or len(set(members+[name]))!=len(members)+1: raise ValueError('Invalid group participants.')
        with lock:
            offline = [n for n in members if n not in clients]
            if offline: raise ValueError('Not connected: ' + ', '.join(offline))
            if len(groups)>=100: raise ValueError('Group limit reached')
            gid=str(uuid.uuid4()); groups[gid]={'name':title.strip(),'owner':name,'members':[name]+members}; e=group_event(gid)
        for n in e['members']: send(n,e)
        return
    if kind=='group_members':
        gid=m.get('group_id'); members=m.get('members')
        with lock:
            g=groups.get(gid)
            if not g or name not in g['members']: raise ValueError('Only group members can change members')
            if not isinstance(members,list) or not 1<=len(members)<=20 or not all(valid_name(n) for n in members) or name not in members or len(set(members))!=len(members): raise ValueError('Invalid members')
            offline = [n for n in members if n not in g['members'] and n not in clients]
            if offline: raise ValueError('Not connected: ' + ', '.join(offline))
            removed=set(g['members'])-set(members)
            g['members']=members
            if g['owner'] not in members: g['owner']=members[0]
            e=group_event(gid,'group_created')
        for n in removed: send(n,{'type':'group_removed','group_id':gid})
        for n in members: send(n,e)
        return
    if kind=='message':
        to=m.get('to'); text=m.get('text',''); attachment=m.get('attachment')
        if not isinstance(to,str) or not isinstance(text,str) or len(text)>8000: raise ValueError('Invalid message')
        if attachment is not None:
            if not isinstance(attachment,dict): raise ValueError('Invalid attachment')
            filename=attachment.get('name'); data=attachment.get('data')
            if not isinstance(filename,str) or not 1<=len(filename)<=200 or '/' in filename or '\\' in filename or not isinstance(data,str) or len(data)>4*LIMIT//3+4: raise ValueError('Invalid attachment')
            if not 0<len(base64.b64decode(data,validate=True))<=LIMIT: raise ValueError('Attachment exceeds 3 MiB or is empty')
            attachment={'name':filename,'data':data}
        if not text.strip() and attachment is None: raise ValueError('Empty message')
        with lock:
            gid=to[6:] if to.startswith('group:') else None
            if gid is not None:
                g=groups.get(gid)
                if not g or name not in g['members']: raise ValueError('Not a group member')
                audience=set(g['members'])
            else:
                if to==name or to not in clients: raise ValueError('Recipient is not connected')
                audience={name,to}
            mid=str(uuid.uuid4()); record={'sender':name,'audience':audience,'group_id':gid,'attachment':attachment is not None,'delivered':set(),'read':set(),'reactions':{}}
            if len(messages)>=2000: messages.pop(next(iter(messages)))
            messages[mid]=record
        e={'type':'message','id':mid,'from':name,'to':to,'group_id':gid,'text':text,'attachment':attachment}
        # Echo to sender first; recipients acknowledge actual client receipt.
        send(name,e)
        for n in audience-{name}: send(n,e)
        return
    if kind in ('delivered','read','edit','react'):
        mid=m.get('id')
        with lock:
            r=messages.get(mid)
            if not r or name not in r['audience']: raise ValueError('Message unavailable')
            audience=set(r['audience'])
            if r['group_id']:
                audience &= set(groups[r['group_id']]['members'])
            if name not in audience: raise ValueError('Not a group member')
            if kind in ('delivered','read'):
                if name==r['sender']: return
                r['delivered'].add(name)
                if kind=='read': r['read'].add(name)
                e={'type':'receipt','id':mid,'delivered':len(r['delivered']),'read':len(r['read']),'total':len(r['audience'])-1}
                audience={r['sender']} & audience
            elif kind=='edit':
                text=m.get('text')
                if name!=r['sender'] or r['attachment'] or not isinstance(text,str) or not 1<=len(text.strip())<=8000: raise ValueError('Cannot edit this message')
                e={'type':'edit','id':mid,'text':text.strip()}
            else:
                emoji=m.get('emoji')
                if emoji not in REACTIONS: raise ValueError('Invalid reaction')
                if r['reactions'].get(name)==emoji: r['reactions'].pop(name)
                else: r['reactions'][name]=emoji
                e={'type':'react','id':mid,'reactions':dict(r['reactions'])}
        for n in audience: send(n,e)
        return
    raise ValueError('Unknown request')

if __name__=='__main__':
    with socket.socket() as server:
        server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        server.bind((HOST,PORT)); server.listen(20)
        print(f'Server listening on {HOST}:{PORT}',flush=True)
        slots=threading.BoundedSemaphore(20)
        def run(conn):
            try: handle(conn)
            finally: slots.release()
        while True:
            conn,_=server.accept()
            if not slots.acquire(False): conn.close(); continue
            threading.Thread(target=run,args=(conn,),daemon=True).start()
