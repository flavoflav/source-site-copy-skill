// Some performance plugins (WP Rocket "delay JavaScript") hold scripts back
// until a visitor moves, types or touches. A headless capture never does, so
// carousels and other widgets never start. Fake the interaction, then wait for
// the held scripts to run. Run BEFORE overlay chrome is stripped: a held script
// may be the one that adds the cookie banner.
(async function(){
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const held = () => document.querySelectorAll('script[type="text/rocketlazyloadscript"], script[type="rocketlazyloadscript"]').length;
  const before = held();
  if (!before) return 'held=0';
  // Pointer movement only. A synthetic wheel, key or touch event carries no
  // distance, and a smooth-scroll library that receives one pins the page at 0.
  for (const t of ['mousemove', 'mouseover']) {
    window.dispatchEvent(new Event(t, { bubbles: true }));
    document.dispatchEvent(new Event(t, { bubbles: true }));
  }
  for (let n = 0; n < 40 && held(); n++) await sleep(250);
  await sleep(1000);
  return 'held=' + before + '->' + held();
})()
