// Locate the React-rendered VTable instance and attach it as `window._vtable`.
// Returns true on success, false otherwise.
const el = document.querySelector('.vtable');
if (!el || !el.parentElement) return false;

const parent = el.parentElement;
const fk = Object.keys(parent).find(k =>
  k.startsWith('__reactFiber') || k.startsWith('__reactInternalInstance')
);
if (!fk) return false;

try {
  const instance = parent[fk].return.return.return.return.stateNode.vtableInstance;
  if (instance && typeof instance.getCellRect === 'function') {
    window._vtable = instance;
    return true;
  }
} catch (e) { /* path mismatch — silent fallback */ }
return false;
