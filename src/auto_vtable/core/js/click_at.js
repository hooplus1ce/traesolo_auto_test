// Click an element at a viewport coordinate by dispatching native pointer
// events. Useful when DrissionPage's actions trigger Ant Design hover state.
// Args: arguments[0]=x, arguments[1]=y, arguments[2]=double (bool).
return (function(x, y, double){
  const el = document.elementFromPoint(x, y);
  if (!el) return false;
  const opts = { bubbles: true, cancelable: true, view: window,
                 clientX: x, clientY: y, button: 0 };
  el.dispatchEvent(new PointerEvent('pointerdown', opts));
  el.dispatchEvent(new MouseEvent('mousedown', opts));
  el.dispatchEvent(new PointerEvent('pointerup', opts));
  el.dispatchEvent(new MouseEvent('mouseup', opts));
  el.dispatchEvent(new MouseEvent('click', opts));
  if (double) {
    el.dispatchEvent(new MouseEvent('dblclick', opts));
  }
  return true;
})(arguments[0], arguments[1], arguments[2]);
