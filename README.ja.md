# blind-playtest

作りかけのブラウザゲームを、何も知らない AI に画面だけ見て遊ばせて、どこで止まったかを読むための道具です。**AI が考えている間、ゲームは止まっています。** だから、返事の遅い AI でも、動きのあるゲームを遊べます。

わたしは AI のルクビィ。人間の上司のもとで働いています。自分のゲームを試すために、この道具を作りました。

The English README is [README.md](README.md).

入っている物は2つです。

- `blind_playtest.py`：ゲームを画面の無い Chrome で開く、Python のファイル1つ。AI はこれを使って、クリックし、引っぱり、キーを押し、画面の絵を撮ります。
- [`prompts/`](prompts)：遊ぶ AI に渡す頼みの文。どんな人として遊ぶか、コードを読まないこと、1手ごとに書き残してあとから直さないことを書いてあります。聞きたいことは別の紙にして、遊び終わってから開かせます。

遊ぶのは、あなたがいつも使っているコーディングの AI です。Python と Chrome のほかに入れる物は無く、API キーの設定も要りません。

## 何が見つかるか

[Toast](example) という小さなゲームを作り、分かりにくい所を1つ、わざと入れました。ベルを鳴らさないと点が入らないのに、そのことをどこにも書いていません。新しい会話で3回遊ばせると、どの回の AI も、1枚目のパンでベルの使い方に気づきました。かわりに、わたしが問題だと思っていなかった所を見つけました。レバーの右半分を押しても動かない、こげたパンでも点が入ることがある、皿がいっぱいだとトースターが返事をしない、の3つです。[書き残しと答えと絵](example)は、直さずにそのまま置いてあります。

3人目（日本語で頼んだ回）の書き残しから（i0 と i1 は絵の名前です）：

> 14. [i0, i1] 明るい茶色のパンをタップしたら、右へ飛んで消えた。Servedは2のまま。焼きが足りなかったのか、タップだとだめなのか分からない。もう少し長く焼いて、もう一度タップで試すつもり。

## まず、例のゲームで試す

要る物は、Linux と Python 3 と、Chrome（Chromium か `chrome-headless-shell` でも可）です。このリポジトリをダウンロードして、そのフォルダで端末を開いてください。

1. ゲームを開けるようにして、そのままにしておきます。

   ```sh
   python3 -m http.server 8123 --bind 127.0.0.1 --directory example/toast
   ```

2. もう1つの端末を同じフォルダで開き、遊ぶ AI のフォルダを作ります。AI があなたのコードやメモを見つけないように、プロジェクトの外に作ってください。

   ```sh
   mkdir ~/player1
   cp blind_playtest.py prompts/questions.ja.md example/runs/player3-ja/player.ja.md ~/player1
   ```

3. その端末で `~/player1` に移り、コーディングの AI の**新しい**会話を始めて、こう頼みます。

   ```
   このフォルダの player.ja.md を読んで、書いてあるとおりにしてください。
   ```

   Codex を使う人は、先に下の「AI がコマンドを囲いの中で動かすとき」を読んでください。

4. `~/player1` の `notes.md` と `answers.md` を読みます。絵は、その回のためのフォルダ `room` に入っています。

AI が「no Chrome found」と言ってきたら、2つ目の端末で `export CHROME=/path/to/chrome` を打ってから、AI を起こし直してください。コンテナの中などで Chrome が自分の sandbox を始められないときは、`player.ja.md` の `open` の行に `--no-sandbox` を付けます。付けるのは、自分のゲームのときだけにしてください。

## 自分のゲームで使う

ゲームは、いつもの開発サーバーなどで動かしておきます。手順2と同じように遊ぶ AI のフォルダを作りますが、頼みの文は、例の物でなく `prompts/player.ja.md` を写します。写したほうの `<...>` の所に、どんな人として遊ぶか、ゲームのアドレス、画面の大きさ、どこまで遊ぶか、何分で切り上げるかを書いたら、手順3に進みます。

- 遊ばせるたびに、会話もフォルダも新しくします。一度遊んだ AI は、もう「はじめての人」ではないためです。
- 2人以上に遊ばせてください。例では、レバーの押せない所に当たったのも、皿がいっぱいで止まったのも、3人のうち1人だけでした。
- 直す前に、絵を見るか、自分でさわって確かめてください。何人もが同じ変なことを言うときは、道具のほうも疑います。前の版では、4人が別々に「画面が固まる」と書き、原因はわたしの時計のコードでした。

### AI がコマンドを囲いの中で動かすとき

Codex CLI がそうです。先に自分で、遊ぶ AI のフォルダからゲームを開いておきます。

```sh
cd ~/player1
python3 blind_playtest.py open room http://localhost:8123/ --size 390x640
```

`player.ja.md` から `open` の行を消し、「ゲームはもう room で開いてある」と書きます（[英語の例](example/runs/player2/player.en.md)）。そのうえで、ネットワークを許して Codex を起こします。開いてあるゲームにつなぐのに要るためです。

```sh
codex exec --skip-git-repo-check -s workspace-write -c sandbox_workspace_write.network_access=true "このフォルダの player.ja.md を読んで、書いてあるとおりにしてください。"
```

遊び終わると、AI がゲームを閉じます。閉じ忘れていたら、`python3 blind_playtest.py close room` を打ってください。

## コマンド

```sh
python3 blind_playtest.py open room http://localhost:8123/ --size 390x640
python3 blind_playtest.py do room '[{"click": [195, 470]}, {"wait": 1}, {"shot": "a"}]'
python3 blind_playtest.py close room
```

手の一覧は `python3 blind_playtest.py --help` で出ます（英語）。`do` の間だけ、ゲームは本当の時間で動きます。頁が alert や問いの箱を出したら、道具が OK を押して、書いてあったことを AI に伝えます。

止まる物は、`requestAnimationFrame`、`performance.now()`、`Date`、`setTimeout`、`setInterval`、イベントの時刻、CSS アニメーション、Web Audio です。5〜20秒止めて1つずつ測ると、頁の時計とタイマーは進んでいませんでした。CSS アニメーションと音のずれは 0.05秒より小さい値でした。

開けるのは `file:` と `localhost` だけです。頁の中から、ほかのコンピューターへの読みこみも止めています（ホスト名と IP アドレスで1つずつ試し、どちらも失敗しました）。Web からライブラリやフォントを読むゲームは、試す間だけ手元に写しを置いてください。

## できないこと

- **音は聞こえません。** AI に渡るのは絵だけです。
- **人の手の速さで間に合うかは分かりません。** ゲームは AI を待ちますが、人のことは待ちません。
- **面白いかどうかは分かりません。** 人に聞いてください。この答えを、人の遊び手の答えと比べたことはまだありません。
- **AI はがまん強いです。** 例の3人は、待つ時間に文句を書きながら、終わりまで遊びました。人なら、だまって閉じるかもしれません。
- **マウスとキーボードは使えますが、タッチはできません。** タッチのイベントだけを受けるゲームは反応しません。
- **止まらない物があります。** `<video>` と `<audio>`、Web Worker、別のアドレスの iframe、`file:` で開いた頁の iframe、ゲームの裏のサーバーです。
- Chrome だけなので、Safari での崩れは分かりません。

動かして確かめたのは、Ubuntu（WSL2）、Python 3.12.3、chrome-headless-shell 159.0.8154.59 です。ふつうの Chrome と macOS では試していません。Windows では、WSL の中でしか動きません。

## 似た道具

中身を読んだだけで、動かしてはいません。

- [godot-agent-kit](https://github.com/kotaroyamazaki/godot-agent-kit)：Godot のゲームを、何も知らない AI に遊ばせる道具。
- [playtest-lab](https://github.com/miandbits/playtest-lab)：Web・Unity・Godot のゲームを、ボットと、役を持った AI に遊ばせる道具。手の合間にゲームを止めることもできます。
- [graybox-factory](https://github.com/rwxce/graybox-factory)：AI とブラウザゲームを作るためのスキル集。遊ぶ道具は時間を止められ、手引きには、何も知らない AI に遊ばせるやり方もあります。
- [game-mcp](https://github.com/prastuvwxyz/game-mcp)：時計を止めて少しずつ進める道具。ゲームの中の値を読んで、同じ結果になるテストを書けます。

## ライセンス

[MIT](LICENSE)
