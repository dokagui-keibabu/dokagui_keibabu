// node --test tests/pace-ratings.test.cjs
// 仕様表を脚質ごとの [位置, スタミナ] に転記し、範囲内の整数を個別に追跡する。
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');
const source = readFileSync(join(__dirname,'../pace-ratings.js'),'utf8');
const ratings = runInNewContext(source+'\nPaceRatings');
const baseline={
  tanki_S:[[2,2],[1,2],[-1,2],[-2,2]],
  tanki_M:[[1,0],[[0,1],0],[0,0],[0,0]],
  tanki_H:[[[-1,0,1],-1],[-1,-1],[1,1],[2,2]],
  kyogo_S:[[2,2],[1,2],[-1,2],[-2,2]],
  kyogo_M:[[0,0],[[0,1],0],[0,0],[0,0]],
  kyogo_H:[[-2,-2],[-1,-1],[1,1],[2,2]]
};
const lull=[[1,1],[1,1],[0,1],[-1,1]];
const changes={
  early:{
    S_steady:[[-1,-1],[-1,0],[1,-1],[0,0]],
    S_lull:  [[-1,-1],[-1,0],[1,-1],[0,0]],
    M_steady:[[-1,-1],[0,0],[1,-1],[0,0]],
    M_lull:  [[-1,-1],[0,0],[1,-1],[0,0]],
    H_steady:[[0,0],[0,0],[0,-1],[0,0]],
    H_lull:  [[-1,-1],[0,0],[1,-1],[0,0]]
  },
  makuri:{
    S_steady:[[-2,-1],[-1,-1],[1,0],[1,-1]],
    S_lull:  [[-2,-1],[-1,-1],[1,0],[1,-1]],
    M_steady:[[0,0],[0,0],[0,0],[0,-1]],
    M_lull:  [[-2,-1],[-1,-1],[1,0],[1,-1]],
    H_steady:[[0,0],[0,0],[0,0],[0,-1]],
    H_lull:  [[0,0],[0,0],[0,0],[0,-1]]
  }
};
const tb={none:[0,0,0,0],front:[1,1,-1,-1],closer:[-1,-1,1,1]};
for(const key in baseline)for(const shape of ['steady','lull'])
for(const event of ['base','early','makuri'])for(const bias in tb){
  test([key,shape,event,bias].join(' '),()=>{
    const [formation,pace]=key.split('_');
    const rows=JSON.parse(JSON.stringify(ratings.evaluate({formation,pace,shape,event,bias})));
    assert.equal(rows.length,4);
    baseline[key].forEach((pair,i)=>{
      assert.equal(rows[i].cols.length,2);
      pair.forEach((initial,j)=>{
        const deltas=[
          shape==='lull'?lull[i][j]:0,
          event==='base'?0:changes[event][pace+'_'+shape][i][j],
          j===0?tb[bias][i]:0
        ];
        let points=[initial].flat();
        const steps=deltas.map(delta=>{
          points=points.map(v=>v+delta>2?2:v+delta< -2?-2:v+delta);
          return points[0]===points.at(-1)?points[0]:[points[0],points.at(-1)];
        });
        const cell=rows[i].cols[j];
        assert.deepEqual(cell.g,steps[2]);
        assert.equal(cell.changed,JSON.stringify(steps[0])!==JSON.stringify(steps[1]));
        assert.deepEqual(cell.before,JSON.stringify(steps[1])===JSON.stringify(steps[2])?undefined:steps[1]);
      });
    });
  });
}
