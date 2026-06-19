// Edit a cell through VTable's internal EditManager.
// Args: arguments[0]=col, arguments[1]=row, arguments[2]=newValue, arguments[3]=commit (bool).
// Returns `{ ok: true }` or `{ ok: false, reason: '...' }`.
return (function(col, row, newValue, commit){
  const t = window._vtable;
  if (!t) return { ok: false, reason: 'no-vtable' };

  const editor = t.getEditor && t.getEditor(col, row);
  if (!editor) return { ok: false, reason: 'no-editor' };

  t.editorManager.startEditCell(col, row);
  const e = t.editorManager.editingEditor;
  if (!e) return { ok: false, reason: 'start-failed' };

  if (e.setValue) e.setValue(newValue);

  if (commit) {
    t.editorManager.completeEdit();
  }
  return { ok: true };
})(arguments[0], arguments[1], arguments[2], arguments[3]);
