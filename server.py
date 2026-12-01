import socket
import threading
import json
import uuid # Generate unique group IDs

HOST = '0.0.0.0'
PORT = 5050
clients = {}
lock = threading.Lock()#protects and manages access to shared resources (clients and discovery_visibility) across threads
# SYVO Group Chats
# Store group information while the server is running.
# Groups are removed when the server restarts.
groups = {}

def generate_group_id():
    """Generate a unique group ID."""
    return str(uuid.uuid4())

def create_group(group_name,owner, members):
    """Create a new SYVO group in server memory and return its unique ID."""
    group_id = generate_group_id()
    #The creater must always belong to the group, so we add them to the members list if not already present
    member_list=list(dict.fromkeys([owner] + members))  # Remove duplicates while preserving order

    with lock:
        groups[group_id] = {
            "name": group_name,
            "owners": owner,
            "members": member_list
        }
    return group_id

def is_group_member(group_id, username):
    """Check whether a user belongs to a SYVO group."""

    with lock:
        group = groups.get(group_id) #safely access the groups dictionary to retrieve the group information for the given group_id. If the group_id does not exist, group will be None.

        if group is None:
            return False

        return username in group["members"]

def is_group_owner(group_id, username):
    """Check whether a user owns a SYVO group."""

    with lock:
        group = groups.get(group_id)

        if group is None:
            return False

        return group["owner"] == username

def is_valid_group_name(group_name):
    """Validate a SYVO group name."""

    if not isinstance(group_name, str):
        return False

    group_name = group_name.strip()# Remove leading and trailing whitespace from the group name to ensure that the validation checks are performed on the actual content of the name, rather than any accidental spaces that may have been included by the user.

    if not 1 <= len(group_name) <= 50:
        return False

    return True


def is_valid_group_members(owner, members):
    """Validate the participants of a SYVO group."""

    if not isinstance(owner, str) or not owner.strip():
        return False

    if not isinstance(members, list):
        return False

    if any(
        not isinstance(member, str) or not member.strip()
        for member in members
    ):
        return False

    all_members = [owner] + members

    if len(all_members) > 20:
        return False

    if len(all_members) != len(set(all_members)):
        return False

    return True

# User Discovery privacy preferences
# False = hidden, True = discoverable
#only an in-memory setting for the demo. Handling persistence and account based
#settings later
discovery_visibility = {}


def send(sock, payload):
    sock.sendall((json.dumps(payload) + '\n').encode('utf-8'))


def broadcast_online_users():
    """Update discovery lists and existing conversation presence."""
    with lock:
        connected = list(clients.items())
        visible_users = {
            name for name, _ in connected
            if discovery_visibility.get(name, False)
        }

    all_online = {name for name, _ in connected}

    for username, conn in connected:
        discoverable = sorted(
            name for name in visible_users
            if name != username
        )

        try:
            send(conn, {
                "type": "users_list",
                "users": discoverable
            })
            # Only broadcast discoverable users for now.
            # Hidden users must not be exposed through presence updates.
            send(conn, {
                "type": "presence_list",
                "users": sorted(visible_users - {username})
            })
        except OSError:
            pass



def handle(conn):
    username = None
    try:
        reader = conn.makefile('r', encoding='utf-8')
        hello = json.loads(reader.readline())
        username = str(hello.get('username', '')).strip()
        if not username:
            send(conn, {'type': 'error', 'text': 'Username required'})
            return
        with lock:
            if username in clients:
                send(conn, {'type': 'error', 'text': 'Username already connected'})
                return
            clients[username] = conn
            discovery_visibility[username] = False  # Default to hidden for privacy
        send(conn, {'type': 'info', 'text': f'Connected as {username}'})
        broadcast_online_users()
        
        for line in reader:
            msg = json.loads(line)


            if msg.get("type") == "set_discovery":
                visible = msg.get("visible")

                if not isinstance(visible, bool):
                    send(conn, {
                        "type": "error",
                        "text": "Invalid discovery setting"
                    })
                    continue

                with lock:
                    discovery_visibility[username] = visible

                send(conn, {
                    "type": "discovery_updated",
                    "visible": visible
                })

                broadcast_online_users()
                continue



            if msg.get('type') == 'list_users':
                
                with lock:
                    online_users = [
                        name for name in clients
                        if name != username
                        and discovery_visibility.get(name, False)]

                   

                send(conn, {
                    'type': 'users_list',
                    'users': online_users
                })
                continue

            # Recognize group creation requests
            #TCP Connection is used to send a JSON message to the server, which includes the type of request (create_group), the name of the group, and the list of members. 
            # The server then processes this request, validates the group name and members, and either creates the group or returns an error message if validation fails.

            #Previously, the server did not have a mechanism to handle group creation requests. Now, it can receive a request to create a group, validate the provided group name and members, and respond accordingly. 
            # If the validation passes, the server creates the group and sends back a confirmation message with the group ID and details. If validation fails, it sends an error message indicating what went wrong.
            if msg.get("type") == "create_group":
                group_name = msg.get("name")
                members = msg.get("members")

                # Validate before creating a group.
                if not is_valid_group_name(group_name):
                    send(conn, {
                        "type": "error",
                        "text": "Invalid group name."
                    })
                    continue

                if not is_valid_group_members(username, members):
                    send(conn, {
                        "type": "error",
                        "text": "Invalid group participants."
                    })
                    continue

                # The owner comes from the server's connection state.
                group_id = create_group(group_name, username, members)

                if group_id is None:
                    send(conn, {
                        "type": "error",
                        "text": "Group creation failed."
                    })
                    continue

                send(conn, {
                    "type": "group_created",
                    "group_id": group_id,
                    "name": group_name.strip(),
                    "members": [username] + members
                })
                continue



            recipient = str(msg.get('to', '')).strip()
            body = str(msg.get('text', '')).strip()
            if not recipient or not body:
                continue
            with lock:
                target = clients.get(recipient)
            if target:
                try:
                    send(target, {
                        'type': 'message',
                        'from': username,
                        'text': body
                    })

                    send(conn, {
                        'type': 'info',
                        'text': f'Delivered to {recipient}'
                    })

                except OSError:
                    send(conn, {
                        'type': 'error',
                        'text': 'Delivery failed'
                    })
            else:
                send(conn, {'type': 'error', 'text': f'{recipient} is not connected'})
    except (OSError, ValueError, json.JSONDecodeError):
        pass

    finally:
        user_removed = False

        with lock:
            if username and clients.get(username) is conn:
                del clients[username]
                discovery_visibility.pop(username, None)
                user_removed = True

        conn.close()

        if user_removed:
            broadcast_online_users()
        



with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    print(f'Server listening on port {PORT}', flush=True)
    while True:
        conn, _ = server.accept()
        threading.Thread(target=handle, args=(conn,), daemon=True).start()
