# 0002: Use netcode for connections, not GameNetworkingSockets

**Status:** decided, December 2026. Replaces the transport named in the first networking design.

## What we decided

[netcode](https://github.com/mas-bandwidth/netcode) (BSD licence) carries the traffic: encrypted
connections over UDP. Our own small layer on top, `game/net/steady.*`, resends what must arrive and
keeps it in order. Everything the game does goes through the two interfaces in `game/net/link.h`, so
the library can be replaced without touching the game.

## Why

The first design named GameNetworkingSockets. On Apple silicon it needs OpenSSL, Protocol Buffers
and Abseil built and shipped with the app, for every platform we add. netcode is two C files with its
encryption included.

| | netcode and our layer | GameNetworkingSockets |
| :--- | :--- | :--- |
| Encrypted | Yes | Yes |
| Only invited players can connect | Yes, a token is needed to connect at all | Certificates, which we would have to issue |
| Messages that must arrive | Our layer, 150 lines, tested at 20% loss | Built in |
| Also needs | Nothing | OpenSSL, Protocol Buffers, Abseil |
| Connects two homes without a server between them | No | Yes, with a signalling service we would run |

## What this means

- **Dedicated servers** are how online matches work, as designed. Players connect out to them, so
  home routers are no obstacle.
- **Hosting from the app** works on the same network. Over the internet, the host's router has to
  forward the port, or the host uses a dedicated server.

## What would change our minds

Wanting friends to host for each other over the internet without any server of ours. [0005](0005-online-lobbies.md)
decided that they meet on ours.
