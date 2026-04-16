# naga-url-state CLI contract

## 役割

`scripts/naga_url_state.py` は、URL から局面の状態を取り出すための専用入口。
説明文は作らず、まず「どの局面か」「何が見えているか」「NAGA がどれを推しているか」を JSON で返す。

## 入力

- `--url`
  - `https://naga.dmv.nico/htmls/...`
  - `https://tenhou.net/6/#json=...`
- `--player`
  - tenhou URL のときだけ使う。既定は `0`
- `--kyoku`
  - tenhou URL のときだけ使う。既定は `0`
- `--round`
  - NAGA URL の対象局。例: `南1局`, `S1-0`
- `--action`
  - NAGA URL の対象 action
- `--query`
  - NAGA URL の自然文指定。例: `南1局の4p切り`
- `--list-events`
  - NAGA URL の候補一覧を返す

## 出力

### 1. tenhou URL

- `source`
- `game_state`
  - `round`
  - `scores`
  - `dora`
  - `player_name`
  - `hand`
  - `melds_display`
  - `discards_display`
  - `result`

### 2. NAGA URL の `--list-events`

- `source`
- `rounds[].events[]`
  - `summary`
  - `action_index`
  - `type`
  - `actor`
  - `actual_discard`
  - `naga_summary`
  - `reach_recommendation`
  - `call_recommendation`

### 3. NAGA URL の局面復元

- `source`
- `players`
- `game_state`
- `decision_context`
- 必要なら `query_resolution`
- `customHaihu` を再利用できるときは `replay.tenhou_url`

## 運用メモ

- 自然文 query が曖昧なら `error` と `query_resolution.candidate_items` を返す
- 出力の牌姿は compact 記法に寄せる
- この skill は「説明の前段」を担当する。理由説明は別 skill に委ねる
