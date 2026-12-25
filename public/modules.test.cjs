const test=require("node:test");
const assert=require("node:assert/strict");
const modules=require("./modules.js");
test("feature IDs are unique and stable",()=>{
  const all=modules.getAll(),ids=all.map(x=>x.id);
  assert.equal(new Set(ids).size,ids.length);
  assert.ok(ids.includes("freeEarning"));
  assert.ok(ids.includes("tradingBot"));
});
test("current modules are available and enabled",()=>{
  for(const id of ["signals","tradingView"]){
    const item=modules.get(id);
    assert.equal(item.status,"available");
    assert.equal(item.enabled,true);
  }
});
test("planned modules cannot be enabled prematurely",()=>{
  assert.equal(modules.setEnabled("freeEarning",true),false);
  assert.equal(modules.get("freeEarning").enabled,false);
});
test("unknown module IDs are rejected",()=>{
  assert.equal(modules.get("missing"),null);
  assert.equal(modules.setEnabled("missing",true),false);
});
test("subscribers receive changes to available modules",()=>{
  let observed=null;
  const unsubscribe=modules.subscribe(item=>{observed=item;});
  assert.equal(modules.setEnabled("signals",false),true);
  assert.equal(observed.id,"signals");
  assert.equal(observed.enabled,false);
  assert.equal(modules.setEnabled("signals",true),true);
  unsubscribe();
});
test("module metadata is returned as immutable copies",()=>{
  const item=modules.get("signals");
  item.enabled=false;
  assert.equal(item.enabled,true);
  assert.equal(modules.get("signals").enabled,true);
});
