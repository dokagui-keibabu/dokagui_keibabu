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

公開サイトの外部読み込みに必要なCORS許可は確認できていないため、ブラウザーからJRAへ直接アクセスする自動取得・定期配信は設定しない。取得済みの公式ページ・測定断片と同日の確認時刻から、非公開の確認用JSONを生成する。

`python -B scripts/jra_track_reference.py --manifest /private/manifest.json --output /private/baba.candidate.json`

manifestは配列。各項目に `venue`（nakayama/hanshin/kyoto/tokyo/chukyo）、`date`（YYYY-MM-DD）、`captured_at`（タイムゾーン付き実取得時刻）、`source_url`（該当JRA公式馬場ページ）、`page`（保存HTMLの相対パス）を記載。任意で `cushion`、`moist`、`condition`、`condition_received_at` を記載する。HTMLはCP932、条件JSONはUTF-8またはCP932。実際の取得時刻を記録し、過去のデータを現在の値として表示しない。

日付・開催場を照合し、当日測定のクッション値・含水率を優先する。前日測定しかない場合は参考と明記する。馬場状態には同日取得の公式条件データのみ使用し、測定時の馬場状態・前日値で補わない。地方競馬にはJRAのクッション値を転用しない。候補・取得済み原資料は公開リポジトリやPagesに置かない。公開用配信は利用条件・供給方法の確認と別途承認後に行う。既定の公開用JSONは未設定のまま。


### 時計・TBの関連記事（入力補助、研究根拠とは別）

- コースを選ぶと、開催場・芝／ダート・内外TB／前後TB／走破時計／上がりの検索リンクを作る。対象日当日までの期間に限定し、確認済みの前回開催日を優先。未確認の場合は土曜は前週日曜、日曜は前日、その他は直近7日間を目安とする。未来の配信日は検索対象に含めない。検索結果の日付・内容は利用者が確認する。
- 個別記事は人が元記事で照合した短い要旨とリンクだけを使用。媒体名・発言者（または記事の記者見解）・配信日時・対象日を示し、「観測」と「見通し」を区別する。対象開催と確認済み参考開催の観測を受け付けるが、見通しは対象開催日へのものだけ。複数の見解は別々に扱い、最新観測を優先表示する。記事による自動判定・入力変更は行わない。
- 公開RSSの用途制限を確認済み（[netkeiba RSS利用条件](https://sp.netkeiba.com/?pid=rss)、[日刊スポーツ RSS利用時の注意](https://www.nikkansports.com/rss/)）。公開サイトへのRSS再配信・無許可の自動記事取り込みは行わない。自動で生成されるのは検索リンクであり、確認済み記事一覧は編集確認済みのフィードから取得する。
- 非公開の検証用JSONに追記する手順: `node scripts/reviewed-track-articles.cjs /private/base.candidate.json /private/editorial.json /private/with_articles.candidate.json`。editorialは配列で `meeting_date`, `venue`, `surface`, `topic`, `view_type`, `viewpoint`, `published_at`, `reviewed_at`, `publisher`, `title`（リンクの短い説明）, `summary`（自分の言葉の短い要旨）, `url` を記載。観測には `observed_date`、見通しには `forecast_date` を指定する。候補は公開用フィードへ自動コピーしない。

### 確定レース結果（非公開候補の検証）

- JRA公式の開催別成績メニュー・全レース結果の保存HTMLから、日付・競馬場・レース番号・公式結果リンクを照合する。確定済みの平地競走だけを芝／ダートに区分し、障害・未確定・取得できない競走は別に数える。各レースの勝ち時計・レース上がり3F（勝ち馬個別の上がりではない）・前半の公式ラップ境界までの距離と所要時間、レコード表示、上位3頭の4角通過順位と人気を扱う。通過順位に不明があっても時計が確認できる場合は別に表示する。
- 位置取りは4角3番手以内の3着以内頭数、4角で後ろ半分の3着以内頭数、4角単独先頭馬の3着以内競走数（4番人気以下も別集計）を表示。少頭数では前二つの区分が重なる場合がある。道中の逃げ馬と4角先頭馬を同一視せず、集計から前後TBを自動認定しない。ペース区分や速度の新しい閾値は作らない。
- 日曜は前日の土曜、土曜は前週日曜の同場結果を参照する。該当しなければ未確認とし、より古い開催や別場で穴埋めしない。対象開催と参考開催を合算しない。基準時計が整備されるまでは時計・上がりの総合判定は保留し、実測値と記事を示す。公式のレコード・レコードタイ表示は該当競走についてのみ掲示する。
- 非公開確認用の生成: `python -B scripts/jra_result_reference.py --manifest /private/results_manifest.json --base /private/base.candidate.json --output /private/results.candidate.json`（lxmlが必要、baseは任意）。manifestは配列で `venue`（nakayama/hanshin/kyoto/tokyo/chukyo）、`date`、`html`（全レース結果HTML）、`menu`（開催別メニューHTML）、`captured_at`（実際に保存・確認したタイムゾーン付き日時）を指定。確認時点より未来の発走レース、公式結果URL未確認の競走は採用しない。地方競馬の成績形式は次節を参照。
- 実際の取得済みHTML・数値入り候補は公開リポジトリに入れない。自動取得・自動配信の設定は別途承認および利用条件確認の後。公開配信JSONは既定の未設定状態を維持する。

### 地方競馬のレース結果（入力補助・非公開候補作成）

浦和・園田・名古屋のNAR公式「当日メニュー」と各「レース成績表」を保存して、`scripts/nar_result_reference.py` で入力補助フィード候補へ変換する。対象開催と公式URL・発走予定時刻・馬場・距離・確定結果（払戻欄で確認）を照合し、レース番号・勝ち時計・レース上がり・位置取りを記録する。地方は開催曜日が固定されないため、同場の直近7日以内の確認済み開催を参考にする。中央の土日ルールは変更しない。

- manifest は `venue`（urawa / sonoda / nagoya）、`date`（ISO日付）、`menu`（保存HTML）、`menu_url`（公式当日メニューURL）、`captured_at`（タイムゾーン付き実取得時刻）、`races`（競走番号文字列をキーとした保存結果HTMLのパス）を持つ配列。ファイルパスはmanifestのディレクトリからの相対パス。開催の母数は当日メニューの競走数。
- 上がりはレース全体の3F。個別馬の上がりに置換しない。NARでハロンタイムが未掲載の場合、前半時計は未取得とする。4角の同順位表記はそのまま扱い、複数頭が1番手の場合は単独先頭集計から外す。競走中止・欠損などで全馬の位置取りを確定できない場合、その競走は位置取り集計から除外し時計は保持する。
- レコード・タイは結果ページで明示された場合のみ表示。数値の大小だけから推測しない。結果の名前は公式成績表の競走名を表示する（メニューは名称を省略することがある）。データ取得はオフライン変換で、自動取得・自動更新・自動公開の設定は含まない。

```sh
python -B scripts/nar_result_reference.py --manifest /private/nar-manifest.json --base /private/current.candidate.json --output /private/merged.candidate.json
```

新しい候補だけをサイト外に出力する。未取得の競走は0や推定値で埋めない。入力・TB判定・研究値・保存形式には反映しない。中央・記事・天候データは保持する。本番フィードへの反映は別途承認が必要。


### 公式情報の限定取得・非公開更新（運用前のレビュー）

`scripts/refresh_track_reference.py` は、公式サイトの公開ナビゲーションから開催・成績へのリンクを発見し、確認時刻と開催日を照合して、非公開の候補JSONを更新する1回実行のコマンド。定期実行・公開配信は設定していない。利用条件と実行場所を確認した運用者だけが、許可された範囲で実行すること。

```sh
python -m pip install lxml
python -B scripts/refresh_track_reference.py --state-dir /private/track-reference --venues nakayama sonoda --max-requests 30 --approved-live-fetch
```

- JRAは公開の開催選択・開催別成績メニュー・全レース結果と公式馬場ページから取得。NARは公式月別開催日程→当日メニュー→確定成績。将来開催は予定としてのみ保持。リンクが確認できない開催や競走は推測しない。
- 取得上限（既定40、最大60リクエスト）、1.5秒間隔、タイムアウト、アクセス拒否時の停止を設ける。次回実行では確認済みの過去開催・同条件を確認した地方競走の再取得を省く。欠損分を補うが、未取得の結果を0件や推定値で置換しない。訂正確認が必要な場合だけ `--refresh-complete` を指定する。
- `current.candidate.json` と `refresh-status.json` をサイト外の専用ディレクトリへ排他的・原子的に書き込む。取得した実データ・原HTMLはGitHubやPagesに保存しない。候補は公開フィードへ自動コピーしない。記事は自動収集しない。基準時計・総合時計判定・前後TB自動判定も未設定のまま。
- ツール画面の「情報を更新」は配信済みデータを再読込する操作であり、公式サイトへの取得処理の実行ではない。フィードの時刻と個別測定・成績の確認時刻を区別する。
- 定期実行を有効にする前に、JRA・NARのサイト利用条件 を含む各提供者の許可範囲、取得間隔、非公開保管場所、公開可否を確認する。利用条件・定期実行・公開配信の承認は別々であり、本PRでは運用開始しない。
