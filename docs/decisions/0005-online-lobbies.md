# 0005: Matches between homes run on our own servers

**Status:** decided, December 2026, starting with friends who invite each other.

## What we decided

A small service of our own, in Go, opens a lobby on a machine of ours and hands out a six-letter code. Everyone
connects out to that machine. [Online lobbies](../architecture/online-lobbies.md) has the details.

## Why

| | Our own servers | A player's computer, through a relay | A hosting platform for games |
| :--- | :--- | :--- | :--- |
| Fair | Nobody can change the match | The host's computer knows every hidden Prop | Nobody can change the match |
| When the host leaves | The match goes on | It ends | It goes on |
| Works from any home | Yes | Yes, with a relay we would pay for | Yes |
| Same on every platform | Yes | Yes | Yes |
| Costs | A machine each month | Traffic | More for each match, less work |
| Ties us to a company | No, any Linux machine will do | No | Yes |

Go, because the service is a small web server: HTTPS certificates, JSON and running programs are in its library, and
it is one file to install. The match server stays C++, because it is the shared game code.

## What this means

- Hosting inside the app stays, for practice and for friends on the same network.
- A match server and the games in it must have the same version, so both are updated together. Matches that are going
  on can end first.

## What would change our minds

So many players in so many regions that starting and stopping machines becomes the work. Then a hosting platform can
take the place of `starter` in `services/lobby/match.go`, and the games do not notice.
