# 英語発話時間計測 Webアプリ

## 1. 概要

本アプリケーションは、英語発話練習における反応時間・発話時間を計測するためのローカルWebアプリケーションです。

- **技術スタック**: Python, Flask, SQLite, HTML, CSS, JavaScript

## 2. Windows での事前インストール（0 → 1）

このアプリを動かすには Python と Git（任意）が必要です。どちらも入っていない前提で以下を実施してください。

### 2.1 Python 3.11 を導入する
1. **Microsoft Store を開く**（スタートメニュー → Microsoft Store）。  
2. 検索ボックスに `Python 3.11` と入力し、Microsoft（公式）提供の Python 3.11 を選択。  
3. 「入手」→「インストール」を押し、完了まで待機。  
4. インストール後、スタートメニューで `python` と入力し、「Python 3.11 (64-bit)」が起動できるか確認。  
   - 初回起動でターミナルが表示されれば成功です。

### 2.2 パス（PATH）の確認
1. **Windows Terminal または PowerShell** を開く。  
2. `python --version` と入力し、`Python 3.11.x` と表示されれば PATH 設定も完了。  
3. 続けて `pip --version` で `pip` が認識されているか確認。表示されない場合は `python -m ensurepip --upgrade` を実行して pip を導入してください。

### 2.3 Git（任意）を導入する
Git を使ってリポジトリをクローンする場合のみ必要です。ZIP でダウンロードするなら不要です。
1. [https://git-scm.com/download/win](https://git-scm.com/download/win) にアクセス。  
2. 「64-bit Git for Windows Setup」をダウンロードし、実行。  
3. インストーラの選択肢は基本的にデフォルトのまま「Next」を押して完了。  
4. `git --version` が PowerShell で表示されれば OK。

> 以上で 0 → 1 の準備が完了です。以降は Python・pip・（必要なら Git）が利用できる状態で進めます。

## 3. Windows 向けセットアップ手順

### Step 1: プロジェクトを取得
1. 作業用フォルダ（例: `C:\Projects`）を任意で作成。  
2. **Git を使う場合**  
   ```powershell
   cd C:\Projects
   git clone <このリポジトリのURL> Naossa
   cd Naossa
   ```  
3. **ZIP を使う場合**  
   - GitHub ページ → 「Code」→「Download ZIP」。  
   - ZIP を右クリック→「すべて展開」で `C:\Projects\Naossa` などに展開。  
   - PowerShell/コマンドプロンプトで `cd C:\Projects\Naossa`。

以降のコマンドは Windows Terminal / PowerShell を推奨します。

### Step 2: 仮想環境を作成・有効化
```powershell
python -m venv venv
.\venv\Scripts\activate
```
PowerShell で「スクリプトが無効」と表示された場合、管理者権限の PowerShell で  
`Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` を実行してから再試行してください。

### Step 3: 依存ライブラリのインストール
```powershell
pip install -r requirements.txt
```
`requirements.txt` がない場合は、最低限以下をインストールしてください。
```powershell
pip install Flask pytz
```

### Step 4: データベースの初期化
```powershell
python init_db.py
```
成功するとプロジェクト直下に `db.sqlite3` が生成され、サンプル問題と問題セットが登録されます。

### Step 5: アプリケーションの起動
```powershell
flask run --host 127.0.0.1 --port 5000
```
（もしくは `python app.py`）  
ブラウザで [http://127.0.0.1:5000](http://127.0.0.1:5000) にアクセスし、マイク利用ダイアログが出たら許可してください。

### Step 6: 次回以降の起動
1. PowerShell/Terminal でプロジェクトフォルダへ移動。
2. 仮想環境を再度有効化: `.\venv\Scripts\activate`
3. `flask run` を実行。

## 3. 使い方

1. **問題を開始**: メインメニューで「問題を開始」を選び、管理者が作成した問題セットを選択。  
2. **実験者名の入力**: セット名を確認して名前を入力、実験を開始。  
3. **計測の流れ**:  
   - 「開始」ボタン/スペースキーで試行スタート。  
   - システムがマイク音声を解析し、一定しきい値を超えると発話開始（T2）とみなします。  
   - 発話が終わったら「終了」ボタン/スペースキーで試行を終了。  
4. **結果確認**: 全試行終了後、Thinking/Speaking/Total 時間を結果画面で確認し、CSV をダウンロード可能。  
5. **管理者機能**:  
   - 「問題作成」で画像と英文を登録（ブラウザから直接アップロード可）。  
   - 「問題セット作成」で登録済み問題を任意の順序で束ね、セット名を付ける。  
   - 「データ一覧」で参加者ごとの計測結果を閲覧・削除し、CSV 出力を行う。

マイク入力はブラウザの Web Audio API を使用するため、HTTPS でなくとも `127.0.0.1` なら許可ダイアログ後に動作します。音声検知が過敏/鈍感な場合は `static/js/main.js` 内の `threshold` や `minConsecutiveHits` を調整してください。
