// 予想画面とコピーに共通の読み取り。評価・補正は PaceRatings だけで行う。
const PaceForecast = (() => {
  const {courses,TB,GOING,CUSHION,observations,raceName}=RaceContext;
  const groups=['有利になりやすい脚質','条件次第','不利になりやすい脚質'];

  // 共通の余力（例：Sで全脚質が脚をためられる）は脚質差の根拠にしない。
  // 符号が対立する場合や標準をまたぐ幅は保留。加算・順位付けはしない。
  function direction(row,rows){
    const [position,stamina]=row.cols.map(c=>c.g);
    const common=rows.every(r=>r.cols[1].g===stamina) || rows.every(r=>r.cols[1].g>0);
    const signs=new Set([position,common?0:stamina].flat().filter(Boolean).map(Math.sign));
    if(Array.isArray(position) && position[0]<=0 && position[1]>=0)return 1;
    return signs.size!==1?1:signs.has(1)?0:2;
  }
  function compare(t){
    const rows=PaceRatings.evaluate(t);
    const names=groups.map(()=>[]);
    rows.forEach((row,i)=>{
      const group=direction(row,rows);
      names[group].push(row.style+(i===PaceRatings.actorIndex(t.event)?'（動く1頭）':''));
    });
    return {rows,names};
  }

  // 評価表の符号とは別に、成立条件の確認を要する候補は表示上のみ保留する。
  // 展開・TBの評価値や補正は変更せず、他馬の余力や位置差を推定しない。
  function readStyles(t,rows){
    const names=groups.map(()=>[]);
    const actor=PaceRatings.actorIndex(t.event);
    rows.forEach((row,i)=>{
      let group=direction(row,rows);
      if(group===0 && (i===actor || (t.bias==='front' && i===3)))group=1;
      names[group].push(row.style+(i===actor?'（動く1頭）':''));
    });
    return groups.map((name,i)=>[name,names[i].join('・')]);
  }

  function paceLimits(t){
    if(t.pace==='H' && t.formation==='tanki')
      return '成立条件の確認：単騎Hは想定。逃げ馬の適性内の速さか、無理をした速さかは未判定。後続の実際の追走負荷と前との差も別に確認する。';
    if(t.pace==='H')
      return '成立条件の確認：競合Hは想定。競り合いの長さと、後続がどこまで追走に付き合うかで消耗は変わる。';
    return '成立条件の確認：隊列・ペース・ラップ構成は想定。逃げ馬の余力と後続との位置差は別に確認する。';
  }

  function roleChecks(t){
    const lines=[];
    if(t.bias==='front'){
      lines.push('先行：追走に無理がなく、直線まで余力が残る場合に位置の利を活かせる。');
      lines.push('後方：前が止まりにくい設定では、脚を残すだけでは足りない。仕掛け時の位置差と、前の減速や自身の末脚で届くかを確認。');
    }
    if(t.event!=='base'){
      const actor=t.event==='early'?'中団から押し上げる馬':'後方からまくる馬';
      lines.push(actor+'：位置を上げることと好走は別。'+
        (t.pace==='H'?'追走に脚を使いすぎず、離されすぎないことが前提。':'前との差を詰めるための脚が必要。')+
        (t.shape==='lull'?'緩みで前との差を縮められれば進出の機会になるが、緩むだけでは足りない。':'')+
        '進出後も余力が残る場合に評価する。');
      lines.push('逃げ馬：応戦すれば追加の負担が生じる。応戦しない場合は、それまでに残した余力と位置差で判断する。');
      lines.push('仕掛けを待つ馬（同じ中団・後方も含む）：直後で待てれば余力を保つ機会があるが、離れた位置で待つ馬は届くとは限らない。');
      lines.push('進出の消耗を評価する対象は動く1頭。同じ脚質の全馬には当てはめない。複数馬が連鎖的に動く展開は別想定として、応戦・位置差・余力を確認する。');
    }
    return lines;
  }

  // 既存資料のレース名と収録コースの対応だけを使用。保留例や根拠のない類似コースは対象外。
  const venues={'2026 マイラーズC':'kyoto1600','2026 浦和記念':'urawa2000'};
  function reference(t,patterns){
    if(!t.course || !t.formation || !t.pace || !t.shape)return null;
    const same=patterns.filter(p=>venues[p.reference.name]===t.course &&
      p.reference.status==='provisional' && p.reference.url &&
      p.formation===t.formation && p.pace===t.pace);
    const p=same.find(p=>p.shape===t.shape)||same[0];
    if(!p)return null;
    const relation=p.shape===t.shape?'同一コース・同一基本展開の候補':
      '同一コース・類似展開（隊列とペースが一致、ラップ構成は異なる）';
    return {...p.reference,relation:relation+'｜'+RaceContext.outlook(p).label};
  }

  // コース解説の確認点。コース別の点数や当日のTBは推定しない。
  const courseChecks={
    nakayama2000:['短い直線に備え、勝負所で動ける機動力が欲しい。最後の急坂でも伸び続けるには、パワーと持続力が必要。','追走後の急坂での伸び'],
    nakayama2500:['早めに位置を取り、勝負所で動ける機動力。道中のロスを抑え、最後の急坂を上り切るパワーも欲しい。','初角までの位置取りと勝負所の反応'],
    nakayama1200:['速い追走の後も、急坂で踏ん張れるパワー。短い直線に入るまでに位置も確保したい。','速い入りの後の坂での粘り'],
    kyoto1600:['下りで加速してから平坦な直線まで、スピードを長く保つ力。','下りでの加速後の伸び'],
    kyoto3200:['道中の折り合い。2周目の坂で動く余力を残せるかを見る。','長距離での折り合いと動き出す位置'],
    hanshin1600:['下りからの加速を長く保つ持続力と、最後の急坂で失速を抑えるパワー。','下りから加速した後の坂での粘り'],
    tokyo2400:['坂を越えてからも伸びる持続力。直線の入りだけの速さでは足りない。','直線の坂を越えてからの伸び'],
    urawa2000:['コーナーで動ける機動力。中盤から位置を確保できるかを見る。','直線を向くまでの位置取り'],
    ooi2000:['初角まで約500m。序盤の位置争いと追走の余力、長い直線で持続する脚を確認。','追走と直線の持続力'],
    sonoda1400:['小回りでの立ち回り。砂の走りやすさと距離ロスを見比べて進路を選べる馬を探す。','小回りでの進路取り'],
    nagoya2000:['小回りで位置を保つ器用さと、短い直線まで脚を持続させる力。','旋回中の距離ロスと勝負所の位置'],
    chukyo1800:['コーナーでの加速力と、直線の急坂で踏ん張るパワー。仕掛け後の余力を比べたい。','コーナーで動いた後の坂での粘り']
  };
  // 入力の要約と記録用の条件行。開催月はコース側との往復・保存のみで保持。
  function environment(t){
    const basic=[
      t.going!=='unknown'&&GOING[t.going],
      t.tb!=='unknown'&&('内外'+(t.tb==='flat'?'フラット':'TB '+TB[t.tb])),
      t.bias!=='none'&&('前後TB '+RaceContext.biases[t.bias])
    ].filter(Boolean);
    const detail=[
      raceName(t),t.inside!=='none'&&observations.inside[t.inside],
      t.clock!=='none'&&observations.clock[t.clock],t.finish!=='none'&&observations.finish[t.finish],
      t.cushion!=='unknown'&&'クッション値 '+CUSHION[t.cushion],
      t['moist-goal']&&'ゴール前含水率 '+t['moist-goal']+'%',
      t['moist-corner']&&'4角含水率 '+t['moist-corner']+'%',
      t['dirt-treatment']!=='未確認'&&'凍結防止剤 '+t['dirt-treatment']
    ].filter(Boolean);
    const summary=[courses[t.course]?.[0],...basic,detail[0],
      detail.length>1&&'ほか'+(detail.length-1)+'件'].filter(Boolean).join(' ／ ');
    return {summary:summary||'コース・馬場・TBを追加',count:detail.length,
      conditions:[RaceContext.movements[t.event],...basic,...detail].join(' ／ ')};
  }

  const headlines={
    tanki_S_steady:'逃げ・先行が位置取りの利を活かしやすい',
    tanki_S_lull:'前で脚をためた馬が再加速で先手を取りやすい',
    tanki_M_steady:'楽に追走し、終盤まで脚を残せるかが鍵になる',
    tanki_M_lull:'息入れと再加速への適性が重要',
    tanki_H_steady:'速い逃げを深追いしない馬に差す機会が生まれる',
    tanki_H_lull:'速い序盤をしのぎ、中盤で息を入れられるかが鍵になる',
    kyogo_S_steady:'先頭争いを避けて前につけた馬が位置を活かしやすい',
    kyogo_S_lull:'先頭を争う馬同士がペースを落とせるかで前の余力が変わる',
    kyogo_M_steady:'競り合いで脚を使いすぎると終盤の伸びを欠きやすい',
    kyogo_M_lull:'競り合った後も再加速する余力が問われる',
    kyogo_H_steady:'速い先頭争いを追わずに脚を残した馬に好機がある',
    kyogo_H_lull:'中盤で緩んでも序盤の競り合いによる消耗が響きやすい'
  };

  // 仕掛けと前後TBが同じ方向に働くか、互いの利を弱めるかを先に見る。
  function contest(t){
    const lull=t.shape==='lull', single=t.formation==='tanki';
    const front=t.bias==='front', closer=t.bias==='closer';
    if(t.event==='makuri'){
      if(t.pace==='H'&&lull)return front?
        '前が止まりにくい上に、後方からまくる馬は前が息を入れる間も脚を使う。追いつくまでに使う脚が大きな負担になる。':
        '速い序盤の後、前が息を入れる間にまくる馬は自分だけ脚をためにくい。'+(closer?'差しが届く馬場でも、':'')+'早く動くほど最後まで脚が続くかが問題になる。';
      if(t.pace==='H'||(t.pace==='M'&&!lull))return closer?
        '差しが届く馬場でも、流れが緩まないうちに後方からまくると、前を捉えきれず末脚まで失う恐れがある。':
        '前がペースを落とさないところを後方からまくるには、さらに速い脚が要る。'+(front?'前が止まりにくい分、':'')+'追いつけずに余力を失う恐れがある。';
      if(front)return '後方からのまくりで前との差が縮んでも、前が止まりにくい馬場なら、早く動いた馬のほうが先に苦しくなる可能性がある。';
      return closer?'差しが届く馬場でまくりに応じて前が脚を使えば、その後ろで仕掛けを待てた中団の馬にも差す機会が生まれる。':
        (lull?'前が息を入れたいところで':'緩い流れのうちに')+'後方からまくる馬が迫れば、前も予定より早く脚を使う。まくる馬自身も動いた分だけ余力を失う。';
    }
    if(t.event==='early'){
      if(t.pace==='H'&&!lull)return (closer?'差しが届く馬場でも、':'')+'速い流れが続く中で中団から押し上げると、'+(front?'止まりにくい前との差を詰められず、':'位置を上げきれず、')+'追走で残した脚を先に使う恐れがある。';
      if(closer)return '差しが届きやすい馬場で、中団の馬が'+(lull?'緩みに乗じて':'早めに')+'前との差を詰めれば、逃げ馬は余力を残したまま直線に入るのが難しくなる。';
      if(front)return '中団の馬が早めに動いても、前が止まりにくければ追いつくまでに脚を使う。逃げ馬が応戦しても、その直後で待つ馬は脚を温存できる可能性がある。';
      return (lull?'前が息を入れたいところで':'直線を待たずに')+'中団の馬が押し上げると、逃げ馬も早めの対応を迫られる。動いた馬と逃げ馬のどちらが最後まで脚を残せるかが焦点になる。';
    }
    if(t.pace==='H'){
      if(front)return '前が止まりにくい馬場でも、'+(single?'逃げ馬が速い流れを保つ':'先頭を争いながら速い流れを保つ')+'負担は残る。前が粘れるかは'+(lull?'中盤にどれだけ息を入れられるか':'追走する馬との余力の差')+'にかかる。';
      if(closer)return '速い流れを深追いせずにためた脚を、差しが届きやすい馬場で活かせる。'+(lull?'ただし前にも息を入れる機会があり、離されすぎると届きにくい。':'');
      return (single?'速い逃げに':'速い先頭争いに')+'付き合わず、前が苦しくなるまで待てる馬に出番がある。'+(lull?'前も中盤で息を入れられるので、追い出す時の差が重要になる。':'');
    }
    if(closer){
      if(t.pace==='S')return '差しが届く馬場でも、スローで後続から早い仕掛けがなければ、前も余力を残して加速できる。差し馬には前との差を埋めた上で抜き去る脚が要る。';
      if(lull)return (single?'単騎で中盤に息を入れられる逃げ馬には、先に加速できる利が残る。':'先頭争いで脚を使うと、中盤で緩んでも前の余力は限られる。')+'一方、差しが届きやすい馬場なら、平均ペースを楽に追走した中団の馬にも出番がある。';
      return '平均ペースが続き、'+(single?'逃げ馬が自分のリズムで運べても':'前が競り合いで余力を失うと')+'、差しが届きやすい馬場では追走に無理のなかった後続に機会が生まれる。';
    }
    if(front)return (single?'単騎で運べて後続も動かないなら、':'先頭争いに巻き込まれず前につけられれば、')+(lull?'中盤でためた脚を先に使える上に、':'早めに脚を使わずに済み、')+'前が止まりにくい馬場も味方になる。';
    if(!single)return lull?'先頭を争う馬同士が緩められれば、後続も動かない間に前で脚をため直せる。':'後ろから急かされなくても、先頭争いに応じた馬と、その直後で折り合った馬では終盤の余力に差が出る可能性がある。';
    return t.pace==='S'?(lull?'スローの中盤で後続が動かなければ、逃げ・先行は位置を守ったまま脚をためられる。':'スローで後続が早めに動かなければ、逃げ・先行は脚を残したまま先に仕掛けやすい。'):
      (lull?'平均ペースで運んだ逃げ馬が中盤で息を入れれば、後続の仕掛けを待たずにもう一度加速できる。':'後続に急かされない逃げ馬は、無理のない速さで運べれば終盤まで先手を保ちやすい。');
  }

  // 同じコース形態でも、リードを守る側と差を詰める側で勝負所が異なる。
  const terrain={
    nakayama2000:['中山の直線は310mと短く、後ろが差を詰める時間も限られる。','中山の短い直線だけで差を埋めるのは難しく、4角までに射程に入れたい。','中山の直線は短く、最後に急坂も待つ。直線を向いた時の位置と余力を一緒に見たい。','最後の急坂まで脚を使える'],
    nakayama2500:['前で距離を節約できれば、6回のコーナーで後続に外を回らせる形になる。','6回のコーナーで外を回り続けると、差すための脚を道中で失いかねない。','6回のコーナーでは、位置を取りに動く利と余分に走る距離を比べたい。','最後の急坂でも踏ん張れる'],
    nakayama1200:['短い直線は前に味方するが、芝スタートで無理をすると急坂で苦しくなる。','前が芝スタートで脚を使えば急坂で差す機会があるが、短い直線に入る前に差を詰めておきたい。','芝スタートで脚を使った分が短い直線の急坂で響きやすい。','急坂でもスピードを保てる'],
    kyoto1600:['後ろも3角の下りから勢いをつけられるので、前は仕掛けを待ちすぎると差を詰められる。','3角の下りを使って差を詰められれば、平坦な直線でためた脚を活かせる。','下りで動き出す時の差が、平坦な直線で必要な末脚を左右する。','下りからの加速を持続できる'],
    kyoto3200:['前にいても2周目の坂で脚を使い切ると、後続を振り切る余力がなくなる。','2周目の坂で無理に追いつこうとすると、ためた脚を直線まで残しにくい。','坂を2度越えるため、位置を上げるタイミングで残せる脚が変わる。','2周目の坂を越えても伸びる'],
    hanshin1600:['前が下りで先に加速しても、長い直線の急坂で脚が鈍れば後ろに詰められる。','長い直線を使って差を詰められる半面、下りで脚を使いすぎると最後の急坂が響く。','下りから動いても長い直線と急坂が残るため、仕掛けの早さだけでは決めにくい。','ゴール前の急坂でも伸びる'],
    tokyo2400:['前で運べても、長い直線の坂で脚が鈍ると後続に差を詰める時間を与える。','長い直線を使える分、坂を越えても脚が続けば前を捉える機会がある。','長い直線では、坂を越えても脚が残るかで位置の利が変わる。','坂を越えた後も加速を保てる'],
    urawa2000:['小回りで直線が短く、前が先に動ければ後ろは追いつく時間が少ない。','短い直線を待つと届かない恐れがあり、小回りのコーナーで差を詰めたい。','小回りで直線が短いため、直線入り口までの立ち回りが鍵になる。','小回りでも勢いを保てる'],
    ooi2000:['平坦な直線386m。逃げ・先行馬は後続の仕掛けに対応しても最後まで脚を残したい。','長い直線を生かし、前を追うために使う脚と末脚の余力を比較したい。','初角まで約500m。位置取りの自由と砂被り、外回しの距離ロスを比較する。','長い直線で脚を持続できる'],
    sonoda1400:['直線が213mしかなく、前を射程に入れるまでに外を回らされる馬には時間が少ない。','直線は213m。小回りで外を回る距離を抑えないと、差す脚があっても届きにくい。','直線が213mと短いため、砂の走りやすさと4角までの距離ロスを見比べたい。','4角からスムーズに加速できる'],
    nagoya2000:['直線は240m。前で6回の旋回をロスなくこなせれば、後続は差を埋めにくい。','6回の旋回で外を回っては、240mの直線で差す余力が残りにくい。','6回の旋回での距離ロスが、短い直線に向く時の位置と余力を左右する。','旋回しながらスピードを保てる'],
    chukyo1800:['下りで後ろに並ばれまいと脚を使うと、前は直線の急坂で苦しくなる。','下りのカーブで差を詰められれば、急坂で前が鈍った時にためた脚を活かせる。','下りのカーブで位置を取るために使った脚が、直線の急坂で響きやすい。','下りで加速して急坂でも粘れる']
  };
  // 馬場状態は足元の条件、走破時計と上がりは別々の観測。ペースやTBを推定しない。
  const steepFinish=new Set(['nakayama2000','nakayama2500','nakayama1200','chukyo1800','hanshin1600']);
  function surfaceDemand(t,ahead,behind){
    const wet=['slightly','heavy','bad'].includes(t.going);
    const going=t.going==='unknown'?'':GOING[t.going]+(t.going==='good'?'馬場で':'で');
    const dirt=RaceContext.isDirt(t.course);
    const footing=wet?(dirt?'湿った砂':t.course?'湿った芝':'湿った馬場'):'';
    const phase=t.event!=='base'?'早めの進出':t.shape==='lull'?'緩み明けの再加速':t.pace==='H'?'速い流れの追走':'追走';
    const stretch=steepFinish.has(t.course)?'最後の急坂で':t.course==='tokyo2400'?'直線の坂を越えた後に':'ゴール前で';
    const risk=ahead?'リードを失いかねない':behind?'前を捉える脚が残りにくい':'もうひと伸びを欠きやすい';
    const load=footing?footing+'で脚を取られ、':'';
    const accel=t.shape==='lull'?'再加速':'仕掛け';
    const clock=t.clock;
    if(t.finish==='tough'){
      const observed={
        slow:'走破時計も上がりもかかるなら',
        fast:'走破時計が速くても上がりがかかるなら',
        standard:'走破時計が標準でも上がりがかかるなら',
        none:'上がりがかかるなら'
      }[clock];
      const strain=clock==='slow'?(ahead?'一瞬の加速だけでは押し切りにくい。':'仕掛けてからも脚を長く使えるかが問われる。'):
        clock==='fast'?'速い時計に対応しながら終盤の余力も残したい。':'最後にどれだけ減速を抑えられるかが鍵になる。';
      return 'ただ、'+going+observed+'、'+strain+load+phase+'に余分な力を使えば、'+stretch+risk+'。';
    }
    if(t.finish==='quick'){
      const observed={
        slow:'走破時計がかかっても上がりが速いなら',
        fast:'走破時計も上がりも速いなら',
        standard:'走破時計が標準でも上がりが速いなら',
        none:'上がりが速いなら'
      }[clock];
      const response=ahead?'先に加速して後続に差を詰めさせない反応の速さが生きる。':
        '前も速い脚を使えるため、仕掛けに遅れると差を詰める時間が足りなくなる。';
      return going+observed+'、'+(wet?footing+'でも'+accel+'に手間取らないことが大切だ。':'')+response;
    }
    if(clock==='slow')return going+'走破時計がかかるなら、'+load+phase+'に力を使いすぎていないかを見たい。上がりもかかるとは限らず、仕掛けに反応する余力も必要になる。';
    if(clock==='fast')return going+'走破時計が速いなら、楽に位置を保てる基礎スピードが欲しい。'+load+'追走に脚を使えば、'+stretch+risk+'。';
    if(clock==='standard')return going+'走破時計が標準なら、時計だけでは終盤の余力は読めない。'+(wet&&dirt?'脚抜き・砂の抵抗も断定しない。':'')+(wet?footing+'でも':'')+phase+'の後に脚が続いたかを過去走で確かめたい。';
    if(wet)return GOING[t.going]+'で足元が滑れば、'+phase+'に余分な力を使い、'+stretch+risk+'。同じ馬場状態での走りを確かめたい。';
    if(t.going==='good')return '良馬場でも時計の出方は一定ではない。'+phase+'で無理をすると、'+stretch+risk+'。';
    return '';
  }

  function synthesis(t,names){
    const good=names[0];
    const leads=good.some(s=>/^(逃げ|先行)/.test(s));
    const stalks=good.some(s=>/^(中団|後方)/.test(s));
    const ahead=leads&&!stalks, behind=stalks&&!leads;
    const course=terrain[t.course];
    const {effective,conflict}=RaceContext.resolveLane({tb:t.tb,tags:{inside:t.inside}});
    const wet=['slightly','heavy','bad'].includes(t.going);
    const demand=surfaceDemand(t,ahead,behind);
    const short=['nakayama2000','nakayama1200','sonoda1400','urawa2000','nagoya2000'].includes(t.course);
    const lane=t.inside!=='none'?t.inside:effective.tb;
    const finish=course?.[3]||(t.shape==='lull'?'緩み明けにすぐ反応できる':'最後まで脚を持続できる');

    // 一番の分かれ目を選ぶ。例えば短い直線では、内の損得も
    // 「どの進路で、いつ前を射程に入れるか」という同じ問題になる。
    const chase=short && t.bias==='closer' && stalks;
    const runIn=t.course==='nakayama2000'?'中山の直線は310mと短く':'直線が短く';
    const opening=contest(t);
    let question='';
    let path='';
    if(conflict){
      question='内の伸びに関する観測が食い違うため、進路の優劣は判断保留。'+(course?.[ahead?0:behind?1:2]||'');
      path='馬群の中でも進路を選べて、';
    }else if(lane==='insidebad'){
      if(short){
        question=ahead?runIn+'、先に加速できる前の馬に利がある。ただし、傷んだ内で勢いを失えば、最短距離を通る利も薄れる。':
          runIn+'、早めに前との差を詰めたい。傷んだ内を通って勢いを失うと、立て直す時間がほとんどない。';
      }else{
        question=ahead?'前の位置を守ろうと傷んだ内にこだわると、距離を節約しても再び加速するために余分な脚を使いかねない。':
          '前との差を詰めたい時に傷んだ内を通ると、近道をしても加速が鈍る恐れがある。';
      }
      path='傷んだ内を避けながら距離ロスを抑え、';
    }else if(lane==='outer'){
      question=short?runIn+'、伸びる外を選んでも大きく回っては距離のロスを取り戻しにくい。':
        ahead?'前の位置を守りながら伸びる外に出せるかが鍵になる。早くから外を回り続けると、ためた脚を使いかねない。':
          '前との差を詰めるには、外の伸びが余分に走る距離を補えるところで進路を変えたい。';
      path='必要なところで外へ出して、';
    }else if(lane==='rail'||lane==='inner'){
      const line=lane==='rail'?'ラチ沿い':'内';
      question=ahead?'先に伸びる'+line+'を押さえられれば、後続が外から迫る間も距離を節約して脚を残せる。':
        '伸びる'+line+'を通って前との差を詰めても、'+(short?'短い直線で前が壁になると抜け出す時間がなくなる。':'仕掛けたい時に包まれては、ためた脚を活かせない。');
      path=line+'で包まれず、';
    }else if(lane==='flat' && demand && ahead && short){
      question=runIn+'、内外の伸びに差がなければ、前で距離を節約する利が大きい。';
    }else if(lane==='flat'){
      question=ahead && short?runIn+'、内外の伸びに差がなければ、外を回る後続が距離のロスを取り戻す時間は限られる。':
        ahead?'内外の伸びに差がなければ、後続を外に回らせながら距離を節約できる前の馬に利がある。':
          '内外の伸びに差がなければ、'+(short?'短い直線に入るまでに':'前を追う時に')+'どれだけ距離を損せずに動けるかが勝負になる。';
      path='コーナーで距離を損せず、';
    }else if(chase){
      question=runIn+'、前が加速してから追い出しては間に合わない恐れがある。';
    }else if(course){
      question=course[ahead?0:behind?1:2];
    }

    const lead=ahead?'無理なく前につけ、':chase?'4角までに前を射程に入れ、':
      behind?'前を深追いせずに脚を残し、':'追走に脚を使いすぎず、';
    // 時計と上がりは別々の観測。時計から逃げ馬のペースは推定しない。
    const ground=wet?'道悪でも':t.cushion!=='unknown'?'同じ硬さの芝でも':'';
    let ability=finish;
    if(t.finish==='tough'){
      if(!course)ability=t.shape==='lull'?'再加速後の伸びを持続できる':'最後まで減速を抑えられる';
      else if(wet&&steepFinish.has(t.course))ability='力強く踏み込んで急坂での減速を抑えられる';
      else if(!ground)ability=(t.shape==='lull'?'再加速した後も':'追走後も')+finish;
    }else if(t.finish==='quick'){
      ability=course?'仕掛けに素早く反応し、'+finish:'仕掛けに素早く反応して鋭い末脚を使える';
    }else if(t.clock==='fast'){
      ability='速い時計に対応して'+finish;
    }
    const pick=t.bias==='front' && t.event!=='base' && good.includes('先行')?
      '無理なく先行し、仕掛けへの対応で余計に消耗せず、'+path+ground+ability+'馬を評価したい。進出する馬は前との差と進出後の余力が条件になる。':
      chase&&leads?
      '自分のリズムで運べる逃げ馬に加え、4角で前を射程に入れ、'+path+ground+ability+'中団の馬を評価したい。':
      lead+path+ground+ability+'馬を評価したい。';
    return {reason:opening+question+demand,pick};
  }
  function basicFlow(t,p){
    const title=headlines[p.id];
    const lead=t.formation==='tanki'?'逃げ馬が自分のリズムで運びやすい。':'先頭争いで相手に合わせると、リズムを崩す恐れがある。';
    const pace={
      S:'流れが遅く、前も脚を残せる。後ろは前との差を詰めた上で、さらに速い脚が必要になる。',
      M:'追走の負荷が続くため、前にいても無理をすれば最後のひと伸びを欠きやすい。',
      H:'前は速い流れで消耗しやすい。後続は深追いせず脚を残す想定で、同じ速さで追えば消耗する。'
    };
    if(t.shape==='steady')return [title,lead+'道中に大きな緩みはない。'+pace[t.pace]];
    const start={
      S:'スローからさらに緩む。',
      M:'平均ペースで追走した後に息が入る。',
      H:'序盤の速さによる消耗は残る。後続も深追いすれば脚を使う。'
    };
    const condition=t.formation==='kyogo'?'競り合う馬が互いに緩められることが前提。':'逃げ馬が自らペースを落とし、';
    return [title,start[t.pace]+condition+'全馬が減速すればどの馬も脚をためられる。逃げ・先行は前方の位置取りの利を保ったまま再加速しやすい。'];
  }
  function selection(t){
    const tips=[];
    const check=[];
    if(t.course)check.push(courseChecks[t.course][1]);
    if(t.event==='early'||t.event==='makuri')check.push('早く動いた後の余力');
    if(['slightly','heavy','bad'].includes(t.going))check.push('道悪での走り');
    if(t.cushion!=='unknown')check.push('同じ硬さの芝での走り');
    if(t.clock==='fast')check.push('速い時計への対応');
    if(t.finish==='quick')check.push('仕掛け直後の加速');
    if(t.clock==='slow'||t.finish==='tough')check.push('消耗戦での粘り');
    if(check.length)tips.push('過去走で確認したい点：'+check.join('、')+'。');
    return tips;
  }
  function build(t,data){
    const p=data.patterns.find(p=>p.formation===t.formation && p.pace===t.pace && p.shape===t.shape);
    if(!p||!['base','early','makuri'].includes(t.event))return null;
    const {rows,names}=compare(t);
    const label=RaceContext.outlook(t).label;
    const race=courses[t.course]?.[0]||'コース未設定';
    const {conditions}=environment(t);
    const basic=[...basicFlow(t,p),RaceContext.inputContext,paceLimits(t)];
    const {reason,pick}=synthesis(t,names);
    const course=courseChecks[t.course];
    const verdicts=readStyles(t,rows);
    const tips=[...roleChecks(t),...selection(t)];
    if(verdicts[2][1])tips.push('不利な脚質でも、勝負所で動ける機動力や卓越した末脚で好走する場合がある。');
    const lullAbility={
      S:'折り合いと再加速の鋭さ。前も脚をためやすく、緩み明けの一瞬の反応で差がつきやすい。',
      M:'追走力と終盤の余力の両立。平均ペースの追走で脚を使いすぎると、中盤で息を入れても再加速した後の伸びを欠きやすい。',
      H:'速い序盤に耐える力と、再加速後の持続力。中盤で緩んでも序盤の消耗は残るため、最後まで脚が続くかを見たい。'
    };
    const abilities=[t.shape==='lull'?
      (lullAbility[t.pace]||'緩みで折り合い、再加速する力。ペースが戻る時に反応が遅れると、ためた脚を位置取りに活かしにくい。'):
      ({S:'折り合いと加速力。前も余力を残すので、仕掛けにすぐ反応できるかを見たい。',M:'追走力と末脚の両立。巡航で無理をすると、仕掛けに使う脚が残らない。',H:'速い流れへの耐性と持続力。無理に追えば消耗し、離れすぎれば差を埋める末脚も要る。'})[t.pace]||'追走に使う力と終盤の余力を、想定ペースごとに見比べたい。'];
    if(course)abilities.push(course[0]);
    if(t.event==='makuri'||t.event==='early')abilities.push('長く脚を使う力。早めに動いた馬は、進出に使った分だけゴールまでの余力が問われる。');
    if(t.finish==='quick')abilities.push('速い上がりに対応する瞬発力。仕掛けてすぐにトップスピードに乗れるかを見る。');
    if(t.finish==='tough'||t.clock==='slow')abilities.push('消耗しても減速を抑える力。苦しくなってからも伸びた実績を確認。');
    if(t.clock==='fast' && t.finish==='none')abilities.push('速い時計でも楽に追走できる基礎スピード。終盤に脚を残せるかが鍵。');
    if(['slightly','heavy','bad'].includes(t.going))abilities.push('道悪でも姿勢を保つ力。滑ったり脚を取られたりして余分な力を使わないかを見る。');
    return {race,conditions,label,basic,reason,pick,verdicts,tips,abilities,rows,ref:reference(t,data.patterns)};
  }
  return {build,environment};
})();
