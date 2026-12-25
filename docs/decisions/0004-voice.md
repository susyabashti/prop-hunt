# 0004: Carry voices ourselves, made small by Opus

**Status:** decided, December 2026.

## What we decided

Team voice goes through the match server like everything else, as Opus packets of 20 ms. What to send, the order,
gaps and loudness are worked out in `game/audio/talk`. [Opus](https://opus-codec.org) 1.6.1 (BSD licence) turns sound
into about 60 bytes and back.

## Why

| | Opus and our own code | Game Center voice | A voice service |
| :--- | :--- | :--- | :--- |
| Same on every platform | Yes | Apple only | Yes |
| Who can hear | The match server decides, and it knows the teams | A second list of players to keep in step | The same |
| Where voices go | Only through the match server, encrypted | Apple | Another company |
| Tested without a microphone | Yes, in `game/tests/talk_tests.cpp` | No | No |
| Adds | One library, about 400 lines of ours | Nothing | An account and a bill |

## What this means

- **Loudspeakers can be heard by an open microphone.** With "Always on" and no headphones, teammates may hear the
  game. "Hold to talk" keeps that short.
- **Nobody can be muted one by one yet.** The volume of all voices can be turned down. This has to come before
  strangers can meet in a match.
- **Licences.** Opus and netcode ask for their licence texts to come with the app. That is open until the first release.

## What would change our minds

Echo that players complain about. Then the platform's own echo removal would sit in front of `MyVoice::feed()`.
