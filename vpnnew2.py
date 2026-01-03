from flask import Flask, request, jsonify, render_template_string
import socket
import threading
import webbrowser
import time

app = Flask(__name__)

# ==========================
# Find a free port dynamically
# ==========================
def get_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('', 0))
    port = s.getsockname()[1]
    s.close()
    return port

# ==========================
# Dynamic port assignment
# ==========================
TARGET_HOST = '127.0.0.1'
TARGET_PORT = get_free_port()

SERVER_HOST = '127.0.0.1'
SERVER_PORT = get_free_port()

# ==========================
# HTML + CSS + JS (light theme)
# ==========================
HTML = """
<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>🌐 VPN Tunneling Simulation</title>
<style>
body {
    font-family: 'Segoe UI', sans-serif;
    background: linear-gradient(to right, #b2ebf2, #fff9c4);
    color: #333;
    margin: 0;
    padding: 0;
}
.container {
    width: 80%;
    margin: 40px auto;
    background: rgba(245,245,245,0.95);
    border-radius: 20px;
    padding: 20px 30px;
    box-shadow: 0 0 15px rgba(0,0,0,0.25);
}
h1 {
    text-align: center;
    font-size: 28px;
    color: #0288d1;
    text-shadow: 0 0 4px #81d4fa;
}
p.ports {
    text-align: center;
    color: #6d4c41;
    font-size: 14px;
}
form {
    display: flex;
    justify-content: center;
    margin: 20px 0;
}
input[type=text] {
    width: 60%;
    padding: 10px;
    border-radius: 8px;
    border: 1px solid #0288d1;
    outline: none;
    font-size: 16px;
    background: #e0f7fa;
    color: #333;
}
button {
    margin-left: 10px;
    background: linear-gradient(45deg, #29b6f6, #0288d1);
    color: white;
    border: none;
    padding: 10px 18px;
    border-radius: 8px;
    cursor: pointer;
    font-weight: bold;
    transition: all 0.3s;
}
button:hover {
    transform: scale(1.05);
    box-shadow: 0 0 10px #29b6f6;
}
#response {
    text-align: center;
    font-size: 18px;
    color: #ef6c00;
    margin-top: 10px;
}
.log-box {
    background: rgba(200, 230, 235, 0.7);
    border-radius: 10px;
    padding: 15px;
    height: 300px;
    overflow-y: auto;
    margin-top: 20px;
    box-shadow: inset 0 0 8px rgba(0,0,0,0.15);
}
.log-entry {
    font-family: monospace;
    padding: 4px 0;
    transition: all 0.2s;
}
.log-entry.green { color: #2e7d32; }
.log-entry.red { color: #d32f2f; }
.log-entry.blue { color: #0288d1; }
.status {
    text-align: right;
    font-size: 14px;
    color: #6d4c41;
}
</style>
</head>
<body>
<div class="container">
    <h1>🌐 VPN Tunneling Simulation</h1>
    <p class="ports">Server: {{server_port}} | Target: {{target_port}}</p>
    <div class="status">Status: <span id="status">🟢 Connected</span></div>

    <form id="msgForm">
        <input type="text" id="msg" placeholder="Enter message..." required>
        <button type="submit" id="sendBtn">Send</button>
    </form>
    <p id="response"></p>

    <h3>📡 Live Log</h3>
    <div class="log-box" id="log"></div>
</div>

<script>
let connected = true;

function updateLog() {
    fetch('/get_log')
    .then(res => res.json())
    .then(data => {
        const logBox = document.getElementById("log");
        logBox.innerHTML = "";
        data.forEach(item => {
            const p = document.createElement("div");
            p.classList.add("log-entry");
            if (item.includes("Received")) p.classList.add("green");
            else if (item.includes("Error")) p.classList.add("red");
            else if (item.includes("Client") || item.includes("Server")) p.classList.add("blue");
            p.textContent = item;
            logBox.appendChild(p);
        });
        logBox.scrollTop = logBox.scrollHeight;
    });
}
setInterval(updateLog, 1000);

document.getElementById("msgForm").onsubmit = function(e){
    e.preventDefault();
    const msg = document.getElementById("msg").value.trim();
    if(!msg || !connected) return;
    fetch('/send', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({msg: msg})
    })
    .then(res => res.json())
    .then(data => {
        document.getElementById("response").textContent = data.response;
        if(data.response.includes("Disconnected")){
            connected = false;
            document.getElementById("status").textContent = "🔴 Disconnected";
            document.getElementById("sendBtn").disabled = true;
            document.getElementById("msg").disabled = true;
        }
    });
    document.getElementById("msg").value = "";
};
</script>
</body>
</html>
"""

# ==========================
# Backend Logic
# ==========================
log = []
connected = True
target_server_socket = None

def target_server():
    global target_server_socket
    target_server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    target_server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    target_server_socket.bind((TARGET_HOST, TARGET_PORT))
    target_server_socket.listen(5)
    log.append(f"[Target] Listening on {TARGET_HOST}:{TARGET_PORT}")
    while connected:
        try:
            client_sock, _ = target_server_socket.accept()
            threading.Thread(target=handle_target_client, args=(client_sock,), daemon=True).start()
        except:
            break
    if target_server_socket:
        target_server_socket.close()

def handle_target_client(sock):
    try:
        data = sock.recv(1024)
        if data:
            msg = data.decode()
            log.append(f"[Target] Received: {msg}")
            sock.sendall(f"ECHO: {msg}".encode())
    except Exception as e:
        log.append(f"[Error] Target: {e}")
    finally:
        sock.close()

threading.Thread(target=target_server, daemon=True).start()

def forward_to_target(msg):
    global connected
    if msg.lower() == "end":
        connected = False
        log.append("[System] VPN Tunnel Closed")
        try:
            if target_server_socket:
                target_server_socket.close()
        except:
            pass
        return "Disconnected. Tunnel closed."

    def worker():
        try:
            log.append(f"[Client] Sending to Target: {msg}")
            target_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            target_sock.settimeout(3)
            target_sock.connect((TARGET_HOST, TARGET_PORT))
            target_sock.sendall(msg.encode())
            data = target_sock.recv(1024)
            reply = data.decode()
            log.append(f"[Server] Forwarded from Target: {reply}")
            target_sock.close()
        except Exception as e:
            log.append(f"[Error] {e}")

    threading.Thread(target=worker, daemon=True).start()
    return f"Message '{msg}' is being processed..."

@app.route("/")
def index():
    return render_template_string(HTML, server_port=SERVER_PORT, target_port=TARGET_PORT)

@app.route("/send", methods=["POST"])
def send():
    msg = request.json["msg"]
    response = forward_to_target(msg)
    return jsonify({"response": response})

@app.route("/get_log")
def get_log():
    return jsonify(log[-100:])

if __name__ == "__main__":
    def open_browser():
        time.sleep(1)
        webbrowser.open("http://127.0.0.1:5000")
    threading.Thread(target=open_browser, daemon=True).start()
    app.run(debug=False, use_reloader=False)
