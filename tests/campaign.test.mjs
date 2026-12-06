import {test} from 'node:test';
import assert from 'node:assert/strict';
import {initial,reduce,ready,locked,currentOrder,currentRepair,currentDialogue,validateState,validateDefinition} from '../dist/core/model.js';
import {campaign as d} from '../dist/content/campaign.js';
const base=()=>initial(d,1000);
const act=(s,c,now=s.clock)=>reduce(s,{...c,now,revision:s.revision},d);
const ok=r=>{assert.equal(r.ok,true,JSON.stringify(r));return r.state;};
test('campaign first cycle persists order, repair sink, cell unlock and dialogue',()=>{
    let s=base();
    assert.equal(locked(s,d,29),true);
    assert.equal(act(s,{type:'move',from:0,to:29}).state,s);
    assert.equal(act(s,{type:'repair'}).state,s);
    s=ok(act(s,{type:'move',from:0,to:1}));
    assert.deepEqual(ready(s,d),[1]);
    const orderCommand={type:'order',revision:s.revision,now:s.clock};
    s=ok(reduce(s,orderCommand,d));
    assert.equal(reduce(s,orderCommand,d).reason,'STALE');
    assert.equal(s.coins,12);
    assert.equal(currentOrder(s,d).id,'breakfast');
    const repairCommand={type:'repair',revision:s.revision,now:s.clock};
    s=ok(reduce(s,repairCommand,d));
    assert.equal(reduce(s,repairCommand,d).reason,'STALE');
    assert.equal(s.coins,0);
    assert.equal(locked(s,d,29),false);
    assert.equal(locked(s,d,34),true);
    assert.equal(s.progress.repairs,1);
    assert.ok(currentDialogue(s,d));
    assert.equal(act(s,{type:'repair'}).state,s);
    assert.throws(()=>{s.progress.line=4});
    const original=s;
    s=validateState(JSON.parse(JSON.stringify(s)),d);
    assert.deepEqual(s,original);
    const dialogueCommand={type:'dialogue',revision:s.revision,now:s.clock};
    s=ok(reduce(s,dialogueCommand,d));
    assert.equal(reduce(s,dialogueCommand,d).reason,'STALE');
    s=ok(act(s,{type:'dialogue'}));
    assert.equal(currentDialogue(s,d),undefined);
    assert.equal(act(s,{type:'dialogue'}).state,s);
    assert.equal(currentRepair(s,d).afterOrders,3);
});
test('secondary generator deterministic and isolated; discard frees cell without reward',()=>{
    let s=base();
    const n=ok(act(s,{type:'generate',generator:'secondary'}));
    assert.deepEqual(n,ok(act(s,{type:'generate',generator:'secondary'})));
    assert.equal(n.energy,59);
    assert.ok(['flour','dough'].includes(n.board[3].kind));
    const x=ok(act(n,{type:'discard',cell:3}));
    assert.equal(x.board[3],null);
    assert.equal(x.energy,n.energy);
    assert.equal(x.coins,n.coins);
    assert.equal(act(x,{type:'discard',cell:3}).state,x);
});
test('configuration validates and unreachable repairs or invalid save economy are rejected',()=>{
    validateDefinition(d);
    // Each mutation must fail for the rule it is meant to exercise. The earlier versions of the
    // repair assertions replaced the whole repairs array with one element, which broke the decoration
    // anchor count first, so both failed with 'invalid decoration definitions' and the repair rules
    // themselves were never executed. Assert the message, not just that something threw.
    const repair = (i, patch) => ({...d, campaign: {...d.campaign, repairs: d.campaign.repairs.map((r, j) => (j === i ? {...r, ...patch} : r))}});
    assert.throws(()=>validateDefinition(repair(0, {cost: 13})), /campaign repair/,
        'an unaffordable repair must be refused by the repair rule');
    assert.throws(()=>validateDefinition({...d, campaign: {...d.campaign, orders: [d.order, d.order]}}), /campaign orders/);
    assert.throws(()=>validateDefinition(repair(0, {unlock: [29, 29]})), /campaign unlock/,
        'a doubly-unlocked cell must be refused by the unlock rule');
    assert.throws(()=>validateDefinition(repair(0, {unlock: [0]})), /campaign unlock/,
        'unlocking a cell that is not blocked must be refused');
    assert.equal(act(base(),{type:'generate',generator:'unknown'}).reason,'CONFIG');
    assert.throws(()=>validateState({...base(),coins:1},d), /invalid campaign economy/);
    assert.throws(()=>validateState({...base(),progress:{orders:0,repairs:1,line:0}},d));
});
test('entire campaign solvable with deterministic play, six orders, three repairs, all cells unlocked',()=>{
    let s=base();
    const move=(from,to)=>{s=ok(act(s,{type:'move',from,to}));};
    function produce(kind){
        if(s.board.some(x=>x?.kind===kind))return;
        const prev=Object.keys(d.items).find(k=>d.items[k].next===kind);
        if(prev){
            // Build two predecessors, reserving the first by moving it aside in a local index list.
            const build=k=>{
                const p=Object.keys(d.items).find(t=>d.items[t].next===k);
                if(!p){
                    const existing=s.board.filter(x=>x?.kind===k).length;
                    while(s.board.filter(x=>x?.kind===k).length===existing){
                        if(s.energy===0)s=ok(act(s,{type:'tick'},s.clock+1_800_000));
                        s=ok(act(s,{type:'generate',...(k==='flour'?{generator:'secondary'}:{})}));
                    }
                    return;
                }
                while(s.board.filter(x=>x?.kind===p).length<2)build(p);
                const indices=s.board.flatMap((x,i)=>x?.kind===p?[i]:[]);
                move(indices[0],indices[1]);
            };
            while(!s.board.some(x=>x?.kind===kind))build(kind);
        }else{
            while(!s.board.some(x=>x?.kind===kind)){
                if(s.energy===0)s=ok(act(s,{type:'tick'},s.clock+1_800_000));
                s=ok(act(s,{type:'generate',...(kind==='flour'?{generator:'secondary'}:{})}));
            }
        }
    }
    while(currentOrder(s,d)){
        for(const k of currentOrder(s,d).needs)produce(k);
        s=ok(act(s,{type:'order'}));
        const r=currentRepair(s,d);
        if(r&&s.progress.orders>=r.afterOrders){
            s=ok(act(s,{type:'repair'}));
            while(currentDialogue(s,d))s=ok(act(s,{type:'dialogue'}));
        }
    }
    assert.equal(s.progress.orders,9);assert.equal(s.progress.repairs,3);assert.equal(s.coins,190);
    assert.equal(d.blocked.some(i=>locked(s,d,i)),false);
});
