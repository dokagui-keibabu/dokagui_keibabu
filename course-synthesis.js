// 07「なぜ有利なのか」の文章だけを作る。枠は想定進路の例であり、枠や季節に点を付けない。
// 02のレース別研究、任意の基本展開、コース別の既存判定はそれぞれ独立して扱う。
const CourseSynthesis = (() => {
  const courses = {
    nakayama2000: {
      base:'中山の内回りは直線が310mと短く、前で運べる馬に位置の利がある。外枠でも序盤の坂で無理をせずに内へ寄せられれば、4回のコーナーで距離を節約できる。',
      move:'3〜4角', end:'最後の急坂', skill:'最後の坂でも脚色が鈍らない', short:true
    },
    nakayama2500: {
      base:'中山芝2500mは最初のコーナーまでが短い。内枠からすんなり内を取れば、6回のコーナーで距離を節約して最後の急坂に脚を残せる。',
      move:'最後の3〜4角', end:'2度目の急坂', skill:'折り合って最後の坂まで脚を持続できる', short:true
    },
    nakayama1200: {
      base:'中山ダート1200mは外枠の方が芝を長く走れ、進路を選びやすい。ただし、下りで先行争いが長引くと短い直線でも急坂で脚が鈍る。',
      move:'4角', end:'ゴール前の急坂', skill:'速い追走の後も急坂で踏ん張れる', short:true
    },
    chukyo1800: {
      base:'中京では発走直後の坂で無理をせず、下りのカーブから加速したい。内枠は距離を節約しやすい分、砂を被っても動けるかが問われる。',
      move:'下りのカーブ', end:'直線の急坂', skill:'下りで加速して急坂まで脚を持続できる'
    },
    urawa2000: {
      base:'浦和は小回りで直線も短く、外を回って失った距離を取り戻しにくい。外枠でも最初のコーナーまでに内へ寄せられれば、このロスを抑えられる。',
      move:'最後の3〜4角', end:'短い直線', skill:'小回りで加速してそのまま脚を持続できる', short:true
    },
    ooi2000: {
      base:'大井外回りは初角まで約500m、ゴール前直線386m。位置を選ぶ余地があるが、競り合いと有力馬の進出で追走の負担は変わる。内枠は距離を節約しやすいが砂被りや包まれるリスクがあり、外枠は進路を選びやすい分、外を回り続けるロスに注意したい。',
      move:'3〜4角', end:'長い直線', skill:'追走後も加速し、末脚を持続できる'
    },
    sonoda1400: {
      base:'園田は直線が213mと短く、勝負所で前との差を詰めておきたい。内枠から小さく回れば近道になるが、深い砂に脚を取られると勢いを失う。',
      move:'3〜4角', end:'短い直線', skill:'砂の抵抗に負けず小回りで加速できる', short:true
    },
    nagoya2000: {
      base:'名古屋の2000mは6回のコーナーで距離のロスが重なる。内枠から小さく回れば脚を残しやすいが、内の砂が深いと負担も増える。',
      move:'最後の3〜4角', end:'短い直線', skill:'進出してからも長く脚を使える', short:true
    },
    tokyo2400: {
      base:'東京の長い直線では坂を越えた先でもうひと伸びが要る。内枠から道中の距離を節約できれば、ここに余力を回せる。',
      move:'直線の入り口', end:'坂を越えた後の追い比べ', skill:'坂を越えてからも末脚を持続できる'
    },
    hanshin1600: {
      base:'阪神の外回りは下りで加速してから長い直線と急坂が待つ。内枠から距離を節約できれば、坂まで脚を残しやすい。',
      move:'4角の下り', end:'最後の急坂', skill:'下りで加速し、急坂でもスピードを保てる'
    },
    kyoto1600: {
      base:'京都の外回りは3角の坂を越えて4角へ下る。内枠から小さく回っても、出口で包まれると下りの勢いを直線に持ち込めない。',
      move:'4角の下り', end:'平坦な直線', skill:'下りで加速して直線でもスピードを保てる'
    },
    kyoto3200: {
      base:'京都の3200mでは淀の坂を2度越える。内枠からすんなり内で折り合えれば、距離を節約して2周目の仕掛けに脚を残せる。',
      move:'2周目の坂の下り', end:'最後の直線', skill:'2度目の坂を越えても長く脚を使える'
    }
  };

  // どこで動きたいかによって、同じ走路を選ぶ利点と代償が変わる。
  function route(c,raw,resolved){
    const {position,inside}=raw.tags;
    const front=position==='front', chase=position==='closer';
    const at=c.move;
    const lane=inside==='none'?resolved.effective.tb:inside;
    const missed=c.short?'短い直線では遅れを取り戻しにくい':'追い出してから脚を使える区間が短くなる';
    if(resolved.conflict){
      return {
        why:'内外の観測が食い違うため、どちらが伸びるかは保留にする。'+at+'で前が塞がれば、'+missed+'。',
        path:'馬群の動きに応じて進路を変え、', cost:'進路を探して加速し直すと'
      };
    }
    if(lane==='insidebad'||lane==='outer'){
      const bad=lane==='insidebad';
      const trade=bad?'傷んだ内で勢いを失えば、近道の利は薄れる':'外が伸びるからといって、道中から外を回り続けると余分に脚を使う';
      const aim=front?'前が残りやすい日だけに、先行馬が位置を守ったまま':
        chase?'差しが届く傾向を生かす鍵は、':'距離のロスを抑えながら';
      return {
        why:trade+'。'+aim+at+'で'+(bad?'荒れた区間を避けられるか':'伸びる外へ出せるか')+(chase?'にある。':'が鍵になる。'),
        path:bad?'傷んだ内を避けつつ距離ロスを抑え、':'仕掛けどころで外へ持ち出し、',
        cost:bad?'荒れた内を避けて大外まで膨れると':'外を回りながら早くから追い出すと'
      };
    }
    if(lane==='inner'||lane==='rail'){
      const line=lane==='rail'?'ラチ沿い':'内';
      return {
        why:front?'前が残りやすく、伸びる'+line+'を先に押さえれば、後続が外を回る間に距離を稼げる。'+at+'で自分から仕掛けられるのも強みだ。':
          (chase?'差しが届き、':'')+line+'が伸びるなら、ここを通って前との差を詰めたい。ただ、'+at+'で前が塞がると'+missed+'。',
        path:line+'を無駄なく回って進路を確保し、',
        cost:front?'内を取ろうと競り合えば':'いったん減速してから加速し直すと'
      };
    }
    const even=lane==='flat';
    const setup=even?'内外の伸びに差がなければ、':'内外の伸びが分からない段階では、';
    let why;
    if(front){
      why=even?'内外の伸びに差がなく前も残りやすい日は、先行馬が内を通って'+at+'で先に動くと、外を回る後続は差を詰めにくい。':
        '前が残りやすくても、内外どちらが伸びるかはまだ分からない。'+at+'で後続より先に動ける位置を無理なく取れるかに注目したい。';
    }else if(chase){
      why=(c.short?'差しが届く日でも直線を待っていては間に合わない恐れがある。':'差しが届く日も、前を追って早くから動けば余力を失う。')+
        setup+at+'で'+(even?'大きく外を回らずに前を射程に入れたい。':'馬群の動きに応じて進路を選べるかを見たい。');
    }else{
      why=setup+(even?'近道をしても馬群に包まれると、その分の利を失う。':'枠順だけで進路を決めつけにくい。')+
        at+'で仕掛ける進路が開きそうか、周りの馬の並びを確かめたい。';
    }
    return {
      why,
      path:even?'コーナーで距離を損せず、':'進路を選べる位置で運び、',
      cost:front?'先行争いに脚を使いすぎると':chase?'早くから前を追いかけると':'序盤の位置争いで消耗すると'
    };
  }

  function build(key,raw,resolved,month,treatment){
    const c=courses[key], r=route(c,raw,resolved);
    const {position,clock,finish}=raw.tags;
    const front=position==='front', chase=position==='closer';
    const dirt=RaceContext.isDirt(key);
    const wet=['slightly','heavy','bad'].includes(raw.going);
    const going=raw.going==='unknown'?'':RaceContext.GOING[raw.going]+(wet?'で':'馬場で');
    const footing=wet?(dirt?'湿った砂':'湿った芝'):
      !dirt&&['soft','semiSoft'].includes(raw.cushion)?'柔らかめの芝':'';
    const risk=front?'踏ん張る余力を失いかねない':chase?'前を捉える脚が残りにくい':'もうひと伸びを欠きやすい';
    const type=front?'先行馬':chase?'差し馬':'馬';
    let reason='', ability=c.skill;
    if(finish==='quick'){
      const time={fast:'走破時計も上がりも速い',slow:'走破時計がかかっても上がりが速い',standard:'走破時計が標準でも上がりが速い',none:'上がりが速い'}[clock];
      reason=going+time+'なら、'+(front?'仕掛けに手間取ると後続にも加速する時間を与えてしまう。':'前も速い脚を使えるだけに、仕掛けが遅れるほど差を詰めにくい。');
      ability=(footing?footing+'でも':'')+'すぐに加速できる';
      if(key==='tokyo2400')ability='すぐに反応して坂の先まで伸びる';
    }else if(finish==='tough'||clock==='slow'||clock==='fast'){
      const time=finish==='tough'?{fast:'走破時計が速くても上がりがかかる',slow:'走破時計も上がりもかかる',standard:'走破時計が標準でも上がりがかかる',none:'上がりがかかる'}[clock]:
        clock==='fast'?'走破時計が速い':'走破時計がかかる';
      reason=going+time+'条件では、'+r.cost+'、'+c.end+'で'+risk+'。';
      if(clock==='fast')ability='速い追走の後も減速を抑えられる';
    }else if(footing){
      reason=footing+'で踏ん張りが利かないと、進路が開いても加速が遅れ、'+c.end+'で脚が続かない恐れがある。';
    }else if(clock==='standard'){
      reason='走破時計が標準でも、'+r.cost+'、'+c.end+'で'+risk+'。';
    }else if(['nakayama1200','chukyo1800'].includes(key)&&['12','1','2'].includes(month)&&treatment==='未確認'){
      reason='冬場で時計の出方も分からないため、追走の負担を見積もる前に凍結防止剤の散布状況と当日の時計を確かめたい。';
    }
    return [c.base,r.why+reason,r.path+ability+type+'を評価したい。'];
  }
  return {build};
})();
