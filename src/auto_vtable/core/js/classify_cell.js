// Classify a VTable cell. Returns `{ behavior, editable }`.
// Called as `run_js(_CLASSIFY_JS, col, row)` — args arrive via `arguments`.
return (function(col, row){
  const t = window._vtable;
  if (!t) return null;

  const editable = !!(
    t.getEditor && t.getEditor(col, row) &&
    !(t.isSeriesNumber && t.isSeriesNumber(col, row)) &&
    !(t.internalProps && t.internalProps.layoutMap && t.internalProps.layoutMap.isAggregation &&
      t.internalProps.layoutMap.isAggregation(col, row)) &&
    !((t.getCellRawRecord && t.getCellRawRecord(col, row) || {}).vtableMerge)
  );

  const type = t.getCellType(col, row);
  if (type === 'link') {
    const def = t.getBodyColumnDefine && t.getBodyColumnDefine(col, row);
    if (!def || def.linkJump !== false) return { behavior: 'jump', editable };
  }
  if (type === 'button' || type === 'checkbox' || type === 'radio' || type === 'switch') {
    return { behavior: 'control:' + type, editable };
  }

  const hasCustom = !!(t.getCustomLayout && t.getCustomLayout(col, row)) ||
                    !!(t.getCustomRender && t.getCustomRender(col, row));
  if (hasCustom) {
    let fill = null, cfg = null, visible = false;
    try {
      const cell = t.scenegraph.getCell(col, row);
      if (cell) {
        visible = true;
        const want = String(t.getCellValue(col, row) ?? '').trim();
        const walk = (n) => {
          if (!n || fill) return;
          const a = n.attribute || {};
          if ((n.type === 'text' || a.text !== undefined) && a.fill) {
            const txt = Array.isArray(a.text) ? a.text.join('') : String(a.text ?? '');
            if (txt.trim() === want) { fill = a.fill; return; }
            if (!fill) fill = a.fill;
          }
          const kids = n.children || (n.getChildren && n.getChildren());
          if (Array.isArray(kids)) kids.forEach(walk);
          else if (n.forEachChildren) n.forEachChildren(walk);
        };
        walk(cell);
        cfg = ((t.getCellStyle && t.getCellStyle(col, row)) || {}).color;
      }
    } catch (e) {}
    return { behavior: { hint: 'popup-candidate', fill, cfg, visible }, editable };
  }
  return { behavior: 'none', editable };
})(arguments[0], arguments[1]);
