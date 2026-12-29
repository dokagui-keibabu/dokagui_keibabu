# dokagui_keibabu

## コース別解説の更新

GitHub Pages は従来どおり main のルートを公開します。静的ページは開発時に生成してコミットします。公開サーバーで Python やブラウザーを実行する必要はありません。

公開前に [編集方針](AGENTS.md) を確認してください。レポートの冒頭と出典欄は [本文テンプレート](scripts/report-template.html) を参照します。旧版ツール・配布ZIP・開発用資料は `_config.yml` で公開対象から除外します。

研究の掲載保留と再確認の履歴は [研究台帳](_research/README.md) で管理します。公式成績で独立に確認した数値は根拠を添えて再掲載できます。公開検査は数値自体を禁止しません。部自身のSNS・noteは読者向け導線として出典と分けます。

### 初回準備

Python 3.10 以上と Playwright を使います。システムの `chromium` があればそれを優先し、なければ Playwright の Chromium を使います。

```sh
python -m pip install playwright==1.62.0
python -m playwright install chromium
```

### 研究データを変更・追加する手順

1. 最新の main から作業ブランチを作成します。
2. `race-context.js` の `RaceContext.courses` で既存キーを維持し、表示名・短文を管理します。新規キーは競馬場の英字名と距離をつなげ、表示名は「中山 芝2000m（内回り）」のように競馬場名の後に半角空白を入れます。
3. `course_tb.html` のコース選択、基本構造、図または公式リンク、START_APPROACH、COURSE_RESEARCH、定性評価がある場合の structureRows、RACE_OPTIONS と公開済みの RACE_REPORTS を更新します。既存のツールでコース単独の指定ができることを確認します。解説の URL は同ファイルの courseGuide がキーと馬場種別から決めます。
4. 新規コースは `scripts/generate_courses.py` の QUESTIONS に読者向けの問い、OVERVIEWS に原本に基づく3点の要約を追加し、各項目の要点を `**` で囲みます。数値・研究本文はツールにだけ記入します。レポートを公開する場合は `research.html` の一覧にも登録し、該当レポートから解説へリンクします。
5. リポジトリ直下で下記を実行します。生成物を手で編集せず、原本かテンプレートを修正して再生成します。

```sh
python scripts/generate_courses.py
python scripts/generate_courses.py --check
python -B tests/course_guides.py
python -B tests/publication.py
node --test tests/pace-ratings.test.cjs
```

6. 一覧・各ページ・サイトマップ・ツールの差分と表示を確認し、生成物を含めてレビュー用 PR を作成します。承認後に公開します。

### 生成と検証の仕組み

- 生成コマンドは、ローカルのコースツールを Chromium で開き、固定部分の DOM を取り出します。読み込めるファイルはツール・共通条件・レポート一覧に限定し、外部通信を遮断します。天候、当日入力、分析結果、個人の記録は取り込みません。
- テンプレートは `scripts/generate_courses.py`、配色・余白は `scripts/guide.css`、図のスタイルは `course_tb.html` の guide-map 区間が原本です。図がない場合は `#long-map-note` と同様の公式リンクを表示し、生成側の図セレクターも確認します。
- `courses.html`、`courses/*.html`、`courses.css`、`sitemap.xml` を一括生成します。`--check` は書き込まず、不一致・欠落・不要になったページを検出します。URL変更や削除が発生した場合は旧ページの扱いを別途確認します。
- `tests/course_guides.py` は公開サブパスをローカルで再現し、全登録コースについてツールの選択肢、リンク、固定本文、スマホ・PC幅、JavaScript無効表示、GA4設定、canonical、サイトマップを検査します。外部出典の到達性やGA4の受信は対象外です。
- マージ後に公開URLと [サイトマップ](https://dokagui-keibabu.github.io/dokagui_keibabu/sitemap.xml) の応答を確認し、Search Console でサイトマップ送信・クロール・インデックス状況を別途確認します。robots.txt はホスト直下の管理対象です。

### 気象情報の入力補助

- コース×TB分析と展開分析（環境設定）の馬場状態欄に、気象庁の予報・近隣観測点の降水量を表示します。対象日は日本時間の今日を初期値とし、手動で変更できます。開催日は自動確認していません。
- 開催日や競馬場の実測値、馬場状態、TBを推定する機能ではありません。保存・条件引き継ぎ・分析コピー・評価値に影響しません。取得失敗時は未取得と表示します。
- 観測点と取得期間、仕様上の制限は [気象入力補助の仕様](_research/weather-input-reference.md) を参照してください。
- `node --test tests/weather-reference.test.cjs tests/weather-panel.test.cjs` と `python -B tests/weather_panel.py` で検証します。後者は実ブラウザーのオフライン模擬データ検証です。

### 固定構造・馬場参考情報の更新

- 基本構造の評価と序盤・中盤・終盤は `course_tb.html` を原本とする。有利・不利・標準のグループ表示、理由は短く具体的に記載する。通常は `scripts/generate_courses.py` で全ページを生成する。固定構造のみ変更した場合は、既存ガイドのその他の内容を保持して `python -B scripts/refresh_structure.py` で固定断片を再生成できる（`--check` で一致確認）。SEO・コース追加・研究データ変更は対象外。
- 天気のアイコンは気象庁の日単位の天気文言から表示し、6時間ごとの降水確率を1時間単位に変換しない。手動で参考日を変更するとコース×TBの開催月に反映。初期表示では引継ぎ済みの月を含めて既存条件を維持する。
- 凍結防止剤の公式発表は `track-notices.js` に対象競馬場・対象日・発表日・区分・URLを登録して表示する。可能性と散布実施は区別。自動収集は未対応で、未登録は未確認。入力値は自動変更しない。
