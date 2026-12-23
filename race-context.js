// 両ページで共有する基本条件。URLには選択値だけを渡し、補正結果やメモは渡さない。
const RaceContext = (() => {
  const courses = {
    kyoto1600: ['京都 芝1600m（外）','3角の坂を越えて下り、平坦な直線へ。下りからの加速をどこまで保てるか。'],
    kyoto3200: ['京都 芝3200m（外）','淀の坂を2回越える。道中の折り合いと、2周目に動き出すタイミングに注目。'],
    hanshin1600: ['阪神 芝1600m（外）','外回りの下りから長い直線へ。加速した後もゴール前の急坂が残る。'],
    tokyo2400: ['東京 芝2400m','長い直線の途中に上り坂。坂を越えてからも脚を使えるか。'],
    urawa2000: ['浦和 ダート2000m','小回りで直線が短い。先行争いと中盤で位置を上げるタイミングに注目。'],
    sonoda1400: ['園田 ダート1400m','1周1051mの小回りと直線213m。砂厚の内外差と距離ロス、勝負所までの位置取りが重要。'],
    nagoya2000: ['名古屋 ダート2000m','6回の旋回による距離ロスと砂の走りやすさを比較。最後の直線は240m。勝負所までの位置と持続力を重視。'],
    chukyo1800: ['中京 ダート1800m','下りのスパイラルカーブから直線の急坂へ。コーナーでの加速と坂での余力に注目。'],
    nakayama2500: ['中山 芝2500m（内回り）','短い初角までに位置を取り、6回の旋回で距離ロスを抑える。勝負所で動ける機動力と最後の坂までの余力が鍵。'],
    nakayama2000: ['中山 芝2000m（内回り）','直線310m、急坂を2度通過。序盤の位置取りと余力、勝負所での機動力、最後の坂まで脚を持続する力が重要。'],
    nakayama1200: ['中山 ダート1200m','芝スタートから速い位置取り争いになりやすい。短い直線に急坂があり、追走後の余力が鍵。']
  };
  const fields = {
    formation:{tanki:'単騎',kyogo:'競合'},
    pace:{S:'S スロー',M:'M ミドル',H:'H ハイ'},
    shape:{steady:'一定型',lull:'中緩み型'}
  };
  const biases = {closer:'後方有利',none:'補正なし',front:'前方有利'};
  const allowed = {...fields,course:courses,bias:biases};
  const caveat = 'ただし、後続の動き・コース形態・馬場のバイアスによって、有利・不利は変化します。';
  // 基本展開の条件付き考察を有利な条件と不利な条件に分ける。総合点・着順は算出しない。
  const outlooks = {
    tanki_S_steady:['前で脚をため、直線で加速できる逃げ・先行馬','前との差を埋める末脚が足りない中団・後方馬'],
    tanki_S_lull:['緩みで脚をため、再加速できる逃げ・先行馬','前との差が残ったまま再加速で遅れる馬'],
    tanki_M_steady:['自分のペースで運べる逃げ馬、無理なく追走できる先行馬','追走に脚を使い、前との差を詰める余力がない馬'],
    tanki_M_lull:['中盤で息を入れて位置の利を保つ逃げ・先行馬', '前との差を残したまま再加速を迎える後方馬'],
    tanki_H_steady:['深追いせず自分のペースで脚を残せる中団・後方馬', '速い流れで消耗する先行馬。逃げ馬の位置の利はペース管理次第'],
    tanki_H_lull:['速い序盤の後に息を入れ、もう一度加速できる馬','序盤の消耗が大きく、緩んでも再加速の余力が残らない馬'],
    kyogo_S_steady:['先頭争いを避けて前の位置を取れる先行馬','競り合いで自分のリズムや仕掛けの自由を失う馬'],
    kyogo_S_lull:['前にいながら息を入れ、再加速にも対応できる馬','競り合いで緩められず、相手の再加速に対応できない馬'],
    kyogo_M_steady:['競り合わず、無理なく追走できる先行馬','先頭争いで相手に合わせて余分に脚を使う馬'],
    kyogo_M_lull:['中盤で息を入れ、前の位置を活かせる逃げ・先行馬', '全体が減速し、前との差を縮められない後方馬'],
    kyogo_H_steady:['競り合いを避け、前との差を詰める脚を残した馬','速い流れに加えて競り合いでも消耗する馬'],
    kyogo_H_lull:['速い流れを追走した後も再加速できる馬','序盤の競り合いで消耗し、緩んでも脚を残せない馬']
  };
  function normalize(input) {
    const result = {};
    for (const [key, options] of Object.entries(allowed)) {
      const value = input[key];
      result[key] = typeof value==='string' && Object.hasOwn(options,value) ? value : null;
    }
    result.bias ??= 'none';
    return result;
  }
  function read() {
    return normalize(Object.fromEntries(new URLSearchParams(location.search)));
  }
  function link(page,input) {
    const params = new URLSearchParams();
    for(const [key,value] of Object.entries(normalize(input))) if(value) params.set(key,value);
    for(const a of document.querySelectorAll('a[data-transfer]')) a.href=page+'?'+params;
  }
  function outlook({formation,pace,shape}) {
    const pair=outlooks[[formation,pace,shape].join('_')];
    if(!pair)return null;
    return {label:[fields.formation[formation],pace,fields.shape[shape]].join('・'),good:pair[0],bad:pair[1]};
  }
  return {courses,fields,biases,caveat,normalize,read,link,outlook};
})();
