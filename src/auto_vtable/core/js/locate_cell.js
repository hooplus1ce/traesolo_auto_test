// Compute the centre point of a cell's bounding rect (relative to the
// VTable canvas). Returns `{ x, y }` or null.
return (function(col, row){
  const t = window._vtable;
  if (!t) return null;
  const rect = t.getCellRelativeRect(col, row);
  if (!rect) return null;
  const pick = (a, b) => (a !== undefined && a !== null ? a : b);
  const left   = pick(rect.left,   pick(rect.x1, rect.bounds && rect.bounds.x1));
  const top    = pick(rect.top,    pick(rect.y1, rect.bounds && rect.bounds.y1));
  const right  = pick(rect.right,  pick(rect.x2, rect.bounds && rect.bounds.x2));
  const bottom = pick(rect.bottom, pick(rect.y2, rect.bounds && rect.bounds.y2));
  if (left === undefined || top === undefined) return null;
  const width  = (right  !== undefined) ? (right  - left) : (rect.width  || 0);
  const height = (bottom !== undefined) ? (bottom - top)  : (rect.height || 0);
  return { x: left + width / 2, y: top + height / 2 };
})(arguments[0], arguments[1]);
