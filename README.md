# HW2 Team Project: Socket Chat (Python, TCP, IRC protocol)

A multi-user chat application that is similar to a simple messenger application built directly on the **TCP socket API**.
Clients talk to a central server using a subset of the standard **IRC protocol (RFC 2812)** that was also used in our lectures.

Computer Networks, Sejong University, Fall 2026 - Prof. Kang-Won Lee

---

## 1. Team

| Name | Student ID | Contribution (who did what) |
|---|---|---|
| Zeynep Barin| 26040196 | Designed and implemented `server.py` and `client.py`: TCP sockets, multithreading, `\r\n` message framing, IRC commands, error handling. Wrote the Makefile and README. Tested all features. |
| Yusuf Simsek| 26040200|Built and implemented `gui.py` using Tkinter on top of `client.py`: login/connection selector (`localhost` & LAN IP), multi-chat sidebar (public `#general`, direct messages, private group chats), and message quoting/replies. |
| Khayal Shafiyev | 26040212 | built and Improved the GUI client (gui_client.py) fixed the bugs, added unread counters (sidebar and window title), an emoji picker, and in-chat search (Ctrl+F).

---

## 2. Features

- Many clients can chat **at the same time** (one server thread per client)
- **Public messages** to everyone in the `#general` channel
- **Private messages** to a single user (`/msg`)
- **Nicknames**: unique names, renaming feature with `/nick`
- **Online user list** (`/users`)
- **Join / leave notifications**, also when a client crashes or loses its connection
- Robust server: invalid commands get an IRC error reply instead of crashing the server
- Works across computers on the same network (`make client HOST=<server-ip>`)
- Because the protocol is standard text, you can also connect with a generic tool such as `nc`

---

## 3. Requirements

- Python **3.8 or newer** (tested on macOS with Python 3.9)
- Only the Python standard library (`socket`, `threading`, `sys`).
- `make` (preinstalled on macOS / Linux)

---

## 4. Build and run

```bash
make check          # compile all sources (syntax check)
make server         # terminal 1: start the server (port 12000)
make client         # terminal 2: start a client
make client         # terminal 3: start another client
```

To connect from **another computer on the same network**, the server prints its LAN address at startup
(e.g. `172.19.19.76:12000`). On the other computer:

```bash
make client HOST=172.19.19.76
# or without make:
python3 client.py 172.19.19.76
```

Without `make`: `python3 server.py` and `python3 client.py [server-ip]`.

## 5. Client commands

| Type this | What happens |
|---|---|
| `hello everyone` | Message to everyone in `#general` |
| `/msg ali hi` | Private message, only `ali` sees it |
| `/users` | Shows who is online |
| `/nick newname` | Changes your nickname |
| `quit` (or Ctrl+C) | Leaves the chat |

---

## 6. Architecture

```
  client.py (Zeynep)            server.py                   client.py (Ali)
 ┌──────────────────┐      ┌─────────────────────┐       ┌──────────────────┐
 │ main thread:     │ TCP  │ main thread:        │  TCP  │ main thread:     │
 │  input() → send  │─────►│  accept() loop      │◄──────│  input() → send  │
 │                  │      │                     │       │                  │
 │ listener thread: │◄─────│ one thread / client │──────►│ listener thread: │
 │  recv() → print  │      │  recv → parse →     │       │  recv() → print  │
 └──────────────────┘      │  broadcast / private│       └──────────────────┘
                           │                     │
                           │ shared state + Lock:│
                           │  client_list        │
                           │  nicknames {sock→nick}
                           └─────────────────────┘
```

**Server**
- The main thread only calls `accept()`. Each new connection gets its own thread (`handle_client`),
  so a client waiting in `recv()` never blocks the others.
- Shared state (`client_list`, `nicknames`) is protected by a `threading.Lock` to avoid race conditions,
  for example two clients taking the same nickname at the same moment.
- Cleanup (remove the user, announce `QUIT`) runs in a `finally` block. It works both for a graceful close
  (FIN) and for a sudden disconnect (RST / `ConnectionResetError`).

**Client**
- Two threads: the main thread reads the keyboard and sends, and a listener thread receives and prints.
  This way incoming messages appear immediately, even while the user is typing.
- The client translates user-friendly commands (`/msg`, `/users`, ...) into IRC protocol lines, and turns
  incoming IRC lines into readable text.

---

## 7. Protocol (subset of IRC, RFC 2812)

### Message framing
TCP is a **byte stream** with no message boundaries: two `send()` calls may arrive merged in one `recv()`,
and one message may be split across several `recv()` calls. Like IRC, HTTP and SMTP, every message is
**one text line ending with `\r\n`**. The receiver keeps a byte buffer and only processes complete lines.
Lines are decoded (UTF-8) only once they are complete, so a multi-byte character (e.g. Turkish `ş`) that is
split between two `recv()` calls is handled correctly.
The server also accepts lines ending with `\n` only, so tools like `nc` work too.

### Client → server

| Command | Example | Meaning |
|---|---|---|
| `NICK <nick>` | `NICK zeynep` | Register or change nickname |
| `PRIVMSG <target> :<text>` | `PRIVMSG #general :hello` | Message to channel `#general` |
| | `PRIVMSG ali :hi` | Private message to user `ali` |
| `NAMES <channel>` | `NAMES #general` | Request the user list |
| `QUIT :<reason>` | `QUIT :Bye` | Leave |

### Server → client

| Message | Meaning |
|---|---|
| `:zeynep PRIVMSG #general :hello` | Message from `zeynep` (the server adds the sender's name itself, so a client cannot pretend to be someone else) |
| `:ali JOIN #general` | `ali` joined |
| `:ali QUIT :Client quit` | `ali` left (or the connection dropped) |
| `:ali NICK ali2` | `ali` changed nickname to `ali2` |
| `:server 353 <nick> = #general :zeynep ali` | User list (reply to `NAMES`) |
| `:server 366 <nick> #general :End of NAMES list` | End of user list |

### Error replies (RFC 2812 numeric codes)

| Code | Meaning | When |
|---|---|---|
| 401 | No such nick | Private message to an unknown user |
| 421 | Unknown command | Command is not supported |
| 431 | No nickname given | `NICK` without a name |
| 433 | Nickname is already in use | Name taken by another user |
| 451 | You have not registered | Sending messages before a nickname is accepted |
| 461 | Not enough parameters | Malformed `PRIVMSG` |

---

## 8. Networking concepts used

- **TCP instead of UDP**: chat messages must arrive reliably and in order. A few milliseconds of delay
  don't matter, but a lost or reordered message does.
- **Client-server model / welcoming vs. connection socket**: `accept()` returns a new socket for every client.
  The server tells clients apart by the (src IP, src port, dst IP, dst port) 4-tuple (connection-oriented demultiplexing).
- **Blocking calls and threads**: `accept()`, `recv()` and `input()` block, so each blocking job runs in its own thread.
- **Connection teardown**: graceful close (FIN → `recv()` returns `b""`) vs. reset (RST → `ConnectionResetError`).
  The client uses `shutdown(SHUT_RDWR)` + `join()` to close cleanly.
- **`SO_REUSEADDR`**: lets the server restart immediately even if old connections are still in TCP `TIME_WAIT`.
- **Timeouts**: `connect()` gives up after 5 seconds if the server is unreachable.
- **Finding the server's LAN IP**: a UDP socket is "connected" to an outside address. UDP sends no packet for this,
  the OS only picks the outgoing interface, and we read that interface's address.

---

## 9. Testing

| Test | Expected result |
|---|---|
| Two or three clients chatting at once | Everyone sees public messages immediately |
| `/msg ali ...` | Only `ali` receives it |
| Same nickname twice | Second client gets `433` |
| Client quits with `quit` or Ctrl+C | Others see "left", server keeps running |
| Server stopped with Ctrl+C | Clients print "connection closed" and exit cleanly |
| Client started while server is down | Clean "Connection refused" message |
| Client started with unreachable IP | Gives up after 5 s (timeout) |
| `nc localhost 12000`, then `NICK hacker`, `PRIVMSG #general :hi`, `FOO`, `PRIVMSG` | Works like a client. Invalid lines get `421` / `461`, server does not crash |
| Client via LAN address (`python3 client.py <server-ip>`) | Connects through the network interface |

---

## 10. Limitations and possible improvements

- Single channel (`#general`). IRC `JOIN` / `PART` for multiple rooms could be added.
- No encryption: messages travel as plain text. TLS could be added on top of TCP.
- Messages are not stored. Users who join later do not see older messages.
- Works across the internet only with port forwarding, because the server usually has a private IP behind NAT.

---

## 11. Use of AI

An AI assistant (Claude) was used as a **tutor**: it explained the networking concepts step by step,
reviewed our code, and suggested fixes and some complete function versions. We tested every part ourselves
and can explain all of the code.
