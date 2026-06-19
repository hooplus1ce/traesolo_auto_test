// Determine whether a cell is fully visible inside the canvas viewport,
// accounting for frozen rows/cols. Called as `run_js(JS, col, row)`.
return (function(col, row){
  const t = window._vtable;
  if (!t) return false;

  const rect = t.getCellRelativeRect(col, row);
  if (!rect) return false;

  const pick = (a, b) => (a !== undefined && a !== null ? a : b);
  const left   = pick(rect.left,   pick(rect.x1, rect.bounds && rect.bounds.x1));
  const top    = pick(rect.top,    pick(rect.y1, rect.bounds && rect.bounds.y1));
  const right  = pick(rect.right,  pick(rect.x2, rect.bounds && rect.bounds.x2));
  const bottom = pick(rect.bottom, pick(rect.y2, rect.bounds && rect.bounds.y2));
  if (left === undefined || top === undefined) return false;

  let frozenW = 0, frozenH = 0;
  if (t.frozenColCount > 0 && col >= t.frozenColCount) {
    for (let i = 0; i < t.frozenColCount; i++) frozenW += (t.getColWidth(i) || 0);
  }
  if (t.frozenRowCount > 0 && row >= t.frozenRowCount) {
    for (let i = 0; i < t.frozenRowCount; i++) frozenH += (t.getRowHeight(i) || 0);
  }

  const cw = t.canvas ? t.canvas.width  / (window.devicePixelRatio || 1) : 9999;
  const ch = t.canvas ? t.canvas.height / (window.devicePixelRatio || 1) : 9999;

  const tol = 1;
  return (left >= frozenW - tol) &&
         (top  >= frozenH - tol) &&
         (right  <= cw + tol) &&
         (bottom <= ch + tol);
})(arguments[0], arguments[1]);
