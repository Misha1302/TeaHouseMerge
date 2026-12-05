import { test } from 'node:test';
import assert from 'node:assert/strict';
import { initial, reduce, decorUnlocked, validateState, validateDefinition } from '../dist/core/model.js';
import { decode } from '../dist/core/save.js';
import { campaign as d } from '../dist/content/campaign.js';
import { Session } from '../dist/platform/session.js';

const base = () => initial(d,1000);
const act = (s,c) => reduce(s,{...c,revision:s.revision,now:s.clock},d);
const ok = r => { assert.equal(r.ok,true,JSON.stringify(r)); return r.state; };
function stageTwo() {
    let s=base();
    for (const c of [
        {type:'move',from:0,to:1},{type:'order'},{type:'repair'},{type:'dialogue'}, {type:'dialogue'},
        {type:'order'}, {type:'order'}, {type:'repair'},
    ]) s=ok(act(s,c));
    return s;
}
test('decor unlock is after second repair, default absent, selection and removal are atomic and free',()=>{
    let s=base();
    assert.equal(decorUnlocked(s,d),false);
    assert.equal(act(s,{type:'decorate',decor:'vase'}).state,s);
    assert.equal(Object.hasOwn(s,'decor'),false);
    s=stageTwo();
    assert.equal(decorUnlocked(s,d),true);
    const n=ok(act(s,{type:'decorate',decor:'vase'}));
    assert.deepEqual(n,{...s,revision:s.revision+1,decor:'vase'});
    assert.equal(act(n,{type:'decorate',decor:'vase'}).reason,'NO_CHANGE');
    const m=ok(act(n,{type:'decorate',decor:'bonsai'}));
    assert.deepEqual(m,{...n,revision:n.revision+1,decor:'bonsai'});
    const r=ok(act(m,{type:'decorate',decor:null}));
    assert.equal(Object.hasOwn(r,'decor'),false);
    assert.deepEqual(r,{...s,revision:s.revision+3});
});
test('decoration stable ID survives reload and later repairs, old garden-3 record unchanged',()=>{
    const s = stageTwo();
    assert.deepEqual(decode(JSON.parse(JSON.stringify(s)),d),s);
    const n = ok(act(s,{type:'decorate',decor:'crane'}));
    assert.deepEqual(decode(JSON.parse(JSON.stringify(n)),d),n);
    const late = validateState({...n, progress:{orders:5,repairs:2,line:2},coins:102,discovery:{...n.discovery,known:Object.keys(d.items)}},d);
    const final = ok(act(late,{type:'repair'}));
    assert.equal(final.progress.repairs,3);
    assert.equal(final.decor,'crane');
    assert.equal(final.coins,42);
});
test('reject invalid content IDs/anchors and invalid saved decoration before unlock',()=>{
    const s=stageTwo();
    for(const invalid of [undefined,null,'not-a-decor',7]) assert.throws(()=>decode({...s,decor:invalid},d));
    assert.throws(()=>decode({...base(),decor:'vase'},d));
    assert.equal(act(s,{type:'decorate',decor:'not-a-decor'}).state,s);
    const decorations=d.campaign.decorations;
    for(const invalid of [
        {...decorations,options:[decorations.options[0],decorations.options[0]]},
        {...decorations,anchors:[decorations.anchors[0]]},
        {...decorations,anchors:[{...decorations.anchors[0],x:0},decorations.anchors[1]]},
        {...decorations,afterRepair:4},
    ]) assert.throws(()=>validateDefinition({...d,campaign:{...d.campaign,decorations:invalid}}));
});
test('replayed or failed-save decoration never publishes',async()=>{
    const s=stageTwo(), command={type:'decorate',decor:'crane',revision:s.revision,now:s.clock};
    const session=new Session(s,d,{commit:async()=>{throw Error('disk');}});
    assert.equal((await session.dispatch(command)).reason,'SAVE');
    assert.equal(session.snapshot,s);
    const next=ok(reduce(s,command,d));
    assert.equal(reduce(next,command,d).reason,'STALE');
});
