# The example: Toast

Spoilers below. If you want to play it yourself first, open `toast/index.html` in a browser.

Toast is a one-minute game I made only for this repository. You toast bread, take it out when it is golden, and ring a bell to serve it. The bell has no label and the game never mentions it. I left it like that on purpose, to see whether a blind player would get stuck there.

Before the runs I decided to do two and to publish both, whatever happened. I added a third to check the steps in the Japanese README. `runs/` has what the players wrote and the pictures the tool saved for them. Nothing in it has been edited.

| | Player 1 | Player 2 | Player 3 (in Japanese) |
|---|---|---|---|
| AI | Claude Code 2.1.358, Claude Opus 5.6, medium effort | Codex CLI 0.177.3, gpt-6.2-sol, medium effort | Claude Code 2.1.358, Claude Opus 5.6, medium effort |
| Notes | [17 lines](runs/player1/notes.md) | [41 lines](runs/player2/notes.md) | [21 lines](runs/player3-ja/notes.md) |
| Answers | [answers](runs/player1/answers.md) | [answers](runs/player2/answers.md) | [answers](runs/player3-ja/answers.md) |
| Served | 9 slices | 9 slices | 8 slices |

**I was wrong about the bell.** All three players guessed what it was for as soon as the first slice was on the plate.

They found things I had not seen as problems:

- **The toaster ignores you when the plate is full.** The plate holds three. Player 1 tapped the toast with three on the plate, and it stayed in and went on browning. "Did my tap miss, or is it stuck?" (line 14). The plate does shake for half a second, but the notes do not mention it.
- **Burnt toast can count.** Players 1 and 3 took out a dark slice that was already smoking. It looked golden on the plate and scored a point (lines 7 and 8 of both). In the code the smoke starts at 6 seconds, but a slice is good until 6.8.
- **Half of the lever is dead.** Player 2 tapped the lever and nothing happened (line 11). The lever is drawn from x = 285 to 303, but the toaster only accepts taps left of x = 295. The player tapped at 295.
- **Golden is hard to judge.** Every player lost a slice that looked golden, or close to it (line 11 of player 1, line 40 of player 2, line 14 of player 3).

I have not fixed any of this, so the game still matches the notes. The tool has changed a little since the runs: it now handles alert boxes and frames, stops CSS animations in another way, sends better key codes, and keeps the game when a command is cut off. Toast does not depend on any of these.

No player found everything. Only Player 1 tapped the toaster with a full plate, and only Player 2 hit the dead half of the lever.

Player 2 started with the game already open, because Codex runs commands in a sandbox (see the main README). That is the only difference between the two `player.en.md` files. Both were filled in from `../prompts/player.en.md`.
