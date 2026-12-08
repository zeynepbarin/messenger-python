# Çok client'lı chat server
# TCP + threads + IRC (RFC 2812) NICK, PRIVMSG, NAMES, QUIT
from socket import *
import threading



SERVER_PORT = 12000
CHANNEL = "#general"      # genel chat odamız
client_list = []          # client socket listesi
nicknames = {}            # soket → kullanıcı adı
lock = threading.Lock()   # client_list ve nicke aynı anda tek thread

def send_line(sock, line):
    # Bir satırı sonuna \r\n ekleyip gönderir bunun amacı bazen text bölünürken saçma yerlerden bölebiliyormuş 2. derste bunu öğrendik (IRC / RFC 2812 kuralı)
    sock.send((line + "\r\n").encode())


def broadcast(text, sender_socket):
    # Gönderen hariç herkese gönder
    with lock:
        targets = list(client_list)   # listenin KOPYASI → kilidi kısa tut
    for client in targets:
        if client != sender_socket:
            try:
                send_line(client, text)
            except OSError:
                pass   # bu client kopmuş; temizliği kendi garsonu yapacak


def send_private(target_nick, line, sender_socket):
    # Adı target_nick olan kişiyi bul ve sadece ona private mesaj gönder
    target_sock = None
    with lock:
        for sock, nick in nicknames.items():
            if nick == target_nick:
                target_sock = sock
                break

    if target_sock is None:
        send_line(sender_socket, f":server 401 {target_nick} :No such nick")
        return
    try:
        send_line(target_sock, line)
    except OSError:
        pass


def handle_line(connection_socket, message):
    # Client'tan gelen TEK bir IRC satırını işliyoruz
    parts = message.split(" ", 1)
    command = parts[0].upper()
    name = nicknames.get(connection_socket, "*")#adı yoksa "*" koyuyoruz
#ad alma / değiştirme
    if command == "NICK":
        if len(parts) < 2 or parts[1].strip() == "":
            send_line(connection_socket, ":server 431 :No nickname given")
            return
        new_nick = parts[1].strip()

        with lock:   # başta kullanan var mı bu adı kontrolü ve yazma TEK seferde (race condition yok)
            taken = new_nick in nicknames.values()
            old_nick = nicknames.get(connection_socket)
            if not taken:
                nicknames[connection_socket] = new_nick

        if taken:
            send_line(connection_socket, f":server 433 {name} {new_nick} :Nickname is already in use")
            return

        print("Kullanıcı adı:", new_nick)
        if old_nick is None:
            broadcast(f":{new_nick} JOIN {CHANNEL}", None) # ilk kez giriyorsa katıldı mesajı ilettik  → katıldı
        else:
            broadcast(f":{old_nick} NICK {new_nick}", None)# isim değiştiyse isim değişti yazdık kullanıcı ztn önceden app te vardı

#PRIVMSG: herkese ya da tek kişiye mesaj
    elif command == "PRIVMSG":
        if connection_socket not in nicknames:
            send_line(connection_socket, ":server 451 :You have not registered")
            return
        if len(parts) < 2 or " :" not in parts[1]:
            send_line(connection_socket, ":server 461 PRIVMSG :Not enough parameters")
            return
        target, text = parts[1].split(" :", 1)
        out = f":{name} PRIVMSG {target} :{text}"
        if target == CHANNEL:
            broadcast(out, connection_socket)
        else:
            send_private(target, out, connection_socket)

    #NAMES: kim çevrimiçi yazdırır 
    elif command == "NAMES":
        with lock:
            names = " ".join(nicknames.values())
        send_line(connection_socket, f":server 353 {name} = {CHANNEL} :{names}")
        send_line(connection_socket, f":server 366 {name} {CHANNEL} :End of NAMES list")
# QUIT: çıkışı başlatıyor ama burada bitmiyor. Asıl temizlik bağlantı kapanınca (finally) ---
    elif command == "QUIT":
        pass

    # chat in önerisiydi bu kullanıcı eğer bilinmeyen impliment edilmemiş bir komut girerese Bilinmeyen komut uyarısı ---
    else:
        send_line(connection_socket, f":server 421 {command} :Unknown command")


def handle_client(connection_socket, client_address):
    # TEK bir müşterinin garsonu: byte'ları alır satırlara böler handle_line'a verir
    print("Bağlandı:", client_address)
    buffer = b""

    try:
        while True:
            data = connection_socket.recv(1024)
            if data == b"":                 
                break
            buffer += data

            # \n'e göre böl, sondaki \r'yi at → hem "\r\n" hem "\n" kabul edilir
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                message = line.rstrip(b"\r").decode(errors="replace")
                if message == "":
                    continue
                print(f"Gelen satır ({client_address[1]}):", message)
                handle_line(connection_socket, message)

    except OSError as e:    # sert kopuş (RST), kırık bağlantı vb.
        print("Bağlantı koptu:", client_address, e)
    finally:   # her durumda: masayı topla
        print("Ayrıldı:", client_address)
        with lock:
            if connection_socket in client_list:
                client_list.remove(connection_socket)
            nick = nicknames.pop(connection_socket, None)
        if nick is not None:
            broadcast(f":{nick} QUIT :Client quit", connection_socket)
        connection_socket.close()


def get_local_ip():
    # Bu bilgisayarın ağdaki IP adresini bulur (başka bilgisayarlar buna bağlanacak).
    # UDP soketiyle connect()
    # işletim sistemi sadece hangi ağ arayüzünü kullanacağını seçer, biz onun adresini okuruz.
    s = socket(AF_INET, SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()
# kapı görevlisi 
server_socket = socket(AF_INET, SOCK_STREAM)
server_socket.setsockopt(SOL_SOCKET, SO_REUSEADDR, 1)   # TIME_WAIT'teki portu tekrar kullan
server_socket.bind(('', SERVER_PORT))
server_socket.listen(5)
print(f"Server hazır → aynı bilgisayardan: localhost:{SERVER_PORT}  |  ağdan: {get_local_ip()}:{SERVER_PORT}")

try:
    while True:
        connection_socket, client_address = server_socket.accept()
        with lock:
            client_list.append(connection_socket)
        t = threading.Thread(target=handle_client, args=(connection_socket, client_address), daemon=True)
        t.start()
except KeyboardInterrupt:
    print("\nServer kapatılıyor...")
finally:
    server_socket.close()
