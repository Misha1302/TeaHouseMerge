import {test} from 'node:test';
import assert from 'node:assert/strict';
import {initial,reduce,ready,validateState,validateDefinition} from '../dist/core/model.js';
import {decode} from '../dist/core/save.js';
import {campaign as d} from '../dist/content/campaign.js';
import {Session} from '../dist/platform/session.js';
const base=()=>initial(d,1000);
const act=(s,c)=>reduce(s,{...c,now:s.clock,revision:s.revision},d);
const ok=r=>{assert.equal(r.ok,true,JSON.stringify(r));return r.state;};
test('pantry store/retrieve preserves instance IDs, economy, RNG and nextId',()=>{
    const s=base(), item=s.board[0];
    const n=ok(act(s,{type:'store',cell:0}));
    assert.equal(n.board[0],null);
    assert.deepEqual(n.pantry[0],item);
    assert.deepEqual(n.pantry.slice(1),Array(5).fill(null));
    assert.equal(n.nextId,s.nextId);
    assert.equal(n.coins,s.coins);
    assert.equal(n.energy,s.energy);
    assert.equal(n.rng,s.rng);
    assert.throws(()=>{n.pantry[0].id=123;});
    assert.throws(()=>{n.pantry[0]=null;});
    const r=ok(act(n,{type:'retrieve',slot:0}));
    assert.deepEqual(r.board[0],item);
    assert.deepEqual(r.pantry,s.pantry);
    assert.deepEqual(r.board,s.board);
    assert.equal(act(r,{type:'retrieve',slot:0}).reason,'PANTRY_EMPTY');
    assert.equal(act(s,{type:'store',cell:29}).state,s);
});
test('pantry full, board full, invalid slots and orders only on board',()=>{
    let s=base();
    for(const cell of [0,1,2,7,8,9])s=ok(act(s,{type:'store',cell}));
    assert.equal(s.pantry.filter(Boolean).length,6);
    assert.equal(act(s,{type:'store',cell:14}).reason,'PANTRY_FULL');
    const filled={...s,board:s.board.map((x,i)=>d.blocked.includes(i)?null:x??{id:s.nextId+i,kind:'leaf'}),nextId:s.nextId+s.board.length};
    validateState(filled,d);
    assert.equal(act(filled,{type:'retrieve',slot:0}).reason,'FULL');
    for(const slot of [-1,6,1.2,99])assert.equal(act(s,{type:'retrieve',slot}).state,s);
    for(const cell of [-1,36,2.2,99])assert.equal(act(s,{type:'store',cell}).state,s);
    let first=ok(act(base(),{type:'move',from:0,to:1}));
    assert.deepEqual(ready(first,d),[1]);
    first=ok(act(first,{type:'store',cell:1}));
    assert.equal(ready(first,d),null);
    assert.equal(act(first,{type:'order'}).state,first);
});
test('save migration garden-1 to garden-2 preserves prior state, rejects malformed pantry and shared IDs',()=>{
    const n=ok(act(base(),{type:'store',cell:0}));
    assert.deepEqual(decode(JSON.parse(JSON.stringify(n)),d),n);
    const {collections,...legacyCampaign}=d.campaign;
    const legacyDefinition={...d,version:'garden-2',campaign:legacyCampaign};
    const legacy=initial(legacyDefinition,1000);
    const {pantry,...previous}=legacy;
    const migrated=decode({...previous,content:'garden-1'},legacyDefinition);
    assert.deepEqual(migrated,legacy);
    for(const corrupt of [
        {...n,pantry:undefined},
        {...n,pantry:[null]},
        {...n,pantry:[n.board[1],...n.pantry.slice(1)]},
        {...n,pantry:[n.pantry[0],n.pantry[0],...n.pantry.slice(2)]},
        {...n,pantry:[{id:999999,kind:'leaf'},...n.pantry.slice(1)]},
        {...n,pantry:[{id:n.pantry[0].id,kind:'?',},...n.pantry.slice(1)]},
        {...previous,content:'garden-1',pantry},
    ])assert.throws(()=>decode(corrupt,d));
    assert.throws(()=>validateDefinition({...d,campaign:{...d.campaign,pantrySlots:0}}));
});
test('pantry save failure and replay preserve original snapshot',async()=>{
    const s=base();
    const cmd={type:'store',cell:0,now:s.clock,revision:s.revision};
    const port={commit:async()=>{throw Error('disk');}};
    const session=new Session(s,d,port);
    assert.equal((await session.dispatch(cmd)).reason,'SAVE');
    assert.equal(session.snapshot,s);
    const n=ok(act(s,cmd));
    assert.equal(reduce(n,cmd,d).reason,'STALE');
});
