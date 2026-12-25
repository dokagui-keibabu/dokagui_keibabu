// 予想画面とコピーに共通の読み取り。評価・補正は PaceRatings だけで行う。
const PaceForecast = (() => {
  const {courses,fields,TB,GOING,CUSHION,observations,isDirt,raceName}=RaceContext;
  const groups=['有利な脚質','条件次第','不利な脚質'];

  // 共通の余力（例：Sで全脚質が脚をためられる）は脚質差の根拠にしない。
  // 符号が対立する場合や標準をまたぐ幅は保留。加算・順位付けはしない。
  function direction(row,rows){
    const [position,stamina]=row.cols.map(c=>c.g);
    const common=rows.every(r=>r.cols[1].g===stamina) || rows.every(r=>r.cols[1].g>0);
    const signs=new Set([position,common?0:stamina].flat().filter(Boolean).map(Math.sign));
    if(Array.isArray(position) && position[0]<=0 && position[1]>=0)return 1;
    return signs.size!==1?1:signs.has(1)?0:2;
  }
  function compare(t,patterns){
    const choices=patterns.filter(p=>Object.keys(fields).every(k=>!t[k]||p[k]===t[k]));
    const events=t.event==='unknown'?['base','early','makuri']:[t.event];
    const cases=choices.flatMap(p=>events.map(event=>PaceRatings.evaluate({...p,event,bias:t.bias})));
    const names=groups.map(()=>[]);
    cases[0].forEach(({style},i)=>{
      const outcomes=new Set(cases.map(rows=>direction(rows[i],rows)));
      const group=outcomes.size===1?[...outcomes][0]:1;
      names[group].push(style+(i===PaceRatings.actorIndex(t.event)?'（動く1頭）':''));
    });
    return {rows:cases.length===1?cases[0]:null,names};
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
    nakayama2000:['直線は310m。前との差を詰める時間が短く、前で余力を残せれば位置の利が活きやすい。','短い直線に備え、勝負所で動ける機動力が欲しい。最後の急坂でも伸び続けるには、パワーと持続力が必要。','追走後の急坂での伸び'],
    nakayama2500:['最初のコーナーまでが短く、6回の旋回で外を回り続けると距離を損する。','早めに位置を取り、勝負所で動ける機動力。道中のロスを抑え、最後の急坂を上り切るパワーも欲しい。','初角までの位置取りと勝負所の反応'],
    nakayama1200:['芝スタートで序盤が速くなると、前に出るための消耗が急坂で響きやすい。','速い追走の後も、急坂で踏ん張れるパワー。短い直線に入るまでに位置も確保したい。','速い入りの後の坂での粘り'],
    kyoto1600:['3角の坂を越えて下りに入る。下りで勢いをつけられれば、直線を待たずに差を詰める余地がある。','下りで加速してから平坦な直線まで、スピードを長く保つ力。','下りでの加速後の伸び'],
    kyoto3200:['淀の坂を2回越えるため、早く動きすぎると終盤の余力を失いやすい。','道中の折り合い。2周目の坂で動く余力を残せるかを見る。','長距離での折り合いと動き出す位置'],
    hanshin1600:['外回りの下りから長い直線へ。早めに加速すると、最後の坂での余力が問われる。','下りからの加速を長く保つ持続力と、最後の急坂で失速を抑えるパワー。','下りから加速した後の坂での粘り'],
    tokyo2400:['直線が長く、前にいても途中の坂で脚を使い切れば後続に差を詰められる。','坂を越えてからも伸びる持続力。直線の入りだけの速さでは足りない。','直線の坂を越えてからの伸び'],
    urawa2000:['小回りで直線が短い。後ろの馬は直線を待つと前を捕まえる時間が限られる。','コーナーで動ける機動力。中盤から位置を確保できるかを見る。','直線を向くまでの位置取り'],
    sonoda1400:['直線は213m。外を回りすぎると直線だけでは距離ロスを取り戻しにくい。','小回りでの立ち回り。砂の走りやすさと距離ロスを見比べて進路を選べる馬を探す。','小回りでの進路取り'],
    nagoya2000:['6回の旋回で距離ロスが重なる。直線は240mで、勝負所までの位置が響きやすい。','小回りで位置を保つ器用さと、短い直線まで脚を持続させる力。','旋回中の距離ロスと勝負所の位置'],
    chukyo1800:['下りのスパイラルカーブで位置を上げても、余力を失うと直線の急坂で苦しくなる。','コーナーでの加速力と、直線の急坂で踏ん張るパワー。仕掛け後の余力を比べたい。','コーナーで動いた後の坂での粘り']
  };
  function lane(t){
    const {effective,conflict}=RaceContext.resolveLane({tb:t.tb,tags:{inside:t.inside}});
    if(conflict)return ['内外の観測が食い違うため判断保留。区間ごとの伸びを再確認。','進路の決め打ちを避け、馬群の中でも動ける馬'];
    if(t.inside==='insidebad')return ['内が荒れて伸びない区間では、距離を節約しても脚を取られる可能性がある。外枠や差しが有利とは限らない。','傷んだ内を避けながら距離ロスを抑えられる馬'];
    if(t.inside==='rail')return ['内ラチ沿いで伸びる区間を通れれば距離も節約できる。内全体に広げて考えない。','包まれずにラチ沿いの進路を取れる馬'];
    return {
      inner:['伸びる内を通れれば距離も節約できる。包まれて動けないリスクには注意。','内で距離を稼ぎ、仕掛ける進路も確保できる馬'],
      outer:['外の伸びが距離ロスを上回るかが鍵。外枠や差しの有利とは限らない。','外の良い部分を通り、回りすぎずに動ける馬'],
      flat:['進路による伸びの差が小さければ、コーナーで距離を損しない利点が残る。','距離を損せず、仕掛ける進路を取れる馬'],
      unknown:['内外の伸びは未確認。枠順から通る進路を決めつけない。','馬群で揉まれても自分のリズムで運べる馬']
    }[effective.tb];
  }
  function surface(t){
    const dirt=isDirt(t.course);
    const labels=[GOING[t.going]];
    if(dirt){
      for(const [key,label] of [['moist-goal','ゴール前'],['moist-corner','4角']]){
        if(t[key])labels.push(label+'含水率 '+t[key]+'%');
      }
      if(t['dirt-treatment']!=='未確認')labels.push('凍結防止剤 '+t['dirt-treatment']);
    }else if(t.course)labels.push('クッション値 '+CUSHION[t.cushion]);
    const wet=['heavy','bad','slightly'].includes(t.going);
    let text=wet?'水分のある馬場でも追走に余力を残せるか、同じ状態での走りを確認。':
      t.going==='good'?'良でも走りやすさは一定ではない。実際の時計と進路差を優先。':'良馬場とは仮定せず、当日の走りを確認。';
    if(dirt)text+=' 砂の含水率や整備だけで時計やTBは決めない。';
    else if(t.cushion!=='unknown')text+=' 硬さだけで時計を決めず、同じ反発条件での走りを比べる。';
    return [labels.join('・'),text];
  }
  function basicFlow(t,p){
    if(!p)return ['基本展開は未確定','未指定の条件を決めつけず、想定が変わっても共通する傾向を確認します。'];
    const lead=t.formation==='tanki'?'逃げ馬が自分のリズムで運びやすい。':'先頭争いで相手に合わせると、リズムを崩す恐れがある。';
    const pace={
      S:'流れが遅く、前も脚を残せる。後ろは前との差を詰めた上で、さらに速い脚が必要になる。',
      M:'追走の負荷が続くため、前にいても無理をすれば最後のひと伸びを欠きやすい。',
      H:'前は速い流れで消耗しやすい。後続は深追いせず脚を残す想定で、同じ速さで追えば消耗する。'
    };
    if(t.shape==='steady')return [p.title,lead+'道中に大きな緩みはない。'+pace[t.pace]];
    const start={
      S:'スローからさらに緩む。',
      M:'平均ペースで追走した後に息が入る。',
      H:'序盤の速さによる消耗は残る。後続も深追いすれば脚を使う。'
    };
    const condition=t.formation==='kyogo'?'競り合う馬が互いに緩められることが前提。':'逃げ馬が自らペースを落とし、';
    return [p.title,start[t.pace]+condition+'全馬が減速すればそれぞれ脚をためられる。前方の位置取りの利を保ったまま再加速しやすい。'];
  }
  function selection(t,names,pick){
    const front=names[0].length && names[0].every(x=>/^(逃げ|先行)/.test(x));
    const focus=names[0].length?names[0].join('・')+'の中でも':'脚質だけで絞らず';
    const plan=front?'無理なく前につけ、':t.pace==='H'?'前を深追いせずに脚を残し、':'追走で脚を使いすぎず、';
    const tips=[focus+'、'+plan+pick+'を評価したい。'];
    const check=[];
    if(t.course)check.push(courseChecks[t.course][2]);
    if(t.event==='early'||t.event==='makuri')check.push('早く動いた後の余力');
    if(['slightly','heavy','bad'].includes(t.going))check.push('道悪での走り');
    if(t.cushion!=='unknown')check.push('同じ硬さの芝での走り');
    if(t.clock==='fast')check.push('速い時計への対応');
    if(t.finish==='quick')check.push('仕掛け直後の加速');
    if(t.clock==='slow'||t.finish==='tough')check.push('消耗戦での粘り');
    if(check.length)tips.push('過去走で確認したい点：'+check.join('、')+'。');
    return tips;
  }
  function build(t,data,movement){
    const {rows,names}=compare(t,data.patterns);
    const p=data.patterns.find(p=>p.formation===t.formation && p.pace===t.pace && p.shape===t.shape);
    const label=[fields.formation[t.formation]||'隊列未指定',t.pace||'ペース未指定',fields.shape[t.shape]||'ラップ未指定'].join('・');
    const race=[courses[t.course]?.[0]||'コース未指定',raceName(t),t.season==='unknown'?'':t.season+'月'].filter(Boolean).join(' ／ ');
    const basic=basicFlow(t,p);
    const [route,pick]=lane(t);
    const [ground,impact]=surface(t);
    const course=courseChecks[t.course];
    const bias={
      front:'前が止まりにくければ、逃げ・先行は位置を活かしやすく、後続は早めに差を詰めたい。',
      closer:'差しが届きやすく、前の位置の利は弱まる。中団・後方が脚を残せるかを確認。'
    }[t.bias];
    const impacts=[['後続の動き｜'+RaceContext.movements[t.event],movement]];
    const missing=[];
    if(course)impacts.push(['コース形態',course[0]]);
    else missing.push('コース');
    if(t.tb==='unknown' && t.inside==='none')missing.push('内外TB');
    else impacts.push(['内外TB｜'+[t.tb==='unknown'?'':TB[t.tb],t.inside==='none'?'':observations.inside[t.inside]].filter(Boolean).join('・'),route]);
    if(t.bias==='none')missing.push('前後TB');
    else impacts.push(['前後TB｜'+RaceContext.biases[t.bias],bias]);
    if(t.going==='unknown' && t.cushion==='unknown' && !t['moist-goal'] && !t['moist-corner'] && t['dirt-treatment']==='未確認')missing.push('馬場');
    else impacts.push(['馬場｜'+ground,impact]);
    const clock={fast:'速い時計に対応できなければ、位置を保つだけで脚を使う。',slow:'時計がかかる分、追走後も脚を残せるかを重視。',standard:'時計だけで前後の優劣を決めず、追走の余力を比べる。'};
    const finish={quick:'前も速い脚を使えると、後ろはさらに鋭い末脚が必要。',tough:'最後に減速しやすいなら、脚を残した馬が差を詰める余地がある。'};
    if(!clock[t.clock])missing.push('時計');
    if(!finish[t.finish])missing.push('上がり');
    const speeds=[t.clock!=='none'&&observations.clock[t.clock],t.finish!=='none'&&observations.finish[t.finish]].filter(Boolean);
    if(speeds.length)impacts.push([speeds.join(' ／ '),[clock[t.clock],finish[t.finish]].filter(Boolean).join('')]);
    if(missing.length)impacts.push(['未確認・指定なし',missing.join('・')+'の影響は保留。']);
    const verdicts=groups.map((name,i)=>[name,names[i].join('・')||'明確な該当なし']);
    const tips=selection(t,names,pick);
    if(names[2].length)tips.push('不利な脚質でも、勝負所で動ける機動力や卓越した末脚で好走する場合がある。');
    if(!rows)tips.push('未指定の条件を変えても判断が一致する脚質だけを有利・不利とした。');
    if(t.event==='early'||t.event==='makuri')tips.push('進出による消耗は動く1頭だけ。同じ脚質の全馬には当てはめない。');
    const lullAbility={
      S:'折り合いと再加速の鋭さ。前も脚をためやすく、緩み明けの一瞬の反応で差がつきやすい。',
      M:'追走力と終盤の余力の両立。平均ペースの追走で脚を使いすぎると、中盤で息を入れても再加速した後の伸びを欠きやすい。',
      H:'速い序盤に耐える力と、再加速後の持続力。中盤で緩んでも序盤の消耗は残るため、最後まで脚が続くかを見たい。'
    };
    const abilities=[t.shape==='lull'?
      (lullAbility[t.pace]||'緩みで折り合い、再加速する力。ペースが戻る時に反応が遅れると、ためた脚を位置取りに活かしにくい。'):
      ({S:'折り合いと加速力。前も余力を残すので、仕掛けにすぐ反応できるかを見たい。',M:'追走力と末脚の両立。巡航で無理をすると、仕掛けに使う脚が残らない。',H:'速い流れへの耐性と持続力。無理に追えば消耗し、離れすぎれば差を埋める末脚も要る。'})[t.pace]||'追走に使う力と終盤の余力を、想定ペースごとに見比べたい。'];
    if(course)abilities.push(course[1]);
    if(t.event==='makuri'||t.event==='early')abilities.push('長く脚を使う力。早めに動いた馬は、進出に使った分だけゴールまでの余力が問われる。');
    if(t.finish==='quick')abilities.push('速い上がりに対応する瞬発力。仕掛けてすぐにトップスピードに乗れるかを見る。');
    if(t.finish==='tough'||t.clock==='slow')abilities.push('消耗しても減速を抑える力。苦しくなってからも伸びた実績を確認。');
    if(t.clock==='fast' && t.finish==='none')abilities.push('速い時計でも楽に追走できる基礎スピード。終盤に脚を残せるかが鍵。');
    if(['slightly','heavy','bad'].includes(t.going))abilities.push('道悪でも姿勢を保つ力。滑ったり脚を取られたりして余分な力を使わないかを見る。');
    return {race,label,basic,impacts,verdicts,tips,abilities,rows,ref:reference(t,data.patterns)};
  }
  return {build};
})();
