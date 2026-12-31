// Action labels also come from card definitions, prompts and online state.
// Keep the underlying data, accessible text and nested click targets intact.
(() => {
  const pictograph = /(?:\p{Extended_Pictographic}|[⚀-⚅])(?:\uFE0F|\p{Emoji_Modifier})?(?:\u200D\p{Extended_Pictographic}\uFE0F?)*/gu;
  function clean(button) {
    const walk = document.createTreeWalker(button, NodeFilter.SHOW_TEXT);
    for (let t = walk.nextNode(); t; t = walk.nextNode()) {
      const label = t.data.replace(pictograph, '');
      if (label === t.data) continue;
      const fallback = button.getAttribute('aria-label') || button.title || 'View';
      t.data = label.trim() || button.children.length ? label : fallback.replace(pictograph, '').trim() || 'View';
    }
  }
  new MutationObserver(records => {
    const buttons = new Set();
    for (const record of records) {
      const parent = record.target.nodeType === 1 ? record.target : record.target.parentElement;
      const button = parent?.closest('button');
      if (button) buttons.add(button);
      else for (const node of record.addedNodes) {
        if (node.nodeType !== 1) continue;
        if (node.matches('button')) buttons.add(node);
        else node.querySelectorAll('button').forEach(b => buttons.add(b));
      }
    }
    buttons.forEach(clean);
  }).observe(document.body, {childList:true,subtree:true,characterData:true});
})();
