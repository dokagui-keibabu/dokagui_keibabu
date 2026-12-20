// Ver.1.9 研究用の暫定評価。各行は逃げ・先行・中団・後方の順。
// 位置とスタミナは独立して扱い、区間は両端を保持する。
const PaceRatings = (() => {
  const base = {
    tanki_S:  {position:[2,1,-1,-2],        stamina:[2,2,2,2]},
    tanki_M:  {position:[1,[0,1],0,0],      stamina:[0,0,0,0]},
    tanki_H:  {position:[[-1,1],-1,1,2],    stamina:[-1,-1,1,2]},
    kyogo_S:  {position:[2,1,-1,-2],        stamina:[2,2,2,2]},
    kyogo_M:  {position:[0,[0,1],0,0],      stamina:[0,0,0,0]},
    kyogo_H:  {position:[-2,-1,1,2],        stamina:[-2,-1,1,2]}
  };
  const lull = {position:[1,1,0,-1], stamina:[1,1,1,1]};
  const makuri = {
    open:    {position:[-2,-1,1,1], stamina:[-1,-1,0,-1]},
    limited: {position:[0,0,0,0],   stamina:[0,0,0,-1]}
  };
  const early = {
    slow:    {position:[-1,-1,1,0], stamina:[-1,0,-1,0]},
    normal:  {position:[-1,0,1,0],  stamina:[-1,0,-1,0]},
    limited: {position:[0,0,0,0],   stamina:[0,0,-1,0]}
  };
  const movement = {
    makuri: {
      S_steady:makuri.open, S_lull:makuri.open,
      M_steady:makuri.limited, M_lull:makuri.open,
      H_steady:makuri.limited, H_lull:makuri.limited
    },
    early: {
      S_steady:early.slow, S_lull:early.slow,
      M_steady:early.normal, M_lull:early.normal,
      H_steady:early.limited, H_lull:early.normal
    }
  };
  const actorIndex = event => ({early:2,makuri:3})[event];

  // 上限・下限は補正を合算する前ではなく、各段階で個別に適用する。
  function shift(value,delta){
    const clamp = n => Math.max(-2,Math.min(2,n+delta));
    if(!Array.isArray(value))return clamp(value);
    const [lo,hi]=value.map(clamp);
    return lo===hi ? lo : [lo,hi];
  }
  function evaluate({formation,pace,shape,event,bias}){
    const start=base[formation+'_'+pace];
    const move=movement[event]?.[pace+'_'+shape];
    const direction=bias==='front'?1:bias==='closer'?-1:0;
    return ['逃げ','先行','中団','後方'].map((style,i)=>{
      const name=style+(i===actorIndex(event)?'（動く馬）':'');
      const cols=['position','stamina'].map(axis=>{
        const cruising=shift(start[axis][i],shape==='lull'?lull[axis][i]:0);
        const afterMove=shift(cruising,move?.[axis][i]??0);
        // 前後TBは元の脚質で分け、位置だけを一度補正する。
        const grade=axis==='position'?shift(afterMove,i<2?direction:-direction):afterMove;
        const cell={g:grade,changed:String(cruising)!==String(afterMove)};
        if(String(afterMove)!==String(grade))cell.before=afterMove;
        return cell;
      });
      return {name,style,cols};
    });
  }
  return {evaluate,actorIndex};
})();
