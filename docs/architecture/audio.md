# Sound

Everything the player hears is worked out in `game/audio`, the same on every platform. The platform opens
its sound output and asks for samples.

```mermaid
flowchart LR
    match["match: events, HUD, map"] --> sounds["match_sounds: which sound, when"]
    sounds --> voices["voices: where each one is"]
    voices --> hearing["hearing: distance, sides, walls"]
    hearing --> mixer["mixer: adds it all up"]
    sounds --> music["music: which piece, on the beat"] --> mixer
    mixer --> room["room: echo"] --> out["platform's sound output"]
```

## Two threads

The game decides 60 to 120 times a second what should be heard. The system's sound thread needs new samples
about every 10 milliseconds and must never wait. So the game puts orders in a queue, and `Mixer::render()`
takes them out. It takes no locks and asks for no memory. Between two orders the mixer moves levels, delays
and filters smoothly, so nothing clicks.

## From a place to two ears

| Step | What it does | Where |
| :--- | :--- | :--- |
| Distance | Each sound says how far it carries. Far away it also loses treble | `hear()` |
| Sides | The far ear hears it up to 0.7 ms later, quieter and duller. Behind you it is a little duller too | `hear()` |
| Walls | Rays through the map. A door takes a little, a thick wall nearly all the treble. Near a corner or a doorway the sound opens up step by step | `blocked_between()` |
| Echo | Every place answers in its own way, see below | `room.cpp` |
| Together | Levels from the settings, hushing, ringing ears, and a limiter so it never distorts | `mixer.cpp` |

Loose objects never muffle anything. If they did, a player could hear where a barrel stands that they have
not seen yet. The small things that scatter are heard only from what is on screen as well. For the same reason sounds only use what the player's own machine was told, and that is a
place somewhat off for the sounds of Props. [Networking](networking.md) has the rules.

## Places

A zone in `map.json` names one of these in `sound`:

| `sound` | Answer | Always there | Now and then |
| :--- | :--- | :--- | :--- |
| `plaza` | One short, airy echo from across the square | Warm air, leaves, cicadas | A bell, a creak |
| `interior` | Warm and boxy | A quiet room, the street behind the shutters | Creaking wood |
| `stone` | Tight and ringing | Cool, still air | Drips |
| `attic` | Wood, a little larger | Wind at the skylight, a clock a few rooms away | Creaks, a spring toy |
| `harbor` | Open, almost none | Water against the pier | Gulls, rigging |

An unknown name sounds like `plaza`. Lamps that flicker also burn audibly from close by. A map can put a
`fountain`, `gears` or a `lantern` anywhere with its `sounds` list.

## Sounds that last

A place has loops that never stop, and `Voices::keep()` starts them once. What somebody does for a while,
such as sliding, is a loop too, but nobody knows beforehand how long it takes. Call `Voices::go_on()` every
frame with where they are and how fast. The loop begins with the first call, follows them, gets lower and
quieter as asked, turns into another sound when the ground changes, and fades out when the calls stop.

## Whistles

All Props whistle at the same moment. The game spreads them a third of a second apart, in a random order,
so the ear can tell them apart. Each is 3 to 6% higher or lower. They carry further than other sounds and
get through walls better, so a Hunter always hears that there is one, and roughly where. Meanwhile the
music and the sounds of the place step back by 5 dB.

## Talking to your team

```mermaid
flowchart LR
    mic["platform's microphone"] --> mine["MyVoice: when to send, how loud"] --> small["speech_codec: 60 bytes"] --> server["server: only to the team"]
    server --> theirs["TheirVoices: order, gaps, delay"] --> mixer["mixer"]
```

`game/audio/talk.h` does everything but opening the microphone.

- **Off until the player turns it on**, in Settings under Sound. The system then asks whether the game may use the
  microphone. While it is off the microphone stays closed. The key for talking only says how to turn it on.
- **Hold to talk** sends only what is said while the key is down. The microphone opens the first time and closes 30
  seconds after the last, because opening it each time would cost the first word.
- **Always on** sends only speech. It learns how loud the room is, and keeps 60 ms from before so that no word loses
  its beginning.
- Everyone is brought to about the same loudness. The music steps back while somebody talks. Voices have no place in
  the world, so nothing about them tells where anyone is.
- A voice is heard about a tenth of a second after it was said, plus the way there. A lost message is made up from
  the one after it.
- The mark beside a name follows the messages that reach the server, so your own shows that you are heard.
- **One teammate can be muted**, in the lobby and in the scores. `Session::mute()` drops their messages on arrival, so
  nobody else is told, and forgets it when they leave.

`GameAudio::talk()` runs all of it once a frame. While `wants_microphone()`, a platform hands what the microphone hears
to `my_voice().feed()`, at any rate. On a Mac that is `platforms/macos/audio/microphone`.

## Menus

A widget reports what the player did with it as a `Cue`: pointed at, pressed, switched on, and so on. When
several happen in one frame, one is heard. `menu_sounds.cpp` turns that into a sound, and adds what happens
around the player: a match is found, a friend comes in, something went wrong. A new button needs nothing. A
new kind of widget calls `Ui::cue()`.

## Menus read aloud

With this option on, a voice says which screen is open, what has the focus or lies under the pointer, each new value,
and what happens: in the lobby, during a match, and in the scores while they are held open. `game/ui/read_aloud.cpp`
puts all of it in order, and `Interface::take_lines()` hands it over as text. The platform only has to speak it. On a
Mac that is `platforms/macos/audio/system_voice`, with the voice of the system and, when VoiceOver is on, the voice
and speed chosen there. VoiceOver also turns the option on when the game starts for the first time.

- **Something new needs a name.** Buttons and links take theirs from their label. Everything else calls `Ui::name()`
  right after it is drawn, and `Ui::value()` if it has one. A test moves through every screen and fails when something
  stays silent.
- **The voice says what the screen shows**, never more, so nobody learns more than the others by listening. Living
  Props' forms are as secret as in the scores.
- **Results wait for the last catch.** Before it the voice says only the headline, then who was caught, then the rest.
- **What the player did cuts off what is being said.** Everything else waits its turn. For a Hunter it also waits until
  a whistle is over, and the music makes room.
- What changes with every step or shot stays silent: the aim point, hits, and what a Prop could copy.

## Once a frame

    audio.in_match(settings, session, seconds);   // Or in_menus(settings, seconds).
    audio.interface({ui.take_cue(), requests, menu, in_match}, seconds);

Call these after the session and the interface have moved on, and before the requests are answered, because an
answer may end the match. Keep calling them while the window is covered and the match goes on.

## Music

In a match all music runs at 120 beats a minute, so a second is two beats. It is timed by samples played and
not by frames drawn. The chase begins on a beat of the hunt when a living Prop is hit within 25 metres, and
ends 7 seconds after the last hit.

Settings has one volume for all music and a share of it for each moment: main menu, hiding, hunt and chase, last 30
seconds, round over, match over (`MusicShares`). A piece at zero still plays, silently, so turning it up in the
middle brings it in at the right place.

## The list of sounds

`content/audio/sounds.json` has every sound with its files, its volume group (`bus`), how far it carries
(`near`, `far`, `falls`, `walls`), how much its pitch may change each time, and what gives way when more than
64 play at once. The scripts that make the sounds write it. A sound whose file is missing is simply not heard.

`lead` is how long after its start a sound lands: a magazine scrapes before it clicks. `Voices::play_or_wait` starts it
that much earlier, so the times in `match_sounds.cpp` are the moments when things touch, as in the animations.

## Checking it without ears

`audio_tests` measures levels, sides, walls, echoes and beats. `match_sound` plays a practice match and
writes what the player would have heard to a `.wav` file:

    build/game/match_sound heard.wav hunter 120

`shooting_range` fires every weapon outside, in a room and at a distance, and writes a `.wav` file for each:

    build/game/shooting_range FOLDER content
