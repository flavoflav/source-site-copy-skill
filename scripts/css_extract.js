// scripts/css_extract.js
(function () {
  const fonts = [...document.fonts].map(f => ({ family: f.family.replace(/["']/g, ''), weight: f.weight, style: f.style, status: f.status }));
  const faces = [], media = {}, cssText = [], crossOrigin = [];
  for (const sheet of document.styleSheets) {
    let rules; try { rules = sheet.cssRules; } catch (e) { crossOrigin.push(sheet.href); continue; }
    const visit = (list) => {
      for (const r of list) {
        if (r instanceof CSSFontFaceRule) {
          const s = r.style;
          faces.push({ family: s.getPropertyValue('font-family').replace(/["']/g, ''), weight: s.getPropertyValue('font-weight') || '400',
                       style: s.getPropertyValue('font-style') || 'normal', src: s.getPropertyValue('src') });
        } else if (r instanceof CSSMediaRule) {
          media[r.conditionText] = (media[r.conditionText] || 0) + r.cssRules.length; visit(r.cssRules);
        } else if (r.cssRules) visit(r.cssRules);
      }
    };
    visit(rules);
    cssText.push(`/* ${sheet.href || 'inline'} */\n` + [...rules].map(r => r.cssText).join('\n'));
  }
  // Resolve relative url(...) in @font-face src against the sheet's base so aria2c can fetch them.
  const abs = (u) => { try { return new URL(u, location.href).href; } catch (e) { return u; } };
  for (const f of faces) f.urls = [...f.src.matchAll(/url\(["']?([^"')]+)["']?\)/g)].map(m => abs(m[1]));
  return JSON.stringify({ fonts, faces, media, crossOrigin, cssText: cssText.join('\n\n') });
})()
