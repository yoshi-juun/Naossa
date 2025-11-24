# Repository Guidelines

## プロジェクト構成とモジュール配置
- `app.py` に Flask アプリ本体、ルーティング、DB ヘルパーが集約されています。ロジックが増える場合は今後 `src/` などへ分割します。
- `templates/` は Jinja2 テンプレート群で、ルート名と同じファイル名を付けると把握しやすくなります（例: `/results` → `results.html`）。
- `static/` 直下に `css/`, `js/`, `images/` があり、刺激画像は `static/images` へ配置すると `init_db.py` で取り込めます。
- `db.sqlite3` は運用中の SQLite ファイルで、スキーマ変更時は `python init_db.py` で再生成してください。
- `init_db.py` はテーブル定義とサンプル刺激登録を担うので、スキーマ更新時は必ずこちらも更新します。

## ビルド・テスト・開発コマンド
- ```bash
  python3 -m venv venv && source venv/bin/activate
  ``` 仮想環境の作成と有効化。
- ```bash
  pip install Flask pytz
  ``` 必要な依存ライブラリをインストール。
- ```bash
  python init_db.py
  ``` SQLite を初期化し最新スキーマと種データを投入。
- ```bash
  flask run
  ``` もしくは `python app.py` で開発サーバーを `127.0.0.1:5000` に起動。

## コーディングスタイルと命名
- PEP 8 に従い 4 スペースインデント、関数・変数は `snake_case`、クラスは `UpperCamelCase`。
- ルート関数は薄く保ち、共通ロジックは上部のヘルパーへ切り出します。
- テンプレートと静的ファイルは機能単位で命名し、刺激画像は `stimulus_01.png` のように連番を付けると管理しやすくなります。

## テストガイドライン
- 公式テストフレームワークは未整備です。最低限 `/register → /experiment → /results`、`/admin`、CSV ダウンロードを手動確認してください。
- 新機能では PR に手動テスト項目を箇条書きし、将来的に pytest 導入を検討してください。

## コミットと Pull Request
- コミットメッセージは命令形で短く（例: `Add admin CSV export`）。DB とテンプレートの関連変更は同一コミットにまとめます。
- PR には目的、スキーマ差分、必要な再初期化手順（例: `python init_db.py`）を記載し、UI 変更時はスクリーンショットを添付します。

## エージェント向け補足
- このリポジトリに関する会話やレビューは原則として日本語で行ってください。本ガイドの更新内容も日本語で記述します。
- 作業手順や確認結果は簡潔な日本語で残し、英語ログが必要な場合のみ補足で記載してください。
