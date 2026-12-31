// A finished run in place of the program: nothing is worked out on this page.
'use strict';
const ID = 'the-made-up-house'; let at = 'plan'; if (!location.hash) history.replaceState(null, '', '#' + ID);
const REC = fetch('run.json').then(r => r.json());
window.fetch = async (what, o) => { const D = await REC, q = JSON.parse(o.body), state = { state: at }; let a;
  if (what === 'again') state.state = at = 'sizes'; if (what === 'plan' || what === 'start') state.state = at = 'plan';
  if (what === 'name') { if (q.name) D.rooms[q.room] = q.name; else delete D.rooms[q.room]; }
  a = what === 'state' ? { ready: true, houses: [{ id: ID, name: D.name, state }], folders: [] } : what === 'start' ? { id: ID } : { name: D.name, state, look: D.look, sizes: null, plan: D.plan, rooms: D.rooms };
  return { status: 200, ok: true, json: async () => structuredClone(a) }; };
