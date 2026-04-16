# naga-url-state

NAGA の共有 URL または `tenhou.net/6` の URL から、局面と NAGA の判断候補を JSON で取り出す skill です。
Codex および Claude Code で使えます。

この skill は「説明を作る前段」を担当します。
まず URL から対象局面を特定し、手牌・副露・河・NAGA 推奨牌を安定して取り出します。
牌効率や押し引きの説明は、別の後段 skill やエージェントに渡す想定です。

## できること

- NAGA URL から局ごとの候補 action を一覧化
- 自然文指定で対象 action を絞り込み
- 手牌・副露・河・NAGA 推奨牌を JSON で取得
- `customHaihu` を再利用できる場合は `replay.tenhou_url` も返す

## 向いている用途

- 「この打牌の理由」を別エージェントに説明させる前段
- NAGA 解析の対象局面を正確に特定したいとき
- 麻雀用エージェントに盤面を渡す共通入口

## 必要なもの

- Python 3.10 以上
- NAGA の共有 URL にアクセスできるネット接続

この skill 自体は Python 標準ライブラリだけで動きます。

## インストール

1. この repo の `naga-url-state` フォルダを取得する
2. 使っているエージェントに合わせて配置する

**Codex:**

```text
~/.codex/skills/naga-url-state/
```

**Claude Code:**

```text
~/.claude/skills/naga-url-state/
```

3. エージェントを再起動するか、新しいスレッドを開く

## 使い方

スキルのルートディレクトリから実行してください。
Windows PowerShell では `PYTHONUTF8=1` の代わりに `$env:PYTHONUTF8='1'` を使ってください。

### 1. NAGA URL から候補一覧を出す

```bash
PYTHONUTF8=1 python -X utf8 scripts/naga_url_state.py --url "NAGA_URL" --round "南1局" --list-events
```

### 2. action が分かっているときは局面を復元する

```bash
PYTHONUTF8=1 python -X utf8 scripts/naga_url_state.py --url "NAGA_URL" --round "南1局" --action 12
```

### 3. 自然文で絞る

```bash
PYTHONUTF8=1 python -X utf8 scripts/naga_url_state.py --url "NAGA_URL" --query "南1局の4p切り"
```

### 4. tenhou.net/6 URL から盤面を取る

```bash
PYTHONUTF8=1 python -X utf8 scripts/naga_url_state.py --url "TENHOU_URL" --player 0 --kyoku 0
```

## 注意

- NAGA URL だけでは判断点が複数あることがあります。その場合は `--list-events` または `--query` で絞ってください
- この skill は局面復元と NAGA 判断の抽出が役割です。牌効率や押し引きの説明は別の後段 skill に任せる想定です
- 通信が不安定なときは、NAGA 側への取得がタイムアウトすることがあります

## 返る情報の例

- `game_state.hand`
- `game_state.melds_display`
- `game_state.discards_display`
- `decision_context`
- `query_resolution`
- `replay.tenhou_url`

## テスト

`scripts/` ディレクトリに移動してから実行してください。

**bash / macOS / Linux:**

```bash
cd scripts
PYTHONUTF8=1 python -X utf8 -m unittest test_naga_parser test_naga_report_parser test_naga_url_state
```

**Windows (PowerShell):**

```powershell
cd scripts
$env:PYTHONUTF8='1'
python -X utf8 -m unittest test_naga_parser test_naga_report_parser test_naga_url_state
```

## 配布メモ

この README は repo ルート用の文面です。
skill フォルダの中には追加の README を入れず、配布説明は repo 側に置く想定です。
