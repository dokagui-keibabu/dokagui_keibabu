/* Official notices only. Records are editorially verified; this is not a live web scraper. */
(() => {
  'use strict';
  const official={
    nakayama:['JRA 馬場情報','https://www.jra.go.jp/keiba/baba/'],
    chukyo:['JRA 馬場情報','https://www.jra.go.jp/keiba/baba/'],
    ooi:['TCK ニュース','https://www.tokyocitykeiba.com/news/'],
    urawa:['浦和競馬 公式情報','https://www.urawa-keiba.jp/'],
    sonoda:['園田・姫路競馬 公式情報','https://www.sonoda-himeji.jp/'],
    nagoya:['名古屋競馬 公式情報','https://www.nagoyakeiba.com/']
  };
  // 発表日・対象日・一次資料を確認できた記録だけを掲載。可能性は実施済みとしない。
  const records=[
    {venue:'nakayama',days:['2027-01-04','2027-01-05','2027-01-09','2027-01-10','2027-01-11','2027-01-16','2027-01-17','2027-01-23','2027-01-24'],published:'2026-12-28',kind:'possible',title:'第1回中山開催：凍結防止剤を散布する場合あり',url:'https://www.jra.go.jp/keiba/baba/overview/2027_1_nakayama.html'},
    {venue:'ooi',days:['2020-12-19','2020-12-20'],published:'2020-12-22',kind:'applied',title:'馬場全域に凍結防止剤を散布（対象日に実施、後日発表）',url:'https://www.tokyocitykeiba.com/news/49013/'}
  ];
  function get(venue,date){
    const source=Object.hasOwn(official,venue)?official[venue]:null;
    if(!source)return null;
    return {source,records:records.filter(r=>r.venue===venue&&r.days.includes(date))};
  }
  const advice='凍結・硬化を防ぐ整備。散布後に砂が締まれば脚抜きが良くなることも、粘りや抵抗が増せばパワーが必要になることもある（考察）。速い／遅いは実測で判断。';
  const api={get,advice};
  if(typeof module!=='undefined')module.exports=api;
  else globalThis.DKTrackNotices=api;
})();
