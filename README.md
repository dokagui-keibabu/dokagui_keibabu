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

### JRA公式馬場情報（非公開候補の検証）

公開サイトの外部読み込みに必要なCORS許可は確認できていないため、JRAに直接アクセスする自動取得・定期配信は設定しない。取得済みの公式ページ・測定断片と同日の確認時刻から、非公開の確認用JSONを生成する。

`python -B scripts/jra_track_reference.py --manifest /private/manifest.json --output /private/baba.candidate.json`

manifestは配列。各項目に `venue`（nakayama/hanshin/kyoto/tokyo/chukyo）、`date`（YYYY-MM-DD）、`captured_at`（タイムゾーン付き実取得時刻）、`source_url`（該当JRA公式馬場ページ）、`page`（保存HTMLの相対パス）を記載。任意で `cushion`、`moist`、`condition`、`condition_received_at` を記載する。HTMLはCP932、条件JSONはUTF-8またはCP932。実際の取得時刻を記録し、過去のデータを現在の値として表示しない。

日付・開催場を照合し、当日測定のクッション値・含水率を優先する。前日測定しかない場合は参考と明記する。馬場状態には同日取得の公式条件データのみ使用し、測定時の馬場状態・前日値で補わない。地方競馬にはJRAのクッション値を転用しない。候補・取得済み原資料は公開リポジトリやPagesに置かない。公開用配信は利用条件・供給方法の確認と別途承認後に行う。既定の公開用JSONは未設定のまま。
