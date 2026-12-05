import {test} from 'node:test';
import assert from 'node:assert/strict';
import {initial,reduce,chain,collectionReady,validateState,validateDefinition} from '../dist/core/model.js';
import {decode} from '../dist/core/save.js';
import {campaign as d} from '../dist/content/campaign.js';
import {Session} from '../dist/platform/session.js';
const base=()=>initial(d,1000);
const act=(s,c,def=d)=>reduce(s,{...c,now:s.clock,revision:s.revision},def);
const ok=r=>{assert.equal(r.ok,true,JSON.stringify(r));return r.state;};
test('new discoveries observed atomically, persisted after consumption, discard and storage',()=>{
    let s=base();
    assert.deepEqual(s.discovery.known,['leaf','pot','flour','dough','bun']);
    assert.equal(s.discovery.history,'complete');
    assert.equal(collectionReady(s,d,'tea-chain'),false);
    assert.equal(act(s,{type:'claim',collection:'tea-chain'}).state,s);
    s=ok(act(s,{type:'move',from:0,to:1}));
    assert.equal(s.discovery.known.length,6);
    assert.ok(s.discovery.known.includes('cup'));
    s=ok(act(s,{type:'store',cell:1}));
    s=ok(act(s,{type:'retrieve',slot:0}));
    s=ok(act(s,{type:'order'}));
    assert.ok(s.discovery.known.includes('cup'));
    assert.throws(()=>s.discovery.known.push('cake'));
    assert.throws(()=>{s.discovery.history='partial';});
    assert.deepEqual(decode(JSON.parse(JSON.stringify(s)),d),s);
});
test('milestone claim unique once and ledger exact, stale replay and failed save atomic',async()=>{
    const s=base();
    // Validated fixture represents a complete observed collection, without changing current balance.
    const ready=validateState({...s,discovery:{...s.discovery,known:[...s.discovery.known,...chain(d,'leaf').filter(k=>!s.discovery.known.includes(k))]}},d);
    assert.equal(collectionReady(ready,d,'tea-chain'),true);
    const c={type:'claim',collection:'tea-chain',revision:ready.revision,now:ready.clock};
    const session=new Session(ready,d,{commit:async()=>{throw Error('disk');}});
    assert.equal((await session.dispatch(c)).reason,'SAVE');
    assert.equal(session.snapshot,ready);
    const n=ok(reduce(ready,c,d));
    assert.equal(n.coins,ready.coins+10);
    assert.deepEqual(n.discovery.claimed,['tea-chain']);
    assert.equal(reduce(n,c,d).reason,'STALE');
    assert.equal(act(n,{type:'claim',collection:'tea-chain'}).state,n);
    assert.equal(collectionReady(n,d,'tea-chain'),false);
    assert.deepEqual(decode(JSON.parse(JSON.stringify(n)),d),n);
    assert.throws(()=>validateState({...n,coins:0},d));
    assert.throws(()=>validateState({...n,discovery:{...n.discovery,claimed:['tea-chain','tea-chain']}},d));
});
test('garden-2 migration uses only certain evidence, preserved state and no reward or inferred predecessors',()=>{
    const {collections,...campaign}=d.campaign;
    const legacy={...d,version:'garden-2',campaign};
    let s=initial(legacy,1000);
    s=ok(act(s,{type:'move',from:0,to:1},legacy));
    s=ok(act(s,{type:'order'},legacy));
    s=ok(act(s,{type:'repair'},legacy));
    // Old saves included extant instances but none of the discovery history; no inferred intermediate tier.
    s=validateState({...s,board:s.board.map((i,n)=>n===0?{id:s.nextId,kind:'tea-set'}:i),nextId:s.nextId+1},legacy);
    const n=decode(JSON.parse(JSON.stringify(s)),d);
    const {discovery,...rest}=n;
    assert.deepEqual(rest,{...s,content:'garden-3'});
    assert.equal(discovery.history,'partial');
    assert.deepEqual(discovery.claimed,[]);
    assert.ok(discovery.known.includes('cup')); // fulfilled order consumed it
    assert.ok(discovery.known.includes('tea-set')); // live instance
    assert.ok(!discovery.known.includes('tea-tray')); // not directly observed
    assert.equal(collectionReady(n,d,'tea-chain'),false);
    assert.throws(()=>decode({...s,discovery},d));
    assert.throws(()=>decode({...s,coins:1},d));
});
test('invalid discovery/collection data fails closed',()=>{
    const s=base();
    for(const discovery of [
        undefined,
        {...s.discovery,known:['leaf']},
        {...s.discovery,known:[...s.discovery.known,'leaf']},
        {...s.discovery,known:[...s.discovery.known,'fiction']},
        {...s.discovery,claimed:['tea-chain']},
        {...s.discovery,claimed:['unknown']},
        {...s.discovery,history:'invented'},
        {...s.discovery,known:s.discovery.known.concat(Array(1))},
        {...s.discovery,claimed:Array(1)},
    ])assert.throws(()=>validateState({...s,discovery},d));
    assert.throws(()=>validateDefinition({...d,campaign:{...d.campaign,collections:[d.campaign.collections[0]]}}));
    assert.throws(()=>validateDefinition({...d,campaign:{...d.campaign,collections:[d.campaign.collections[0],d.campaign.collections[0]]}}));
});
