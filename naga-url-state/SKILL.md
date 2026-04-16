---
name: naga-url-state
description: Extract a mahjong board state and NAGA choice metadata from a NAGA report URL or tenhou.net/6 URL. Use when the agent needs to identify the target round/action, list candidate events, recover the current hand and visible tiles, or hand off a precise JSON state before writing an explanation. Triggered by NAGA URL, tenhou.net/6 URL, "URLから盤面を出して", "局面候補を見せて", "NAGA候補だけ見たい", "どの action か特定したい".
---

# naga-url-state

URL から盤面を復元する前段 skill。
説明文を作る前に、「どの局面か」「誰の番か」「何を切ったか」「NAGA が何を推したか」を JSON で確定させる。

## 基本方針

- まず URL の種類を判定する
- NAGA URL なら、先に `--list-events` で候補を出す
- action が曖昧なら `--query` で絞る
- 局面を確定したら `scripts/naga_url_state.py` で JSON を返す
- この skill では理由説明を書き足さない。後段 skill に渡すための正確な土台を返す

## 入口

### NAGA URL

1. まず候補一覧を出す

```powershell
$env:PYTHONUTF8='1'
python -X utf8 scripts/naga_url_state.py --url "NAGA_URL" --round "南1局" --list-events
```

2. action が決まったら局面を復元する

```powershell
$env:PYTHONUTF8='1'
python -X utf8 scripts/naga_url_state.py --url "NAGA_URL" --round "南1局" --action 12
```

3. 自然文で絞りたいときだけ `--query` を使う

```powershell
$env:PYTHONUTF8='1'
python -X utf8 scripts/naga_url_state.py --url "NAGA_URL" --query "南1局の4p切り"
```

### tenhou.net/6 URL

```powershell
$env:PYTHONUTF8='1'
python -X utf8 scripts/naga_url_state.py --url "TENHOU_URL" --player 0 --kyoku 0
```

## 出力の読み方

- `game_state.hand`
  - 手牌を compact 記法で返す
- `game_state.melds_display`
  - 副露を読みやすく返す
- `game_state.discards_display`
  - 河を簡潔に返す
- `decision_context`
  - NAGA URL で action が確定したときだけ入る
- `query_resolution`
  - 自然文指定の途中結果。曖昧だった理由もここで見える
- `replay.tenhou_url`
  - `customHaihu` を再利用できるときだけ付く

## 判断ルール

1. action が曖昧なまま盤面を決め打ちしない
2. `summary` と `candidate_items` を優先して人が選びやすい形に戻す
3. 返答本文に内部 index をべったり出さず、まず round と牌で説明する
4. この skill の完了条件は「説明可能な局面 JSON が取れたこと」

## 参考資料

- CLI 入出力の要点は [references/cli-contract.md](references/cli-contract.md)
- スクリプトの検証は `python -m unittest`

## 完了条件

- URL から候補一覧または局面 JSON を返せる
- NAGA URL なら `decision_context` に候補情報が入る
- tenhou URL なら手牌・副露・河を崩さず復元できる
- テストを通して、主要な副露パターンと query 解決が確認できている
