import os
import socket
import threading
import paramiko
import configparser

# Load command outputs dynamically from folder
def load_command_output(folder, command):
    filename = command.strip().replace(" ", "_") + ".txt"
    filepath = os.path.join(folder, filename)

    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            return f.read()
    return f"% Unknown command: {command}\n"

class SSHServer(paramiko.ServerInterface):
    def __init__(self, folder, username, password, device_name):
        self.folder = folder
        self.username = username
        self.password = password
        self.device_name = device_name

    def check_channel_request(self, kind, chanid):
        if kind == "session":
            return paramiko.OPEN_SUCCEEDED
        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_auth_password(self, username, password):
        if username == self.username and password == self.password:
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def check_channel_shell_request(self, channel):
        # Launch interactive shell
        threading.Thread(target=self.interactive_shell, args=(channel,)).start()
        return True

    def interactive_shell(self, channel):
        prompt = f"{self.device_name}> "
        channel.send(prompt)
        while True:
            try:
                command = channel.recv(1024).decode().strip()
                if not command:
                    continue
                if command.lower() in ["exit", "quit"]:
                    channel.send("Bye!\n")
                    channel.close()
                    break
                output = load_command_output(self.folder, command)
                channel.send(output + "\n")
                channel.send(prompt)
            except Exception:
                # Client disconnected
                try:
                    channel.close()
                except Exception:
                    pass

def start_ssh_server(device_name, port, folder, username, password):
    host_key_file = f"{device_name}_rsa.key"
    if not os.path.exists(host_key_file):
        host_key = paramiko.RSAKey.generate(2048)
        host_key.write_private_key_file(host_key_file)
    else:
        host_key = paramiko.RSAKey(filename=host_key_file)

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("0.0.0.0", port))
    sock.listen(100)
    print(f"[+] SSH simulator for {device_name} running on port {port}, folder={folder}")

    while True:
        client, addr = sock.accept()
        transport = paramiko.Transport(client)
        transport.add_server_key(host_key)
        server = SSHServer(folder, username, password, device_name)
        transport.start_server(server=server)

        chan = transport.accept(20)
        if chan is None:
            continue
        # chan.close()

def run_from_config(config_file="devices.ini"):
    config = configparser.ConfigParser()
    config.read(config_file)

    threads = []
    for section in config.sections():
        port = int(config[section]["port"])
        folder = config[section]["folder"]
        username = config[section].get("username", "admin")
        password = config[section].get("password", "admin")
        t = threading.Thread(target=start_ssh_server, args=(section, port, folder, username, password))
        t.daemon = True
        t.start()
        threads.append(t)

    for t in threads:
        t.join()

if __name__ == "__main__":
    run_from_config("devices.ini")
