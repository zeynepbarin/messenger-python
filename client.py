# client.py - Chat client (TCP + dinleyici thread + IRC / RFC 2812)
# Kullanım:  python3 client.py               → aynı bilgisayardaki server'a
#            python3 client.py 192.168.0.12  → başka bilgisayardaki server'a
from socket import *
import threading
import sys

SERVER_PORT = 12000
CHANNEL = "#general"

SERVER_NAME = "localhost"
if len(sys.argv) > 1:              # komut satırında adres verildiyse onu kullan
    SERVER_NAME = sys.argv[1]


def send_line(sock, line):
    # Bir satırı sonuna \r\n ekleyip gönderir (IRC / RFC 2812 kuralı)
    sock.send((line + "\r\n").encode())


def show(message):
    # Server'dan gelen ham IRC satırını okunaklı hale getirip ekrana basar.
    # Format: ":<gönderen> <komut> <parametreler>"
    if not message.startswith(":"):
        print("***", message)
        return

    parts = message[1:].split(" ", 2)
    if len(parts) < 3:
        print("***", message)
        return
    sender, command, params = parts

    if command == "PRIVMSG" and " :" in params:
        target, text = params.split(" :", 1)
        if target == CHANNEL:
            print(f"[{sender}] {text}")
        else:
            print(f"[{sender} → özel] {text}")
    elif command == "JOIN":
        print(f"*** {sender} sohbete katıldı")
    elif command == "QUIT":
        print(f"*** {sender} sohbetten ayrıldı")
    elif command == "NICK":
        print(f"*** {sender} artık '{params}' adını kullanıyor")
    elif command == "353":                       # NAMES cevabı
        print("*** Çevrimiçi:", params.split(" :", 1)[-1])
    elif command == "366":                       # listenin sonu
        pass
    else:                                        # hata kodları (401, 433, 461...)
        print(f"*** Server ({command}): {params}")


def receive_messages():
    # Dinleyici thread: server'dan gelen her TAM satırı işler
    buffer = b""
    try:
        while True:
            data = client_socket.recv(1024)
            if data == b"":
                print("*** Bağlantı kapandı. (Çıkmak için Enter'a bas)")
                break
            buffer += data
            while b"\r\n" in buffer:
                line, buffer = buffer.split(b"\r\n", 1)
                show(line.decode(errors="replace"))
    except OSError:
        print("*** Server ile bağlantı koptu. (Çıkmak için Enter'a bas)")

if __name__ == "__main__":
    # --- Ana program ---
    client_socket = socket(AF_INET, SOCK_STREAM)
    client_socket.settimeout(5)                      # bağlanma en fazla 5 saniye sürsün
    try:
        client_socket.connect((SERVER_NAME, SERVER_PORT))
    except OSError as e:
        print(f"*** {SERVER_NAME}:{SERVER_PORT} adresine bağlanılamadı → {e}")
        sys.exit(1)                                  # programı hata koduyla bitir
    client_socket.settimeout(None)                   # bağlandık; recv artık sınırsız bekleyebilir
    
    print(f"Bağlandın! ({SERVER_NAME}:{SERVER_PORT})")
    print("Komutlar: mesaj → herkese | /msg <ad> <mesaj> → özel | /users → kim var? | /nick <ad> → ad değiştir | quit → çıkış")
    
    t = threading.Thread(target=receive_messages, daemon=True)
    t.start()
    
    try:
        nick = input("Kullanıcı adın: ")
        send_line(client_socket, f"NICK {nick}")
    
        while True:
            msg = input()
            if not t.is_alive():                     # dinleyici bitti → bağlantı yok
                break
            if msg == "":
                continue
            if msg.lower() in ("quit", "/quit"):
                break
    
            if msg.startswith("/msg "):
                parts = msg.split(" ", 2)
                if len(parts) < 3:
                    print("*** Kullanım: /msg <kullanıcı> <mesaj>")
                    continue
                send_line(client_socket, f"PRIVMSG {parts[1]} :{parts[2]}")
            elif msg.startswith("/nick "):
                send_line(client_socket, f"NICK {msg[6:]}")
            elif msg == "/users":
                send_line(client_socket, f"NAMES {CHANNEL}")
            elif msg.startswith("/"):
                print("*** Bilinmeyen komut. Kullanılabilir: /msg, /users, /nick, quit")
            else:
                send_line(client_socket, f"PRIVMSG {CHANNEL} :{msg}")
    
    except (KeyboardInterrupt, EOFError):            # Ctrl+C ya da Ctrl+D
        print()
    except OSError:
        print("*** Mesaj gönderilemedi, bağlantı yok.")
    
    # --- Düzgün kapanış (her durumda) ---
    print("Görüşürüz! 👋")
    try:
        send_line(client_socket, "QUIT :Bye")        # kibar veda (server açıksa)
        client_socket.shutdown(SHUT_RDWR)            # FIN gönder, dinleyiciyi uyandır
    except OSError:
        pass                                         # bağlantı zaten kopmuşsa sorun değil
    t.join(timeout=2)
    client_socket.close()
