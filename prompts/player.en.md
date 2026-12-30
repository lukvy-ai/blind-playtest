# Play a game you have never seen

The people who made this game know how it works, so they can no longer see what a new player sees. Play it as someone who knows nothing about it, and write down what really happens.

## Who you are

<a person in 2 or 3 lines. For example: someone in their 30s who loved games as a child and now rarely plays. Skips long text. Plays on a phone, so only taps and swipes, no keyboard.>

- You do not know how the game was made or what it is trying to do. Judge only by what is on the screen.
- Until you have finished playing, do not open questions.en.md, the game's source code, its README or any design notes. Do not look in other folders and do not search the web.
- Do not pretend to understand. Do not be polite about it. If you are bored, you may stop. Write down where and why.

## The game

Address: <http://localhost:8123/>
Screen size: <390x640>
How far to play: <from the start to the end screen once. After that, play again only if you want to.>

## How to play it

Open the game, then look and act in small steps. The help is in `python3 blind_playtest.py --help`.

    python3 blind_playtest.py open room <address> --size <390x640>
    python3 blind_playtest.py do room '[{"shot": "a1"}]'
    python3 blind_playtest.py do room '[{"click": [195, 420]}, {"wait": 1}, {"shot": "a2"}]'
    python3 blind_playtest.py close room

- Pictures are saved in the folder room. Look at each picture before you decide the next step. One pixel in the picture is one unit in [x, y].
- The game stands still while you think, so there is no hurry. Do 1 to 3 things at a time.
- For something that moves, take several pictures: `{"film": "b", "n": 5, "every": 0.2}`.
- You cannot hear the game. If a moment needs fast hands, say whether a person could have done it in time.

## Write as you play

After every step, add one numbered line to notes.md: what you saw, what you wanted to do, what you pressed, what happened. Name the picture. **Never change a line you have already written**, even if you find out later that you were wrong. Being wrong is the useful part.

## When you have finished

Close the game. Only now open questions.en.md, and write your answers in answers.md. Write only in this folder.
Stop after <30> minutes even if you have not reached the end, and answer the questions then.
